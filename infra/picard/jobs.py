"""Bounded command jobs. The container, not cwd validation, is the security boundary."""
import json
import os
from pathlib import Path
import signal
import subprocess
import threading
import time
import uuid


class Jobs:
    def __init__(self, workspace, state, max_jobs=2, max_output=2 * 1024 * 1024):
        self.workspace = Path(workspace).resolve(strict=True)
        self.state = Path(state)
        self.state.mkdir(parents=True, exist_ok=True)
        self.max_jobs, self.max_output = max_jobs, max_output
        self.lock = threading.Lock()
        self.active = {}
        # A container restart kills its old processes; never pretend these completed.
        for path in self.state.glob('*.json'):
            data = json.loads(path.read_text())
            if data['status'] == 'running':
                data.update(status='interrupted', finished=time.time())
                self._save(data)

    def _save(self, data):
        target = self.state / (data['id'] + '.json')
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(data))
        temporary.replace(target)

    def start(self, argv, cwd='.', timeout=300):
        if (not isinstance(argv, list) or not argv or len(argv) > 256
                or any(not isinstance(x, str) or '\x00' in x for x in argv)):
            raise ValueError('argv must be a nonempty string array')
        if type(timeout) is not int or not 1 <= timeout <= 3600:
            raise ValueError('timeout must be 1..3600 seconds')
        directory = (self.workspace / cwd).resolve(strict=True)
        if not directory.is_relative_to(self.workspace) or not directory.is_dir():
            raise ValueError('cwd must be a directory inside the workspace')
        with self.lock:
            if len(self.active) >= self.max_jobs:
                raise ValueError('job capacity reached; finish or cancel a running job')
            job_id = uuid.uuid4().hex
            data = dict(id=job_id, status='running', started=time.time(),
                        cwd=str(directory.relative_to(self.workspace)), timeout=timeout,
                        output_bytes=0, truncated=False)
            # Do not persist argv: callers might accidentally put secrets in arguments.
            process = subprocess.Popen(argv, cwd=directory, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            self.active[job_id] = process
            self._save(data)
            threading.Thread(target=self._collect, args=(data, process), daemon=True).start()
        return data.copy()

    @staticmethod
    def _kill(process):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _collect(self, data, process):
        expired = threading.Event()

        def terminate():
            expired.set()
            self._kill(process)

        timer = threading.Timer(data['timeout'], terminate)
        timer.start()
        try:
            with (self.state / (data['id'] + '.log')).open('wb') as output:
                while True:
                    chunk = process.stdout.read(8192)
                    if not chunk:
                        break
                    remaining = self.max_output - output.tell()
                    if remaining > 0:
                        output.write(chunk[:remaining])
                        output.flush()
                    if len(chunk) > remaining:
                        data['truncated'] = True
                data['output_bytes'] = output.tell()
            code = process.wait()
            data.update(exit_code=code, finished=time.time(),
                        status='timed_out' if expired.is_set() else
                        ('succeeded' if code == 0 else 'failed'))
        finally:
            timer.cancel()
            self._kill(process)  # Also reap any detached children in the process group.
            process.stdout.close()
            with self.lock:
                self._save(data)
                self.active.pop(data['id'], None)

    def get(self, job_id, offset=0, limit=16384):
        if len(job_id) != 32 or any(c not in '0123456789abcdef' for c in job_id):
            raise ValueError('invalid job id')
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 65536:
            raise ValueError('invalid output window')
        data = json.loads((self.state / (job_id + '.json')).read_text())
        log = self.state / (job_id + '.log')
        output = b''
        if log.exists():
            with log.open('rb') as stream:
                stream.seek(offset)
                output = stream.read(limit)
        data.update(output=output.decode('utf-8', errors='replace'), next_offset=offset + len(output))
        return data

    def cancel(self, job_id):
        self.get(job_id, limit=1)  # Validate the identifier and existence.
        with self.lock:
            process = self.active.get(job_id)
            if process:
                self._kill(process)
        return {'id': job_id, 'cancellation_requested': process is not None}
