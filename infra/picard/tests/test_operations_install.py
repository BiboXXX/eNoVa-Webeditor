import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).parents[1]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('install_operations',ROOT/'install-operations.py')
installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.base=self.root/'enova'
        self.repo=self.root/'source'
        source=self.repo/'infra/picard';source.mkdir(parents=True)
        self.unit=self.root/'etc/enova-operations.service';self.unit.parent.mkdir()
        self.targets={n:(self.unit if target==installer.UNIT else self.base/'control'/target.name) for n,target in installer.FILES.items()}
        for name in ['control','state','app','workspace']:(self.base/name).mkdir(parents=True,exist_ok=True)
        self.before={}
        legacy={}
        for name in installer.FILES:
            (source/name).write_bytes((ROOT/name).read_bytes())
        for name in ['Dockerfile','server.py','.dockerignore','deploy.py','compose.yaml']:
            content=('original-'+name).encode()
            (self.base/'control'/name).write_bytes(content)
            self.before[name]=content
            legacy[name]=hashlib.sha256(content).hexdigest()
        (self.base/'app/.env').write_text('PRIVATE-CONFIG')
        (self.base/'workspace/work').write_text('WORK-IN-PROGRESS')
        def git(*args):subprocess.run(['git','-C',str(self.repo),*args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        git('init');git('config','user.email','fixture@example.invalid');git('config','user.name','Fixture');git('add','.');git('commit','-m','reviewed fixture')
        self.calls=[]
        def run(args,log):
            self.calls.append(args)
        self.patches=[patch.object(installer,'BASE',self.base),patch.object(installer,'CONTROL',self.base/'control'),
            patch.object(installer,'UNIT',self.unit),patch.object(installer,'FILES',self.targets),patch.object(installer,'LEGACY',legacy),
            patch.object(installer,'__file__',str(source/'install-operations.py')),
            patch.object(installer.Deployment,'trusted',lambda *a:None),patch.object(installer.os,'chown'),
            patch.object(installer,'run',run),patch.object(Path,'is_socket',lambda p:p.name=='control.sock'),patch.object(installer,'operations_request',return_value={'ok':False,'error':'legacy_password_required'})]
        for p in self.patches:p.start()

    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()

    def test_install_and_restore_preserve_app_and_workspace(self):
        installer.install()
        self.assertEqual((self.base/'app/.env').read_text(),'PRIVATE-CONFIG')
        self.assertEqual((self.base/'workspace/work').read_text(),'WORK-IN-PROGRESS')
        backup=next((self.base/'state').glob('ops-install-*'))
        self.assertEqual((backup/'server.py').read_bytes(),self.before['server.py'])
        self.assertEqual((backup/'server.py').stat().st_mode & 0o777,0o600)
        self.assertTrue(any('build' in c for c in self.calls))
        self.assertFalse(any('web' in c for c in self.calls))
        installer.restore(str(backup))
        self.assertEqual((self.base/'control/server.py').read_bytes(),self.before['server.py'])
        self.assertFalse(self.unit.exists())
        self.assertFalse((self.base/'control/compose.override.yaml').exists())
        self.assertEqual((self.base/'app/.env').read_text(),'PRIVATE-CONFIG')

    def test_preexisting_manual_changes_are_not_overwritten(self):
        path=self.base/'control/server.py';path.write_text('MANUAL')
        with self.assertRaises(installer.Failure):installer.install()
        self.assertEqual(path.read_text(),'MANUAL')
        self.assertFalse(self.unit.exists())
        self.assertFalse(self.calls)

    def test_restore_refuses_newer_manual_changes(self):
        installer.install()
        backup=next((self.base/'state').glob('ops-install-*'))
        path=self.base/'control/server.py';path.write_text('NEWER-MANUAL')
        self.calls.clear()
        with self.assertRaises(installer.Failure):installer.restore(str(backup))
        self.assertEqual(path.read_text(),'NEWER-MANUAL')
        self.assertFalse(self.calls)
