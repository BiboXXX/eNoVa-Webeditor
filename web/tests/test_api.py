from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest

from enova_web.app import app
from test_core import answer, doc


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv('ENOVA_PASSWORD', raising=False)
    monkeypatch.delenv('ENOVA_USERNAME', raising=False)
    return TestClient(app)


@pytest.mark.parametrize('legacy_password', [None, '', 'unused-legacy-password'])
def test_access_and_health_without_credentials(client, monkeypatch, legacy_password):
    if legacy_password is not None:
        monkeypatch.setenv('ENOVA_PASSWORD', legacy_password)
        monkeypatch.setenv('ENOVA_USERNAME', 'unused-legacy-user')
    for path in ['/', '/static/app.js', '/api/catalog', '/healthz']:
        response = client.get(path)
        assert response.status_code == 200, path
        assert 'www-authenticate' not in response.headers
        assert response.headers['cache-control'] == 'no-store'
    assert client.get('/healthz').json()['ready']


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
