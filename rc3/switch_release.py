"""Local RC2A <-> RC3 switch. The previous tree and user data stay in place."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import service_manager as sm

HERE = Path(__file__).resolve().parent
RC2A = Path.home()/'.local/opt/boring-notch-linux-rc2a'
RC3 = Path.home()/'.local/opt/boring-notch-linux-rc3'
BACKUP = Path.home()/'.local/state/boring-notch/backups/rc2a-before-rc3'
MANIFEST = 'rc3-manifest.json'


def verify(root, hashes):
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f'Invalid release directory: {root}')
    for name, expected in hashes.items():
        p = root/name
        if p.parent != root or p.is_symlink() or not p.is_file() or sm.digest(p.read_bytes()) != expected:
            raise ValueError(f'File mismatch: {p}')


def integration(root):
    marker = (BACKUP/'service-install.json').read_bytes()
    info = json.loads(marker)
    if info['root'] != str(RC2A):
        raise ValueError('Unexpected RC2A marker')
    files = sm.files(root)
    for key,path in sm.paths().items():
        data = (BACKUP/path.name).read_bytes()
        if sm.digest(data) != info['installed'][key] or data != sm.files(RC2A)[key]:
            raise ValueError(f'Invalid backup: {path.name}')
    if root == RC3:
        info.update(root=str(root),installed={k:sm.digest(v) for k,v in files.items()})
        marker = json.dumps(info, indent=2).encode()
    return {**files,'marker':marker}


def apply(blobs):
    for k, path in sm.paths().items():
        sm.atomic_write(path, blobs[k], 0o644)
    sm.atomic_write(sm.marker(), blobs['marker'])


def start_and_check(root):
    sm.ctl('daemon-reload')
    sm.ctl('start',sm.AUDIO)
    if not sm.bridge_ready():
        raise RuntimeError('Audio bridge failed')
    sm.ctl('start',sm.UI)
    time.sleep(2)
    if not sm.process_running(root) or not sm.active(sm.UI) or not sm.active(sm.AUDIO):
        raise RuntimeError('Expected UI and backend are not running')
    subprocess.run(['bash',str(root/'manage.sh'),'doctor'],check=True,timeout=20)
    for unit, program in ((sm.AUDIO,'audio_bridge.py'),(sm.UI,'run.sh')):
        cmd = subprocess.check_output(['systemctl','--user','show','-p','ExecStart','--value',unit],text=True)
        if str(root/program) not in cmd:
            raise RuntimeError(f'Wrong ExecStart: {unit}')


def switch(target, dry_run):
    current = Path(json.loads(sm.marker().read_text())['root'])
    if current not in (RC2A, RC3):
        raise ValueError('Unknown installation')
    manifest = json.loads((HERE/MANIFEST).read_text())
    verify(RC2A, manifest['baseline'])
    if target == RC3:
        verify(HERE, manifest['files'])
        if os.path.lexists(RC3):
            verify(RC3,manifest['files'])
            if (RC3/MANIFEST).read_bytes() != (HERE/MANIFEST).read_bytes():
                raise ValueError('Existing RC3 manifest mismatch')
    before, after = integration(current), integration(target)
    for k,p in {**sm.paths(),'marker':sm.marker()}.items():
        if p.is_symlink() or p.read_bytes()!=before[k]:
            raise ValueError(f'Integration changed: {p}')
    check = HERE if target == RC3 else RC2A
    subprocess.run(['bash',str(check/'run.sh'),'--check'],check=True,timeout=10)
    print(f'Validated {current} -> {target}',flush=True)
    if dry_run or current==target:
        return
    if target == RC3 and not os.path.lexists(RC3):
        RC3.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=RC3.parent) as td:
            stage=Path(td)/'app'
            stage.mkdir(mode=0o700)
            for name in [*manifest['files'],MANIFEST]:
                shutil.copy2(HERE/name,stage/name)
            verify(stage,manifest['files'])
            stage.rename(RC3)
    try:
        sm.ctl('stop',sm.UI,sm.AUDIO)
        apply(after)
        start_and_check(target)
    except BaseException:
        print('Activation failed. Restoring prior release.',flush=True)
        sm.ctl('stop',sm.UI,sm.AUDIO,check=False)
        apply(before)
        start_and_check(current)
        raise
    print('ACTIVE:',target)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['install','rollback'])
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    with (BACKUP/'switch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        switch(RC3 if args.action=='install' else RC2A,args.dry_run)
