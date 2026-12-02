#!/usr/bin/env python3
"""Root-owned Unix-socket broker. Fixed eNoVa actions, never a shell or Docker proxy."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import stat
import struct
import subprocess
import threading
import time
import uuid

from deploy import Deployment, Failure, REPOSITORY

PROJECT = 'enova-webeditor'
ACTIONS = {'status', 'config_check', 'logs', 'update', 'rollback', 'job_get'}


class OperationError(Failure):
    def __init__(self, code, phase):
        self.code, self.phase = code, phase
        super().__init__(code)


def classify(stderr):
    text = stderr.lower()
    patterns = [('enova_password', 'legacy_password_required'),
                ('cannot connect to the docker daemon', 'docker_unavailable'),
                ('permission denied', 'permission_denied'),
                ('address already in use', 'port_conflict'),
                ('port is already allocated', 'port_conflict'),
                ('unauthorized', 'registry_auth_required'),
                ('authentication required', 'registry_auth_required'),
                ('pull access denied', 'registry_auth_required'),
                ('yaml', 'invalid_compose')]
    return next((code for pattern, code in patterns if pattern in text), 'command_failed')


class ManagedDeployment(Deployment):
    def run(self, args):
        # Never return stdout/stderr from failures: Docker can echo interpolated secrets.
        phase = args[0]
        if args[:2] == ['docker', 'compose']:
            phase = 'compose_' + next((x for x in args[2:] if x in ('config', 'ps', 'up')), 'operation')
        elif args[0] == 'docker':
            phase = 'docker_' + args[1]
        elif args[0] == 'git':
            phase = 'github_sync_or_ancestry'
        timeout = 600 if phase in ('github_sync_or_ancestry', 'docker_pull') else 180 if phase == 'compose_up' else 15
        try:
            result = subprocess.run(args, cwd=self.app, env=self.environment, check=True, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
            return (result.stdout + ('\n' + result.stderr if phase == 'docker_logs' else '')).strip()
        except subprocess.CalledProcessError as error:
            raise OperationError(classify(error.stderr), phase) from None
        except subprocess.TimeoutExpired:
            raise OperationError('command_timeout', phase) from None
        except OSError:
            raise OperationError('command_unavailable', phase) from None

    def compose(self, *args, active=True):
        # Explicit project identity takes precedence over all .env defaults.
        command = ['docker', 'compose', '--project-name', PROJECT, '--project-directory', str(self.app),
                   '--env-file', str(self.app / '.env'), '-f', str(self.app / 'compose.yaml')]
        if active and self.override.exists():
            command += ['-f', str(self.override)]
        return self.run(command + list(args))

    def current(self):
        info = super().current()
        if info:
            labels = info['Config'].get('Labels') or {}
            if labels.get('com.docker.compose.project') != PROJECT or labels.get('com.docker.compose.service') != 'web':
                raise OperationError('foreign_container_refused', 'container_identity')
        return info


def safe_error(error):
    if isinstance(error, OperationError):
        return {'ok': False, 'error': error.code, 'phase': error.phase}
    text = str(error)
    code = 'unsafe_permissions' if 'geschützt' in text else 'configuration_drift' if ('geändert' in text or 'abweich' in text or 'Zwischenzeitliche' in text) else 'no_predecessor' if 'Vorgänger' in text else 'deployment_failed'
    return {'ok': False, 'error': code}


def safe_events(raw):
    events, omitted = [], 0
    patterns = [('Uvicorn running on', 'server_listening'),
                ('Application startup complete.', 'startup_complete'),
                ('Application shutdown complete.', 'shutdown_complete'),
                ('Started server process', 'server_process_started'),
                ('Finished server process', 'server_process_finished'),
                ('Waiting for application startup.', 'startup_waiting'),
                ('Waiting for application shutdown.', 'shutdown_waiting'),
                ('Exception in ASGI application', 'application_exception'),
                ('Shutting down', 'shutdown_started')]
    for line in raw.splitlines()[-100:]:
        stamp, separator, message = line.partition(' ')
        timestamp = stamp if separator and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z', stamp) else None
        event = next((name for pattern, name in patterns if pattern in message), None)
        if event:
            events.append({'time': timestamp, 'event': event})
        else:
            omitted += 1
    return {'events': events, 'omitted_lines': omitted, 'raw_logs_exposed': False}


class Operations:
    def __init__(self, base):
        self.base = Path(base)
        self.deploy = ManagedDeployment(base)
        self.job_lock = threading.Lock()
        self.records_lock = threading.Lock()
        self.records = {}
        self.folder = self.base / 'state/ops-jobs'
        self.folder.mkdir(mode=0o700, exist_ok=True)
        self.deploy.trusted(self.folder)
        for path in sorted(self.folder.glob('*.json'), key=lambda p: p.stat().st_mtime)[-20:]:
            if not re.fullmatch('[a-f0-9]{32}.json', path.name):
                continue
            self.deploy.trusted(path)
            record = json.loads(path.read_text())
            if record.get('status') == 'running':
                record.update(status='interrupted', result={'ok': False, 'error': 'service_restarted_check_status'})
                Deployment.write(path, record)
            self.records[path.stem] = record

    def trusted(self):
        for path in [Path('/opt'), Path('/opt/docker'), self.base, self.base/'control',
                     self.base/'app', self.base/'state', self.base/'github.git']:
            self.deploy.trusted(path)
        self.deploy.fingerprint()

    @contextlib.contextmanager
    def read_locked(self):
        self.trusted()
        with (self.base/'state/update.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                raise OperationError('update_in_progress', 'lock') from None
            yield

    def config(self):
        value = json.loads(self.deploy.compose('config', '--format', 'json'))
        if value.get('name') != PROJECT or set(value.get('services', {})) != {'web'}:
            raise OperationError('foreign_project_refused', 'compose_identity')
        web = value['services']['web']
        image = web.get('image', '')
        if not re.fullmatch(re.escape(REPOSITORY) + r':(latest|[0-9a-f]{40})|local/enova-pinned:[a-f0-9]{64}', image):
            raise OperationError('foreign_image_refused', 'compose_identity')
        ports = []
        for port in web.get('ports', []):
            if not isinstance(port, dict) or port.get('host_ip') != '127.0.0.1' or str(port.get('target')) != '8080' or not str(port.get('published','')).isdigit():
                raise OperationError('non_loopback_port_refused', 'compose_identity')
            ports.append(int(port['published']))
        if not ports or web.get('privileged') or web.get('volumes') or web.get('network_mode'):
            raise OperationError('unsafe_compose_refused', 'compose_identity')
        return {'project': PROJECT, 'service': 'web', 'image': image, 'loopback_ports': ports,
                'legacy_password_in_compose': 'ENOVA_PASSWORD' in (self.base/'app/compose.yaml').read_text()}

    def status(self):
        config = self.config()
        container = self.deploy.current()
        if not container:
            return {'ok': True, 'config': config, 'container': None}
        state = container['State']
        revision = (container['Config'].get('Labels') or {}).get('org.opencontainers.image.revision', '')
        return {'ok': True, 'config': config, 'container': {
            'id': container['Id'], 'image_id': container['Image'],
            'running': bool(state.get('Running')), 'health': state.get('Health', {}).get('Status', 'not_configured'),
            'exit_code': state.get('ExitCode'), 'restart_count': container.get('RestartCount'),
            'revision': revision if re.fullmatch('[a-f0-9]{40}', revision) else None}}

    def logs(self):
        self.config()
        container = self.deploy.current()
        if not container:
            return {'ok': True, 'container': None, 'events': [], 'omitted_lines': 0}
        raw = self.deploy.run(['docker', 'logs', '--tail', '100', '--since', '15m', '--timestamps', container['Id']])
        return {'ok': True, **safe_events(raw)}

    def save(self, record):
        with self.records_lock:
            self.records[record['id']] = record.copy()
            Deployment.write(self.folder/(record['id']+'.json'), record)
            while len(self.records) > 20:
                oldest = next(iter(self.records))
                del self.records[oldest]
                (self.folder/(oldest+'.json')).unlink(missing_ok=True)

    def start(self, action):
        if not self.job_lock.acquire(blocking=False):
            return {'ok': False, 'error': 'operation_in_progress'}
        record = {'id': uuid.uuid4().hex, 'action': action, 'status': 'running', 'started': int(time.time())}
        try:
            self.save(record)
            threading.Thread(target=self.worker, args=(record.copy(),), daemon=True).start()
            return {'ok': True, **record}
        except Exception:
            self.job_lock.release()
            raise

    def worker(self, record):
        try:
            self.trusted()
            with self.deploy.locked():
                self.config()
                if record['action'] == 'rollback' and Path('/etc/systemd/system/enova-update.timer').exists():
                    # The next timer tick must not immediately undo an intentional rollback.
                    self.deploy.run(['systemctl', 'disable', '--now', 'enova-update.timer'])
                getattr(self.deploy, record['action'])()
                result = self.status()
            record.update(status='succeeded', result=result)
        except (Failure, OSError, ValueError, KeyError) as error:
            record.update(status='failed', result=safe_error(error))
        finally:
            record['finished'] = int(time.time())
            self.save(record)
            self.job_lock.release()

    def dispatch(self, request):
        if not isinstance(request, dict) or not isinstance(request.get('action'), str) or request['action'] not in ACTIONS:
            return {'ok': False, 'error': 'invalid_request'}
        action = request['action']
        keys = {'action', 'job_id'} if action == 'job_get' else {'action'}
        if set(request) != keys:
            return {'ok': False, 'error': 'invalid_request'}
        if action == 'job_get':
            identity = request['job_id']
            if not isinstance(identity, str) or not re.fullmatch('[a-f0-9]{32}', identity):
                return {'ok': False, 'error': 'invalid_request'}
            with self.records_lock:
                return {'ok': True, **self.records[identity]} if identity in self.records else {'ok': False, 'error': 'unknown_job'}
        try:
            self.trusted()
            if action in ('update', 'rollback'):
                return self.start(action)
            with self.read_locked():
                return {'ok': True, **self.config()} if action == 'config_check' else getattr(self, action)()
        except (Failure, OSError, ValueError, KeyError) as error:
            return safe_error(error)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        try:
            _, uid, _ = struct.unpack('3i', self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i')))
            if uid not in (0, 10000):
                result = {'ok': False, 'error': 'peer_refused'}
            else:
                raw = self.rfile.readline(4097)
                if len(raw) > 4096 or not raw.endswith(b'\n'):
                    raise ValueError('invalid frame')
                result = self.server.operations.dispatch(json.loads(raw, object_pairs_hook=unique_object))
        except (OSError, ValueError, RecursionError, TypeError):
            result = {'ok': False, 'error': 'invalid_request'}
        try:
            payload = json.dumps(result).encode() + b'\n'
            if len(payload) > 65536:
                payload = b'{"ok":false,"error":"response_limit"}\n'
            self.wfile.write(payload)
        except OSError:
            pass


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    def __init__(self, path, operations):
        self.operations = operations
        self.capacity = threading.BoundedSemaphore(8)
        super().__init__(str(path), Handler)

    def process_request(self, request, address):
        if self.capacity.acquire(blocking=False):
            super().process_request(request, address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.capacity.release()

    def handle_error(self, request, address):
        pass  # No raw exception/secret-bearing diagnostics in the service journal.


def main():
    os.umask(0o077)
    if os.geteuid() != 0:
        raise SystemExit('Root required')
    operations = Operations('/opt/docker/enova')
    operations.trusted()
    folder = operations.base/'ops-socket'
    operations.deploy.trusted(folder)
    path = folder/'control.sock'
    if path.exists() or path.is_symlink():
        info = path.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != 0:
            raise SystemExit('Unsafe socket path')
        path.unlink()
    with Server(path, operations) as server:
        os.chown(path, 0, 10000)
        os.chmod(path, 0o660)
        server.serve_forever()


if __name__ == '__main__':
    main()
