"""Root CI only: real Docker metadata + Unix peer credentials + read-only mount."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0,str(Path(__file__).parents[1]))
from ops_host import Operations,Server,PROJECT
from ops_client import request
from deploy import REPOSITORY

assert os.geteuid()==0

def run(*args):return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT).strip()

class FixtureOperations(Operations):
    def trusted(self):
        for name in ['control','app','state','github.git']:
            self.deploy.trusted(self.base/name)
        self.deploy.fingerprint()

with tempfile.TemporaryDirectory(prefix='eops-') as name:
    base=Path(name)
    base.chmod(0o755)
    for child in ['control','app','state','github.git','socket']:(base/child).mkdir(mode=0o700)
    (base/'socket').chmod(0o750)
    os.chown(base/'socket',0,10000)
    image=REPOSITORY+':'+'1'*40
    (base/'Dockerfile').write_text('FROM alpine:3.21\nRUN touch /ok\nUSER 10001:10001\nCMD ["sh","-c","echo PRIVATE-DOCUMENT; echo \'INFO: Application startup complete.\' >&2; sleep 3600"]\n')
    run('docker','build','-t',image,str(base))
    config={'name':PROJECT,'services':{'web':{'image':image,'init':True,'read_only':True,
        'user':'10001:10001','cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],
        'environment':{'ENOVA_PASSWORD':'PRIVATE-PASSWORD'},
        'ports':['127.0.0.1:8087:8080'],
        'healthcheck':{'test':['CMD','test','-e','/ok'],'interval':'1s','timeout':'1s','retries':1}}}}
    (base/'app/compose.yaml').write_text(json.dumps(config))
    (base/'app/.env').write_text('')
    ops=FixtureOperations(base)
    compose=['docker','compose','-f',str(base/'app/compose.yaml')]
    path=base/'socket/control.sock'
    server=Server(path,ops)
    os.chown(path,0,10000)
    path.chmod(0o660)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        run(*compose,'up','-d','--wait')
        result=request('status',socket_path=str(path))
        assert result['ok'] and result['container']['health']=='healthy',result
        assert 'PRIVATE-PASSWORD' not in json.dumps(result)
        result=request('logs',socket_path=str(path))
        assert result['ok'] and result['events'],result
        assert 'PRIVATE-DOCUMENT' not in json.dumps(result)
        # The real development image uses UID 10000 and sees only this read-only directory.
        code="""import json,socket; from pathlib import Path; from ops_client import request
p='/broker/control.sock'
r=request('status',socket_path=p)
assert r['ok'] and r['container']['health']=='healthy',r
assert not Path('/var/run/docker.sock').exists()
assert not Path('/opt/docker/enova/app').exists()
try: Path('/broker/forbidden').write_text('no')
except OSError: pass
else: raise AssertionError('socket directory writable')
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
 s.connect(p); s.sendall(b'{"action":"logs","container":"zigbee2mqtt"}\\n'); r=json.loads(s.makefile('rb').readline())
 assert r['error']=='invalid_request',r
print('Authorized peer, fixed project, secret filtering and read-only socket mount verified')
"""
        run('docker','run','--rm','--read-only','--cap-drop=ALL','--network=none',
            '--user','10000:10000','-v',str(base/'socket')+':/broker:ro',
            'local/enova-project-mcp:0.1.0','python','-c',code)
        # Deliberately relaxed fixture filesystem permissions prove SO_PEERCRED still rejects others.
        (base/'socket').chmod(0o755);path.chmod(0o666)
        denied="from ops_client import request; r=request('status',socket_path='/broker/control.sock'); assert r.get('error')=='peer_refused',r"
        run('docker','run','--rm','--read-only','--cap-drop=ALL','--network=none','--user','10001:10001',
            '-v',str(base/'socket')+':/broker:ro','local/enova-project-mcp:0.1.0','python','-c',denied)
        print('Real Docker status/logs, authorized UID 10000 and denied UID 10001 passed')
    finally:
        server.shutdown();server.server_close();thread.join()
        run(*compose,'down')
