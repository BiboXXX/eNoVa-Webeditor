import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parents[1]))
from ops_host import ManagedDeployment, Operations, PROJECT, OperationError, safe_events
from deploy import Deployment, REPOSITORY
from ops_client import request


class OperationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        base=Path(self.temp.name)
        (base/'state').mkdir()
        (base/'app').mkdir()
        (base/'app/compose.yaml').write_text('ENOVA_PASSWORD: private-test-value')
        with patch.object(ManagedDeployment,'trusted'):
            self.ops=Operations(base)
        self.ops.trusted=lambda:None
        self.config={'name':PROJECT,'services':{'web':{'image':REPOSITORY+':latest',
                     'ports':[{'host_ip':'127.0.0.1','target':8080,'published':'8087'}],
                     'environment':{'ENOVA_PASSWORD':'private-test-value'}}}}
        self.ops.deploy.compose=lambda *a,**k:json.dumps(self.config)

    def tearDown(self):
        self.temp.cleanup()

    def test_protocol_has_no_arbitrary_arguments(self):
        for value in [None,[],{'action':[]},{'action':'shell'},{'action':'update','argv':['rm']},
                      {'action':'logs','container':'zigbee2mqtt'}, {'action':'config_check','path':'/etc/shadow'},
                      {'action':'job_get','job_id':'../../secrets'}, {'action':'status','action2':'update'}]:
            self.assertEqual(self.ops.dispatch(value)['error'],'invalid_request')
        self.assertEqual(request('shell')['error'],'invalid_request')
        self.assertEqual(request('job_get','../x')['error'],'invalid_request')

    def test_config_exposes_only_fixed_safe_fields(self):
        result=self.ops.config()
        self.assertEqual(result['loopback_ports'],[8087])
        self.assertNotIn('private-test-value',json.dumps(result))
        self.config['services']['foreign']={}
        with self.assertRaises(OperationError):self.ops.config()

    def test_non_loopback_and_foreign_images_refused(self):
        self.config['services']['web']['ports'][0]['host_ip']='0.0.0.0'
        with self.assertRaises(OperationError):self.ops.config()
        self.config['services']['web']['ports'][0]['host_ip']='127.0.0.1'
        self.config['services']['web']['image']='evil:latest'
        with self.assertRaises(OperationError):self.ops.config()

    def test_errors_never_echo_docker_secret_output(self):
        error=subprocess.CalledProcessError(1,['docker'],stderr='ENOVA_PASSWORD private-test-value')
        with patch('ops_host.subprocess.run',side_effect=error):
            with self.assertRaises(OperationError) as caught:self.ops.deploy.run(['docker','compose','config'])
        self.assertEqual(caught.exception.code,'legacy_password_required')
        self.assertNotIn('private-test-value',str(caught.exception))

    def test_logs_are_events_not_redacted_free_text(self):
        result=safe_events('2026-12-02T00:00:00Z INFO: Application startup complete. secret@example.invalid\n2026-12-02T00:00:01Z <xml>private-test-value</xml>')
        self.assertEqual(result['events'][0]['event'],'startup_complete')
        self.assertEqual(result['omitted_lines'],1)
        self.assertNotIn('private-test-value',json.dumps(result))
        self.assertNotIn('secret@example.invalid',json.dumps(result))

    def test_foreign_container_labels_refused(self):
        with patch.object(Deployment,'current',return_value={'Config':{'Labels':{'com.docker.compose.project':'other'}}}):
            with self.assertRaises(OperationError):self.ops.deploy.current()

    def test_async_completion_and_busy_guard(self):
        entered,finish=threading.Event(),threading.Event()
        self.ops.deploy.locked=context=lambda:__import__('contextlib').nullcontext()
        self.ops.status=lambda:{'ok':True,'container':None}
        def update():entered.set();finish.wait(3)
        self.ops.deploy.update=update
        record=self.ops.dispatch({'action':'update'})
        self.assertTrue(entered.wait(1))
        self.assertEqual(self.ops.dispatch({'action':'update'})['error'],'operation_in_progress')
        finish.set()
        for _ in range(100):
            result=self.ops.dispatch({'action':'job_get','job_id':record['id']})
            if result['status']!='running':break
            time.sleep(.01)
        self.assertEqual(result['status'],'succeeded')
        self.assertTrue(result['result']['ok'])
