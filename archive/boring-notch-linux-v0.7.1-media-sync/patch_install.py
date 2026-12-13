"""Apply the media sync hotfix only to the known v0.7 installation."""
import hashlib,json,os,shutil,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
HASH=json.loads((HERE/'hashes.json').read_text())
FILES=tuple(HASH['old'])

def matches(root, expected):
    return all((root/n).is_file() and not (root/n).is_symlink() and hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in expected.items())

def active(target):
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if p.stat().st_uid!=os.getuid() or (p/'cwd').resolve()!=target: continue
            args=(p/'cmdline').read_bytes().split(b'\0')
            if any(a.rsplit(b'/',1)[-1]==b'notch.py' for a in args): return True
        except (OSError,RuntimeError): continue
    return False

def copy(src,dst):
    fd,tmp=tempfile.mkstemp(dir=dst.parent,prefix='.bn071-')
    os.close(fd)
    try: shutil.copy2(src,tmp);os.replace(tmp,dst)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def apply(target,rollback=False):
    if target==HERE or not all((target/n).is_file() for n in ('run.sh','motion.py','dashboard.py','agenda.py')):
        raise ValueError('Invalid target directory.')
    if active(target): raise ValueError('Close the running notch first (right-click or pkill).')
    marker=target/'.v0.7.1-backup-path'
    if rollback:
        if not marker.is_file() or not matches(target,HASH['new']): raise ValueError('Not an unmodified v0.7.1 installation with backup.')
        backup=Path(marker.read_text().strip()).resolve()
        if backup.parent!=target or not backup.name.startswith('.v0.7.1-backup.') or not matches(backup,HASH['old']): raise ValueError('Backup verification failed.')
        try:
            for n in FILES:copy(backup/n,target/n)
            if not matches(target,HASH['old']):raise ValueError('Rollback verification failed.')
            marker.unlink()
        except Exception:
            for n in FILES:copy(HERE/n,target/n)
            raise
        print('ROLLBACK_OK: v0.7');return
    if matches(target,HASH['new']):print('UPDATE_OK: v0.7.1 already installed');return
    if marker.exists() or not matches(target,HASH['old']) or not matches(HERE,HASH['new']):
        raise ValueError('Source does not match known v0.7 or patch is invalid; no files changed.')
    for n in FILES:compile((HERE/n).read_bytes(),n,'exec')
    backup=Path(tempfile.mkdtemp(dir=target,prefix='.v0.7.1-backup.'))
    for n in FILES:shutil.copy2(target/n,backup/n)
    try:
        for n in FILES:copy(HERE/n,target/n)
        if not matches(target,HASH['new']):raise ValueError('Update verification failed.')
        marker.write_text(str(backup)+'\n')
    except Exception:
        for n in FILES:copy(backup/n,target/n)
        marker.unlink(missing_ok=True);raise
    print('UPDATE_OK: v0.7.1 Media Sync');print('Backup:',backup)

if __name__=='__main__':
    try:apply(Path(sys.argv[2] if len(sys.argv)>2 else Path.home()/'Projects/boring-notch-linux-v0.5-alpha').resolve(strict=True),sys.argv[1]=='rollback')
    except (OSError,ValueError,RuntimeError) as exc:print(exc,file=sys.stderr);sys.exit(1)
