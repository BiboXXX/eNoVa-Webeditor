"""Verify XML export through the real built image and its Basic authentication."""
import base64
import json
import time
import urllib.error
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
try:
    urllib.request.urlopen(base + '/')
except urllib.error.HTTPError as error:
    assert error.code == 401
else:
    raise AssertionError('Unauthenticated application access')

payload = {'xml_base64': base64.b64encode(Path('demo-output/xjustiz_nachricht_beispiel_ersuchenSachentscheidung_mehrfach.xml').read_bytes()).decode(),
    'sender_name': 'Beispielstadt', 'file_number': 'CI-81',
    'contact': {'first_name': 'Mara', 'last_name': 'Beispiel', 'email': 'mara@example.invalid'},
    'decisions': [{'request_code': '011', 'decision_code': '019'}]}
request = urllib.request.Request(base + '/api/export', data=json.dumps(payload).encode(),
    headers={'Content-Type': 'application/json', 'Authorization': 'Basic ' + base64.b64encode(b'admin:ci-only-password').decode()})
result = urllib.request.urlopen(request, timeout=30).read()
assert b'CI-81' in result and b'Beispiel' in result and b'.pkcs7' not in result
print('Container authentication and unsigned XML export verified.')
