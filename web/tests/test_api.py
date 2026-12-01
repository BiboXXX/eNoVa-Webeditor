import base64
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest

from enova_web.app import app
from test_core import answer, doc


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('ENOVA_PASSWORD', 'ci-only-password')
    token = base64.b64encode(b'admin:ci-only-password').decode()
    return TestClient(app, headers={'Authorization': 'Basic ' + token})


def test_authentication_and_health(client):
    assert TestClient(app).get('/').status_code == 401
    assert client.get('/').status_code == 200
    assert client.get('/healthz').json()['ready']
    assert client.get('/').headers['cache-control'] == 'no-store'


def test_inspect_preview_and_unsigned_exports(client):
    inspected = client.post('/api/inspect', json=doc().model_dump())
    assert inspected.status_code == 200, inspected.text
    preview = client.post('/api/preview', json=answer().model_dump())
    assert preview.status_code == 200, preview.text
    assert 'Mara' in preview.json()['preview']
    response = client.post('/api/export', json=answer().model_dump())
    assert response.status_code == 200, response.text
    assert '.pkcs7' not in response.text
    assert 'application/xml' in response.headers['content-type']
    bundle = client.post('/api/export?bundle=true', json=answer().model_dump())
    assert bundle.status_code == 200, bundle.text
    with ZipFile(BytesIO(bundle.content)) as archive:
        assert set(archive.namelist()) == {'antwort.html', 'xjustiz_nachricht.xml'}


def test_bad_input_never_echoes_private_content(client):
    response = client.post('/api/inspect', json={'xml_base64': 'PRIVATE-CONTENT', 'unexpected': 'SECRET'})
    assert response.status_code == 422
    assert 'PRIVATE-CONTENT' not in response.text and 'SECRET' not in response.text


def test_illegal_answer_blocked(client):
    payload = answer().model_dump()
    payload['decisions'][0]['decision_code'] = '999'
    response = client.post('/api/export', json=payload)
    assert response.status_code == 422


def test_body_limit(client):
    response = client.post('/api/inspect', content=b'x' * (12 * 1024 * 1024 + 1), headers={'Content-Type': 'application/json'})
    assert response.status_code == 413
