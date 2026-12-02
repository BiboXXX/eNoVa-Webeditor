"""Client for the fixed, local eNoVa operations protocol; no Docker client."""
import json
import os
import re
import socket
import sys

ACTIONS = {'status', 'logs', 'config_check', 'update', 'rollback', 'job_get'}


def request(action, job_id=None, socket_path=None):
    if action not in ACTIONS or (action == 'job_get') != (job_id is not None):
        return {'ok': False, 'error': 'invalid_request'}
    if job_id is not None and not re.fullmatch('[a-f0-9]{32}', job_id):
        return {'ok': False, 'error': 'invalid_request'}
    path = socket_path or os.environ.get('ENOVA_OPS_SOCKET', '')
    if not path:
        return {'ok': False, 'error': 'operations_not_configured'}
    payload = {'action': action}
    if job_id is not None:
        payload['job_id'] = job_id
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(40)
            connection.connect(path)
            connection.sendall(json.dumps(payload).encode() + b'\n')
            with connection.makefile('rb') as stream:
                raw = stream.readline(65537)
            if len(raw) > 65536 or not raw.endswith(b'\n'):
                raise ValueError('invalid response')
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError('invalid response')
            return result
    except (OSError, ValueError):
        return {'ok': False, 'error': 'operations_unavailable'}


if __name__ == '__main__':
    args = sys.argv[1:]
    result = request(args[0], args[1] if len(args) == 2 else None,
                     socket_path='/opt/docker/enova/ops-socket/control.sock') if len(args) in (1, 2) else {'ok': False, 'error': 'invalid_request'}
    print(json.dumps(result, indent=2))
    sys.exit(0 if result.get('ok') else 1)
