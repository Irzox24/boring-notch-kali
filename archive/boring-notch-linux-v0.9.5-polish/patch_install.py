"""Hash-checked update from v0.7 / v0.7.1 / v0.8 / v0.9; rollback restores exact prior files."""
import hashlib,json,os,shutil,sys,tempfile
from pathlib import Path
from settings import config_dir
HERE=Path(__file__).resolve().parent
HASH=json.loads((HERE/'hashes.json').read_text())
FILES=tuple(HASH['new'])
MARK='.v0.9.5-backup.json'

def matches(root,expected):
    return all((root/n).is_file() and not (root/n).is_symlink() and hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in expected.items())
def absent(root,names):return all(not os.path.lexists(root/n) for n in names)
def active(target):
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if p.stat().st_uid!=os.getuid() or (p/'cwd').resolve()!=target:continue
            if any(a.rsplit(b'/',1)[-1]==b'notch.py' for a in (p/'cmdline').read_bytes().split(b'\0')):return True
        except (OSError,RuntimeError):continue
    return False

def copy(src,dst):
    fd,tmp=tempfile.mkstemp(dir=dst.parent,prefix='.bn095-');os.close(fd)
    try:shutil.copy2(src,tmp);os.replace(tmp,dst)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def restore(target,backup,expected):
    for n in FILES:
        if n in expected:copy(backup/n,target/n)
        else:(target/n).unlink(missing_ok=True)
    if not matches(target,expected) or not absent(target,set(FILES)-set(expected)):raise RuntimeError('Restore verification failed')

def apply(target,rollback=False):
    if target==HERE or not target.is_dir():raise ValueError('Invalid target directory.')
    if active(target):raise ValueError('Close the running notch first (right-click or pkill).')
    if not matches(HERE,HASH['new']):raise ValueError('Package integrity check failed; no files changed.')
    marker=target/MARK
    if rollback:
        managed=config_dir()/"service-install.json"
        if not marker.is_file() or marker.is_symlink() or not matches(target,HASH['new']):raise ValueError('Expected unchanged v0.9.5 with backup; no files changed.')
        m=json.loads(marker.read_text());version=m['version'];expected=HASH['bases'][version]
        if version!='v0.9' and managed.is_file() and json.loads(managed.read_text()).get('root')==str(target):raise ValueError('Run manage.sh restore before reverting to a pre-v0.9 release.')
        backup=target/m['backup']
        if backup.is_symlink() or backup.resolve().parent!=target or not backup.name.startswith('.v0.9.5-backup.') or not matches(backup,expected):raise ValueError('Backup verification failed.')
        try:restore(target,backup,expected);marker.unlink()
        except Exception:
            for n in FILES:copy(HERE/n,target/n)
            raise
        print('ROLLBACK_OK: '+version);return
    if matches(target,HASH['new']):print('UPDATE_OK: v0.9.5 already installed');return
    version=next((v for v,h in HASH['bases'].items() if matches(target,h) and absent(target,set(FILES)-set(h))),None)
    if marker.exists() or marker.is_symlink() or version is None:raise ValueError('Expected exact v0.7, v0.7.1, v0.8 or v0.9 source; no files changed.')
    for n in FILES:
        if n.endswith('.py'):compile((HERE/n).read_bytes(),n,'exec')
    expected=HASH['bases'][version];backup=Path(tempfile.mkdtemp(dir=target,prefix='.v0.9.5-backup.'))
    for n in expected:shutil.copy2(target/n,backup/n)
    if not matches(backup,expected):raise RuntimeError('Backup verification failed')
    try:
        for n in FILES:copy(HERE/n,target/n)
        if not matches(target,HASH['new']):raise RuntimeError('Update verification failed')
        with marker.open('x') as f:json.dump({'version':version,'backup':backup.name},f)
    except Exception:
        restore(target,backup,expected);marker.unlink(missing_ok=True);raise
    print('UPDATE_OK: v0.9.5 Visual Polish & Performance');print('Previous:',version);print('Backup:',backup)

if __name__=='__main__':
    try:apply(Path(sys.argv[2] if len(sys.argv)>2 else Path.home()/'Projects/boring-notch-linux-v0.5-alpha').resolve(strict=True),sys.argv[1]=='rollback')
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:print(exc,file=sys.stderr);sys.exit(1)
