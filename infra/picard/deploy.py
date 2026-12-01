#!/usr/bin/env python3
"""Root-owned, single-project GitHub/image sync. Never execute workspace files."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

SOURCE = 'https://github.com/BiboXXX/eNoVa-Webeditor'
REPOSITORY = 'ghcr.io/biboxxx/enova-webeditor'


class Failure(RuntimeError):
    pass


class Deployment:
    def __init__(self, base):
        self.base = Path(base)
        self.app = self.base / 'app'
        self.state = self.base / 'state'
        self.override = self.app / 'compose.override.yaml'
        self.environment = dict(PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
                                HOME='/root', LANG='C.UTF-8', GIT_TERMINAL_PROMPT='0')

    def run(self, args):
        # Captured output can contain private config: never include it in errors/logs.
        try:
            return subprocess.run(args, cwd=self.app, env=self.environment, check=True,
                                  text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=600).stdout.strip()
        except (subprocess.SubprocessError, OSError) as exc:
            raise Failure('Befehl fehlgeschlagen: ' + args[0] + ' (Ausgabe privat gehalten)') from exc

    def trusted(self, path):
        path = Path(path)
        info = path.lstat()
        if path.is_symlink() or info.st_uid != 0 or info.st_mode & 0o022:
            raise Failure('Pfad muss root gehören und vor fremden Schreibzugriffen geschützt sein: ' + str(path))

    def fingerprint(self):
        result = {}
        for path in [self.app / 'compose.yaml', self.app / '.env', self.override]:
            if path.exists() or path.is_symlink():
                self.trusted(path)
                result[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            else:
                result[path.name] = None
        return result

    @contextlib.contextmanager
    def locked(self):
        for path in [self.base, self.base / 'control', self.app, self.state, self.base / 'github.git']:
            self.trusted(path)
        self.fingerprint()
        with (self.state / 'update.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    @staticmethod
    def write(path, value):
        fd, temporary = tempfile.mkstemp(prefix='.enova-', dir=path.parent)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(value, stream, indent=2)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def git(self, *args):
        return self.run(['git', '--git-dir=' + str(self.base / 'github.git'),
                         '-c', 'core.hooksPath=/dev/null', *args])

    def sync(self):
        # Bare, root-owned copy: no checkout, hooks, builds or workspace overwrite.
        self.git('fetch', '--no-tags', SOURCE + '.git', 'refs/heads/main:refs/heads/main')

    def compose(self, *args, active=True):
        command = ['docker', 'compose', '--project-directory', str(self.app),
                   '--env-file', str(self.app / '.env'), '-f', str(self.app / 'compose.yaml')]
        if active and self.override.exists():
            command += ['-f', str(self.override)]
        return self.run(command + list(args))

    def candidate(self):
        config = json.loads(self.compose('config', '--format', 'json', active=False))
        if set(config['services']) != {'web'}:
            raise Failure('Nur der feste Dienst web ist erlaubt.')
        ref = config['services']['web']['image']
        if not re.fullmatch(re.escape(REPOSITORY) + r':(latest|[0-9a-f]{40})', ref):
            raise Failure('ENOVA_IMAGE_TAG muss latest oder ein vollständiger Quellcommit sein.')
        self.run(['docker', 'pull', ref])
        info = self.image(ref)
        labels = info['Config'].get('Labels') or {}
        revision = labels.get('org.opencontainers.image.revision', '')
        if labels.get('org.opencontainers.image.source') != SOURCE or not re.fullmatch('[0-9a-f]{40}', revision):
            raise Failure('Image hat keinen passenden Quellnachweis.')
        self.git('merge-base', '--is-ancestor', revision, 'refs/heads/main')
        return info['Id'], revision

    def image(self, ref):
        return json.loads(self.run(['docker', 'image', 'inspect', ref]))[0]

    def current(self):
        ids = self.compose('ps', '--all', '--quiet', 'web').splitlines()
        if not ids:
            return None
        if len(ids) != 1:
            raise Failure('Mehr als ein Webcontainer gefunden.')
        return json.loads(self.run(['docker', 'inspect', ids[0]]))[0]

    @staticmethod
    def healthy(container):
        return container and container['State'].get('Running') and container['State'].get('Health', {}).get('Status') == 'healthy'

    def up(self):
        self.compose('up', '-d', '--no-deps', '--no-build', '--pull', 'never',
                     '--wait', '--wait-timeout', '120', 'web')
        if not self.healthy(self.current()):
            raise Failure('Webcontainer ist nicht healthy.')

    def pin(self, image):
        if not re.fullmatch('sha256:[0-9a-f]{64}', image):
            raise Failure('Ungültige lokale Image-ID.')
        ref = 'local/enova-pinned:' + image.split(':')[1]
        self.run(['docker', 'image', 'tag', image, ref])
        return ref

    def activate(self, image):
        self.write(self.override, {'services': {'web': {'image': self.pin(image)}}})

    def load(self):
        path = self.state / 'deployment.json'
        if not path.exists():
            return None
        self.trusted(path)
        return json.loads(path.read_text())

    def guard(self, fingerprint, image):
        current = self.current()
        if self.fingerprint() != fingerprint or (current['Image'] if current else None) != image:
            raise Failure('Zwischenzeitliche Konfigurations-/Containeränderung; keine Überschreibung.')

    def snapshot(self, current):
        folder = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=self.state))
        for path in [self.app / 'compose.yaml', self.app / '.env', self.override, self.state / 'deployment.json']:
            if path.exists():
                target = folder / path.name
                target.write_bytes(path.read_bytes())
                target.chmod(0o600)
        self.write(folder / 'container.json', current)
        if current:
            self.pin(current['Image'])
        return folder

    def change(self, image, revision, previous, prior_state):
        before = self.fingerprint()
        old_image = previous['Image'] if previous else None
        backup = self.snapshot(previous)
        self.guard(before, old_image)
        self.activate(image)
        attempted = self.fingerprint()
        try:
            self.up()
            self.guard(attempted, image)
        except Failure:
            now = self.current()
            now_image = now['Image'] if now else None
            if self.fingerprint() != attempted or now_image not in (image, old_image, None):
                raise Failure('Update fehlgeschlagen, zugleich Drift: automatische Rücknahme gestoppt. Sicherung: ' + str(backup))
            if old_image and self.healthy(previous):
                self.activate(old_image)
                self.up()
                # Preserve the last successful record, including manual rollback history.
                if prior_state:
                    prior_state['fingerprint'] = self.fingerprint()
                    self.write(self.state / 'deployment.json', prior_state)
                self.write(self.state / 'failed-image.json', {'image': image, 'revision': revision})
                raise Failure('Update fehlgeschlagen; vorheriger gesunder Container wiederhergestellt. Sicherung: ' + str(backup))
            # First install has no known good predecessor. Restore configuration only.
            old_override = backup / self.override.name
            if old_override.exists():
                self.override.write_bytes(old_override.read_bytes())
            else:
                self.override.unlink(missing_ok=True)
            raise Failure('Erststart fehlgeschlagen; kein gesunder Vorgänger verfügbar. Container prüfen. Sicherung: ' + str(backup))
        self.write(self.state / 'deployment.json', {
            'image': image, 'revision': revision, 'fingerprint': self.fingerprint(),
            'previous_image': old_image, 'previous_revision': prior_state['revision'] if prior_state else None,
            'backup': str(backup), 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        })
        print('eNoVa bereit: ' + revision + ' / ' + image)

    def update(self):
        original = self.fingerprint()
        current = self.current()
        record = self.load()
        if record and record['fingerprint'] != original:
            raise Failure('Konfiguration geändert; zuerst gezielt bereitstellen und nachweisen.')
        if record and (not current or current['Image'] != record['image']):
            raise Failure('Container weicht vom letzten Nachweis ab; zuerst manuell abgleichen.')
        self.sync()
        image, revision = self.candidate()
        self.guard(original, current['Image'] if current else None)
        if record and current and current['Image'] == image and self.healthy(current):
            # Config changes require a conscious restart, rather than a silent no-op.
            if record and record['fingerprint'] != original:
                raise Failure('Konfiguration geändert; zuerst gezielt bereitstellen und nachweisen.')
            print('GitHub synchronisiert; Container bereits aktuell: ' + revision)
            return
        failed = self.state / 'failed-image.json'
        if failed.exists() and json.loads(failed.read_text())['image'] == image:
            raise Failure('Dieses Image ist bereits fehlgeschlagen; kein erneuter automatischer Wechsel.')
        if record and revision != record['revision']:
            self.git('merge-base', '--is-ancestor', record['revision'], revision)
        self.change(image, revision, current, record)

    def rollback(self):
        record = self.load()
        if not record or not record.get('previous_image') or not record.get('previous_revision'):
            raise Failure('Kein nachgewiesener Vorgänger vorhanden.')
        self.guard(record['fingerprint'], record['image'])
        self.image(record['previous_image'])  # Must actually still be available.
        self.change(record['previous_image'], record['previous_revision'], self.current(), record)

    def status(self):
        record = self.load()
        current = self.current()
        if not record or not self.healthy(current) or current['Image'] != record['image'] or self.fingerprint() != record['fingerprint']:
            raise Failure('Kein nachgewiesener gesunder Installationsstand.')
        print(json.dumps({key: record[key] for key in ['revision', 'image', 'updated_at', 'backup']}))


def main():
    os.umask(0o077)
    if os.geteuid() != 0 or len(sys.argv) != 2 or sys.argv[1] not in ('update', 'rollback', 'status'):
        raise Failure('Als root ausführen: python3 /opt/docker/enova/control/deploy.py update|rollback|status')
    deployment = Deployment('/opt/docker/enova')
    for path in ['/opt', '/opt/docker']:
        deployment.trusted(path)
    with deployment.locked():
        getattr(deployment, sys.argv[1])()


if __name__ == '__main__':
    try:
        main()
    except (Failure, OSError, ValueError, KeyError) as error:
        print(str(error) if isinstance(error, Failure) else 'Konfiguration/Dateizugriff ungültig; private Dateien lokal prüfen.', file=sys.stderr)
        sys.exit(1)
