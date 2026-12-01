import base64
import binascii
import hmac
import os
from pathlib import Path
import threading

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.staticfiles import StaticFiles
from saxonche import PySaxonApiError

from . import __version__, core

app = FastAPI(title='eNoVa-Webeditor', docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / 'static'
CAPACITY = threading.BoundedSemaphore(2)


class Boundary:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = dict(scope['headers'])
        if scope['path'] != '/healthz':
            password = os.environ.get('ENOVA_PASSWORD', '')
            user = os.environ.get('ENOVA_USERNAME', 'admin')
            expected = (user + ':' + password).encode('utf-8')
            try:
                scheme, token = headers.get(b'authorization', b'').split(b' ', 1)
                actual = base64.b64decode(token, validate=True)
                authorized = bool(password) and scheme.lower() == b'basic' and hmac.compare_digest(actual, expected)
            except (ValueError, binascii.Error):
                authorized = False
            if not authorized:
                response = JSONResponse({'detail': 'Anmeldung erforderlich.'}, status_code=401,
                    headers={'WWW-Authenticate': 'Basic realm="eNoVa-Webeditor", charset="UTF-8"'})
                return await response(scope, receive, send)
        # Buffer at most 12 MiB before parsing JSON; applies without Content-Length too.
        chunks, size = [], 0
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            body = message.get('body', b'')
            size += len(body)
            if size > 12 * 1024 * 1024:
                return await JSONResponse({'detail': 'Die Anfrage ist zu groß.'}, status_code=413)(scope, receive, send)
            chunks.append(body)
            if not message.get('more_body', False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': b''.join(chunks), 'more_body': False}
            return await receive()

        async def secured_send(message):
            if message['type'] == 'http.response.start':
                message['headers'] += [(b'cache-control', b'no-store'), (b'x-content-type-options', b'nosniff'),
                    (b'referrer-policy', b'no-referrer'),
                    (b'content-security-policy', b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")]
            await send(message)
        await self.app(scope, bounded_receive, secured_send)


app.add_middleware(Boundary)


@app.exception_handler(core.Problem)
async def problem(request, error):
    return JSONResponse({'detail': str(error)}, status_code=422)


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    # Do not echo uploaded XML or personal contact fields from Pydantic errors.
    return JSONResponse({'detail': 'Bitte Eingaben und Pflichtfelder prüfen.'}, status_code=422)


@app.exception_handler(PySaxonApiError)
async def xslt_error(request, error):
    return JSONResponse({'detail': 'Die Antworttransformation ist fehlgeschlagen. Die Datei wurde nicht exportiert.'}, status_code=422)


@app.get('/healthz')
def health():
    return JSONResponse({'ready': bool(os.environ.get('ENOVA_PASSWORD')), 'version': __version__,
                         'upstream_commit': os.environ.get('UPSTREAM_COMMIT', 'development')},
                        status_code=200 if os.environ.get('ENOVA_PASSWORD') else 503)


@app.get('/')
def index():
    return FileResponse(STATIC / 'index.html')


@app.get('/api/catalog')
def catalog():
    return {'lists': core.catalogs(), 'mappings': core.decision_mapping(), 'version': __version__}


@app.post('/api/inspect')
def inspect(payload: core.Document):
    return core.inspect(payload)


def answer_document(payload):
    if not CAPACITY.acquire(blocking=False):
        raise core.Problem('Die Verarbeitung ist ausgelastet. Bitte gleich erneut versuchen.')
    try:
        return core.transform(core.document(payload), payload)
    finally:
        CAPACITY.release()


@app.post('/api/preview')
def preview(payload: core.Answer):
    return {'preview': core.render('Output.htm', answer_document(payload))}


@app.post('/api/export')
def export(payload: core.Answer, bundle: bool = False):
    result = answer_document(payload)
    if bundle:
        data = core.archive([('xjustiz_nachricht.xml', core.xml_bytes(result)),
                             ('antwort.html', core.render('Output.htm', result).encode('utf-8'))])
        return Response(data, media_type='application/zip', headers={'Content-Disposition': 'attachment; filename="enova-antwort.zip"'})
    return Response(core.xml_bytes(result), media_type='application/xml',
                    headers={'Content-Disposition': 'attachment; filename="xjustiz_nachricht.xml"'})


@app.post('/api/split')
def split(payload: core.Document):
    copies = core.split(core.document(payload))
    return Response(core.archive([(f'flurstueck-{i:03d}.xml', core.xml_bytes(root))
                                 for i, root in enumerate(copies, 1)]), media_type='application/zip',
                    headers={'Content-Disposition': 'attachment; filename="enova-flurstuecke.zip"'})


app.mount('/static', StaticFiles(directory=STATIC), name='static')
