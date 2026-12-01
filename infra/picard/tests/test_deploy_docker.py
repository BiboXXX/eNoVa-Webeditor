"""Opt-in real Docker tests; use only ephemeral, isolated CI project names."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import uuid

SPEC = importlib.util.spec_from_file_location('enova_deploy', Path(__file__).parents[1] / 'deploy.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).strip()


class LocalRegistryDeployment(MODULE.Deployment):
    def sync(self):
        # Git objects are local fixtures; ancestry validation still runs normally.
        pass

    def run(self, args):
        if args[:2] == ['docker', 'pull']:
            return ''  # Fixture images are built locally, never published.
        return super().run(args)


@unittest.skipUnless(os.environ.get('ENOVA_DEPLOY_DOCKER_TESTS') == '1', 'requires root and CI Docker')
class DockerDeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert os.geteuid() == 0
        cls.fixture = tempfile.TemporaryDirectory(prefix='enova-images-')
        root = Path(cls.fixture.name)
        cls.repo = root / 'repo'
        command('git', 'init', '-b', 'main', str(cls.repo))
        command('git', '-C', str(cls.repo), 'config', 'user.email', 'ci@example.invalid')
        command('git', '-C', str(cls.repo), 'config', 'user.name', 'CI')
        cls.revisions = []
        cls.images = []
        command('docker', 'pull', 'alpine:3.21')
        for number in range(3):
            (cls.repo / 'version').write_text(str(number))
            command('git', '-C', str(cls.repo), 'add', 'version')
            command('git', '-C', str(cls.repo), 'commit', '-m', 'fixture ' + str(number))
            revision = command('git', '-C', str(cls.repo), 'rev-parse', 'HEAD')
            cls.revisions.append(revision)
            (root / 'Dockerfile').write_text(
                'FROM alpine:3.21\n'
                'LABEL org.opencontainers.image.source="' + MODULE.SOURCE + '"\n'
                'LABEL org.opencontainers.image.revision="' + revision + '"\n'
                + ('RUN touch /ok\n' if number < 2 else '')
                + 'USER 10001:10001\nCMD ["sleep", "3600"]\n')
            ref = MODULE.REPOSITORY + ':' + revision
            command('docker', 'build', '-t', ref, str(root))
            cls.images.append(command('docker', 'image', 'inspect', '--format', '{{.Id}}', ref))

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix='enova-deployment-')
        self.base = Path(self.folder.name)
        for name in ['control', 'app', 'state']:
            (self.base / name).mkdir(mode=0o700)
        command('git', 'clone', '--bare', str(self.repo), str(self.base / 'github.git'))
        config = {'name': 'enova-ci-' + uuid.uuid4().hex[:12], 'services': {'web': {
            'image': MODULE.REPOSITORY + ':latest', 'init': True, 'read_only': True, 'cap_drop': ['ALL'],
            'security_opt': ['no-new-privileges:true'],
            'healthcheck': {'test': ['CMD', 'test', '-e', '/ok'], 'interval': '1s', 'timeout': '1s', 'retries': 1},
        }}}
        (self.base / 'app/compose.yaml').write_text(json.dumps(config))
        (self.base / 'app/.env').write_text('ENOVA_PASSWORD=synthetic-ci-secret\n')
        self.deploy = LocalRegistryDeployment(self.base)
        self.select(0)

    def tearDown(self):
        self.deploy.compose('down')
        self.folder.cleanup()

    def select(self, index):
        command('docker', 'tag', self.images[index], MODULE.REPOSITORY + ':latest')

    def update(self):
        with self.deploy.locked():
            self.deploy.update()

    def test_initial_noop_upgrade_and_manual_rollback(self):
        self.update()
        original = self.deploy.load()
        self.assertEqual(original['revision'], self.revisions[0])
        self.update()
        self.assertEqual(self.deploy.load(), original)
        self.select(1)
        self.update()
        upgraded = self.deploy.load()
        self.assertEqual(upgraded['previous_image'], self.images[0])
        self.assertEqual(self.deploy.current()['Image'], self.images[1])
        backup = Path(upgraded['backup'])
        self.assertIn('synthetic-ci-secret', (backup / '.env').read_text())
        self.assertEqual((backup / '.env').stat().st_mode & 0o777, 0o600)
        with self.deploy.locked():
            self.deploy.rollback()
        self.assertEqual(self.deploy.current()['Image'], self.images[0])
        self.assertTrue(self.deploy.healthy(self.deploy.current()))

    def test_unhealthy_upgrade_rolls_back_once(self):
        self.update()
        self.select(2)
        with self.assertRaisesRegex(MODULE.Failure, 'wiederhergestellt'):
            self.update()
        self.assertEqual(self.deploy.current()['Image'], self.images[0])
        self.assertTrue(self.deploy.healthy(self.deploy.current()))
        self.assertEqual((self.base / 'app/.env').read_text(), 'ENOVA_PASSWORD=synthetic-ci-secret\n')
        with self.assertRaisesRegex(MODULE.Failure, 'bereits fehlgeschlagen'):
            self.update()
        self.assertEqual(self.deploy.current()['Image'], self.images[0])

    def test_manual_rollback_refuses_config_drift(self):
        self.update()
        self.select(1)
        self.update()
        (self.base / 'app/.env').write_text('ENOVA_PASSWORD=changed-manually\n')
        with self.assertRaisesRegex(MODULE.Failure, 'Zwischenzeitliche'):
            self.deploy.rollback()
        self.assertIn('changed-manually', (self.base / 'app/.env').read_text())
        self.assertEqual(self.deploy.current()['Image'], self.images[1])

    def test_rejects_automatic_downgrade(self):
        self.select(1)
        self.update()
        self.select(0)
        with self.assertRaises(MODULE.Failure):
            self.update()
        self.assertEqual(self.deploy.current()['Image'], self.images[1])

    def test_rejects_unlabelled_image(self):
        self.update()
        command('docker', 'tag', 'alpine:3.21', MODULE.REPOSITORY + ':latest')
        with self.assertRaisesRegex(MODULE.Failure, 'Quellnachweis'):
            self.update()
        self.assertEqual(self.deploy.current()['Image'], self.images[0])

    def test_refuses_symlink_and_writable_control(self):
        override = self.base / 'app/compose.override.yaml'
        override.symlink_to(self.base / 'app/compose.yaml')
        with self.assertRaisesRegex(MODULE.Failure, 'geschützt'):
            with self.deploy.locked():
                pass
        override.unlink()
        (self.base / 'control').chmod(0o777)
        with self.assertRaisesRegex(MODULE.Failure, 'geschützt'):
            with self.deploy.locked():
                pass
        (self.base / 'control').chmod(0o700)


if __name__ == '__main__':
    unittest.main(verbosity=2)
