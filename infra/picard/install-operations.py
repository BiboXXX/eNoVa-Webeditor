#!/usr/bin/env python3
"""One-time, reviewed root installer. Never invoked through the project MCP."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from deploy import Deployment, Failure
from ops_client import request as operations_request

BASE = Path('/opt/docker/enova')
CONTROL = BASE/'control'
UNIT = Path('/etc/systemd/system/enova-operations.service')
# Filled from the previously published, supported development installation.
LEGACY = {".dockerignore": '09494cac81d3f20ef4e0ff7391c01d5402ee1fd578dec6224ce2ada2daa6bfe8', 'Dockerfile': '22d4e816d5700f8c90be351dd2e76a5597deaeb1b06910f3fd060d9bebd331e0', 'server.py': 'a65b9a0d7527f3b8262d3fa94130b46406e0673b73673c302d53b296db3d576e', 'deploy.py': 'aa355454b999a37a823a505ab5c475bc5dba95d7b66da566108039a1626d1bcb', 'compose.yaml': 'cb4f9183b147134cc6a7a0f283ac93e7a8face531d28f1a6ebe2ac5fca40d67a'}
FILES = {".dockerignore": CONTROL/".dockerignore", 'install-operations.py': CONTROL/'install-operations.py', 'Dockerfile': CONTROL/'Dockerfile', 'server.py': CONTROL/'server.py',
         'ops_client.py': CONTROL/'ops_client.py', 'ops_host.py': CONTROL/'ops_host.py',
         'compose.ops.yaml': CONTROL/'compose.override.yaml',
         'enova-operations.service': UNIT}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, log):
    with log.open('ab') as stream:
        subprocess.run(args, check=True, stdout=stream, stderr=stream, timeout=600,
                       env={'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': '/root'})


def compose(*args):
    return ['docker','compose','--project-directory',str(CONTROL),'-f',str(CONTROL/'compose.yaml'),
            '-f',str(CONTROL/'compose.override.yaml'),*args]


def install():
    source = Path(__file__).resolve().parent
    repo = source.parents[1]
    deploy = Deployment(BASE)
    for path in [Path('/opt'), Path('/opt/docker'), BASE, CONTROL, BASE/'state', repo, source]:
        deploy.trusted(path)
    if repo == BASE or BASE in repo.parents:
        raise Failure('Installer aus separatem root-eigenem Checkout starten, nicht aus workspace.')
    revision = subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],text=True).strip():
        raise Failure('Quellcheckout verändert; festen Commit verwenden.')
    for name in ['deploy.py','compose.yaml']:
        deploy.trusted(CONTROL/name)
        if digest(CONTROL/name) != LEGACY[name]:
            raise Failure('Installierte Steuerdatei weicht ab; gezielt abgleichen: '+name)
    before = {}
    for name,target in FILES.items():
        deploy.trusted(source/name)
        if target.exists() or target.is_symlink():
            deploy.trusted(target)
            if name not in LEGACY or digest(target) not in (LEGACY[name],digest(source/name)):
                raise Failure('Zieldatei existiert oder wurde verändert; kein Überschreiben: '+str(target))
            before[name] = digest(target)
        else:
            before[name] = None
    backup = Path(tempfile.mkdtemp(prefix='ops-install-',dir=BASE/'state'))
    for name,target in FILES.items():
        if before[name]:
            shutil.copyfile(target,backup/name)
            (backup/name).chmod(0o600)
    manifest={'revision':revision,'before':before,'installed':{n:digest(source/n) for n in FILES}}
    Deployment.write(backup/'manifest.json',manifest)
    for name,target in FILES.items():
        if (digest(target) if target.exists() else None) != before[name]:
            raise Failure('Zwischenzeitliche Änderung; Installation gestoppt. Sicherung: '+str(backup))
    folder = BASE/'ops-socket'
    if folder.exists() or folder.is_symlink():
        deploy.trusted(folder)
        if any(folder.iterdir()):
            raise Failure('Socketordner ist nicht leer; vorhandene Einrichtung prüfen.')
    else:
        folder.mkdir(mode=0o750)
    os.chown(folder,0,10000)
    folder.chmod(0o750)
    (BASE/'state/ops-jobs').mkdir(mode=0o700,exist_ok=True)
    deploy.trusted(BASE/'state/ops-jobs')
    for name,target in FILES.items():
        shutil.copyfile(source/name,target)
        target.chmod(0o644)
    log=backup/'install.log'
    print('Private Rücknahmebasis: '+str(backup),flush=True)
    run(compose('config','--quiet'),log)
    run(compose('build','workspace'),log)
    run(['systemctl','daemon-reload'],log)
    run(['systemctl','enable','--now',UNIT.name],log)
    for attempt in range(100):
        if (folder/'control.sock').is_socket():
            break
        time.sleep(0.1)
    else:
        raise Failure('Hostdienst nicht bereit. Private Diagnose: '+str(log))
    run(['systemctl','is-active','--quiet',UNIT.name],log)
    response=operations_request('config_check',socket_path=str(folder/'control.sock'))
    if response.get('error') in ('operations_unavailable','invalid_request'):
        raise Failure('Hostprotokoll nicht bereit; Sicherung: '+str(backup))
    run(compose('up','-d','--wait','--no-deps','workspace'),log)
    run(compose('restart','tunnel'),log)
    print('Installiert aus '+revision+'. MCP-Werkzeuge anschließend neu einlesen/verbinden.')
    print('Lesender Test: python3 /opt/docker/enova/control/ops_client.py config_check')


def restore(folder):
    folder = Path(folder)
    deploy=Deployment(BASE)
    if folder.is_symlink() or folder.parent != BASE/'state' or not folder.name.startswith('ops-install-'):
        raise Failure('Ungültiger Sicherungspfad.')
    deploy.trusted(folder)
    for name in ["deploy.py","compose.yaml"]:
        deploy.trusted(CONTROL/name)
        if digest(CONTROL/name) != LEGACY[name]:
            raise Failure("Steuerdatei verändert; Rücknahme gestoppt: "+name)
    manifest=json.loads((folder/'manifest.json').read_text())
    for path in (BASE/'state/ops-jobs').glob('*.json'):
        if json.loads(path.read_text()).get('status') == 'running':
            raise Failure('Produktionsjob läuft oder wurde nicht abgeglichen; nicht währenddessen zurücknehmen.')
    for name,target in FILES.items():
        deploy.trusted(target)
        if digest(target) != manifest['installed'][name]:
            raise Failure('Drift an '+str(target)+'; Rücknahme gestoppt.')
    log=folder/'restore.log'
    run(['systemctl','disable','--now',UNIT.name],log)
    for name,target in FILES.items():
        if manifest['before'][name]:
            shutil.copyfile(folder/name,target)
            target.chmod(0o644)
        else:
            target.unlink()
    run(['systemctl','daemon-reload'],log)
    run(['docker','compose','--project-directory',str(CONTROL),'-f',str(CONTROL/'compose.yaml'),
         'up','-d','--wait','--no-deps','workspace'],log)
    run(['docker','compose','--project-directory',str(CONTROL),'-f',str(CONTROL/'compose.yaml'),'restart','tunnel'],log)
    print('Betriebszugang zurückgenommen; App und Workspace erhalten.')


if __name__ == '__main__':
    os.umask(0o077)
    try:
        if os.geteuid()!=0:
            raise Failure('Als root ausführen.')
        if len(sys.argv)==1:
            install()
        elif len(sys.argv)==3 and sys.argv[1]=='restore':
            restore(sys.argv[2])
        else:
            raise Failure('Aufruf: install-operations.py [restore SICHERUNGSORDNER]')
    except (Failure,OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        print(str(error) if isinstance(error,Failure) else 'Installation fehlgeschlagen; private install.log im zuletzt angelegten state/ops-install-Ordner lokal prüfen.',file=sys.stderr)
        sys.exit(1)
