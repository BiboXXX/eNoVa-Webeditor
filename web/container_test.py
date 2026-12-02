"""Verify anonymous application access and XML export through the real built image."""
import base64
import json
import time
import urllib.request
from pathlib import Path

base = 'http://127.0.0.1:8080'
for attempt in range(100):
    try:
        urllib.request.urlopen(base + '/healthz', timeout=1)
        break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit('Container did not become ready')
with urllib.request.urlopen(base + '/') as response:
    assert response.status == 200
    assert response.headers.get('WWW-Authenticate') is None
with urllib.request.urlopen(base + '/api/catalog') as response:
    assert response.status == 200
    assert json.load(response)['lists']

payload = {'xml_base64': base64.b64encode(Path('demo-output/xjustiz_nachricht_beispiel_ersuchenSachentscheidung_mehrfach.xml').read_bytes()).decode(),
    'sender_name': 'Beispielstadt', 'file_number': 'CI-81',
    'contact': {'first_name': 'Mara', 'last_name': 'Beispiel', 'email': 'mara@example.invalid'},
    'decisions': [{'request_code': '011', 'decision_code': '019'}]}
request = urllib.request.Request(base + '/api/export', data=json.dumps(payload).encode(),
    headers={'Content-Type': 'application/json'})
result = urllib.request.urlopen(request, timeout=30).read()
assert b'CI-81' in result and b'Beispiel' in result and b'.pkcs7' not in result
print('Container access without credentials and unsigned XML export verified.')
