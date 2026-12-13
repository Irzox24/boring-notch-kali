"""User-only service migration and health diagnostics for Boring Notch Linux."""
import base64, ctypes, ctypes.util, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request
from settings import Settings, config_dir, atomic_write

HERE=Path(__file__).resolve().parent
AUDIO='boring-notch-audio.service'
UI='boring-notch-standalone.service'
MARK='service-install.json'


def config_home():return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
def paths():
    home=config_home()
    return {'audio':home/'systemd/user'/AUDIO,'ui':home/'systemd/user'/UI,'desktop':home/'autostart/boring-notch.desktop',
            'menu':Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'applications/boring-notch-linux.desktop'}
def marker():return config_dir()/MARK

def quote(path):
    s=str(path)
    if any(c in s for c in '\n\r\t\\"%$`'):raise ValueError('Installation path contains unsupported special characters')
    return '"'+s+'"'

def files(root):
    run=quote(root/'run.sh');bridge=quote(root/'audio_bridge.py');manage=quote(root/'manage.sh')
    return {'audio':f'''[Unit]
Description=Boring Notch standalone audio spectrum bridge
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 -u {bridge}
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
'''.encode(),'ui':f'''[Unit]
Description=Boring Notch Linux standalone dashboard
Wants={AUDIO}
After={AUDIO}
PartOf=graphical-session.target
StartLimitIntervalSec=60
StartLimitBurst=3

[Service]
Type=simple
ExecStart=/bin/bash {run} --edge
Restart=on-failure
RestartSec=3
'''.encode(),'desktop':f'''[Desktop Entry]
Type=Application
Name=Boring Notch Linux
Comment=Standalone Wayland dashboard
Exec=/bin/bash {manage} login
Terminal=false
StartupNotify=false
X-KDE-autostart-enabled=true
'''.encode(),'menu':f'''[Desktop Entry]
Type=Application
Name=Boring Notch Linux
Comment=Open the standalone Wayland dashboard
Exec=/bin/bash {manage} start
Icon=multimedia-player
Terminal=false
StartupNotify=false
Categories=AudioVideo;Player;
'''.encode()}

def ctl(*args,check=True,quiet=False):
    return subprocess.run(['systemctl','--user',*args],check=check,timeout=25,stdout=subprocess.DEVNULL if quiet else None)
def active(unit):return ctl('is-active','--quiet',unit,check=False).returncode==0

def snapshot(path):
    if path.is_symlink():raise ValueError(f'Refusing to overwrite symlink: {path}')
    if not path.exists():return None
    if not path.is_file():raise ValueError(f'Not a regular file: {path}')
    return {'data':base64.b64encode(path.read_bytes()).decode(),'mode':path.stat().st_mode&0o777}
def old_bytes(snap):return base64.b64decode(snap['data']) if snap is not None else b''
def restore_file(path,snap):
    if snap is None:path.unlink(missing_ok=True)
    else:atomic_write(path,old_bytes(snap),snap['mode'])
def digest(b):return hashlib.sha256(b).hexdigest()

def read_mark(root):
    m=json.loads(marker().read_text())
    if m['root']!=str(root):raise ValueError('Managed installation points to another directory')
    return m

def process_running(root):
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or (proc/'cwd').resolve()!=root:continue
            if any(a.rsplit(b'/',1)[-1]==b'notch.py' for a in (proc/'cmdline').read_bytes().split(b'\0')):return True
        except (OSError,RuntimeError):continue
    return False

def ensure_stopped(root):
    if process_running(root):raise ValueError('Close the running notch first (right-click or manage.sh stop).')

def bridge_http(timeout=.7):
    opener=build_opener(ProxyHandler({}))
    req=Request('http://127.0.0.1:18742/state?audio=0',headers={'X-Boring-Notch':'0.2'})
    try:
        with opener.open(req,timeout=timeout) as res:
            data=json.loads(res.read(65536))
            return res.status==200 and data.get('version')=='0.2.0'
    except (OSError,ValueError):return False

def bridge_ready():
    end=time.monotonic()+7
    while time.monotonic()<end:
        if bridge_http() and active(AUDIO):return True
        time.sleep(.25)
    return False

def import_env():
    keys=[k for k in ('WAYLAND_DISPLAY','DISPLAY','XDG_SESSION_TYPE','XDG_CURRENT_DESKTOP','XDG_SESSION_DESKTOP','DBUS_SESSION_BUS_ADDRESS','XDG_RUNTIME_DIR') if os.environ.get(k)]
    if keys:ctl('import-environment',*keys)

def restore(root,force=False):
    m=read_mark(root);p=paths()
    if not force:
        for k,path in p.items():
            cur=snapshot(path);previous=m['old'][k]
            if cur!=previous and (cur is None or digest(old_bytes(cur))!=m['installed'][k]):
                raise ValueError(f'Installed file changed: {path}; backup retained, no overwrite')
    ctl('stop',UI,check=False);ensure_stopped(root)
    if active(AUDIO):ctl('stop',AUDIO)
    for k,path in p.items():restore_file(path,m['old'][k])
    ctl('daemon-reload')
    if m['audio_active']:ctl('start',AUDIO)
    marker().unlink()
    print('SERVICE_RESTORE_OK (previous unit and autostart restored)')

def install(root):
    if marker().exists():
        m=read_mark(root)
        if not all(p.is_file() and not p.is_symlink() and digest(p.read_bytes())==m['installed'][k] for k,p in paths().items()):
            raise ValueError('Managed files changed; inspect backup before continuing')
        print('SERVICE_INSTALL_OK (already configured)');return
    ensure_stopped(root)
    for n in ('run.sh','audio_bridge.py','manage.sh','notch.py'):
        if not (root/n).is_file():raise ValueError('Run install.sh before configuring services')
    ctl('show-environment',quiet=True)
    p=paths();new=files(root);old={k:snapshot(path) for k,path in p.items()}
    legacy=old_bytes(old['audio'])
    if old['audio'] is not None and b'/plasma/plasmoids/io.boringnotch.kde/contents/backend/audio_bridge.py' not in legacy:
        raise ValueError('Existing audio unit not recognized; refusing overwrite')
    if old['ui'] is not None or active(UI):raise ValueError('Standalone unit already exists outside this installer')
    if old['menu'] is not None:raise ValueError('Application menu entry already exists; refusing overwrite')
    desk=old_bytes(old['desktop'])
    if old['desktop'] is not None and (b'run.sh' not in desk or b'Boring Notch' not in desk or str(root).encode() not in desk):
        raise ValueError('Existing autostart not recognized; refusing overwrite')
    audio_active=active(AUDIO)
    if old['audio'] is None and audio_active:raise ValueError('Audio service active from another installation')
    m={'root':str(root),'old':old,'audio_active':audio_active,'installed':{k:digest(v) for k,v in new.items()}}
    atomic_write(marker(),json.dumps(m,indent=2).encode())
    try:
        if old['audio'] is not None or audio_active:ctl('stop',AUDIO)
        for k,path in p.items():atomic_write(path,new[k],0o644)
        ctl('daemon-reload');ctl('start',AUDIO)
        if not bridge_ready():raise RuntimeError('Independent audio bridge did not respond')
    except Exception:
        try:restore(root,force=True)
        except Exception as err:print('Automatic restore incomplete; backup retained:',marker(),err,file=sys.stderr)
        raise
    print('SERVICE_INSTALL_OK: independent audio bridge ready')
    print('Backup:',marker())

def start(root,login=False):
    read_mark(root)
    if login and not Settings()['autostart']:
        print('AUTOSTART_DISABLED');return
    if not os.environ.get('WAYLAND_DISPLAY') or os.environ.get('XDG_SESSION_TYPE','wayland')!='wayland':raise ValueError('Run from your KDE Wayland desktop session')
    if active(UI):print('ALREADY_RUNNING');return
    ensure_stopped(root);import_env();ctl('start',UI)
    print('START_REQUESTED: use manage.sh status or logs to verify')

def version_text():
    try:
        data=json.loads((HERE/'version.json').read_text())
        return f"{data.get('name','Boring Notch Linux')} {data.get('version','unknown')} ({data.get('channel','unknown')})"
    except (OSError,ValueError,TypeError):return 'Boring Notch Linux version metadata unavailable'

def library_available(name, soname):
    found=ctypes.util.find_library(name)
    if found:return True
    try:ctypes.CDLL(soname);return True
    except OSError:return False

def doctor(root):
    """Read-only diagnostics; no services, files, or desktop settings are changed."""
    checks=[]
    def add(name,ok,detail=''):
        checks.append((name,bool(ok),detail))
    add('Installation files',root.is_dir() and (root/'notch.py').is_file() and (root/'audio_bridge.py').is_file(),str(root))
    add('Wayland session',bool(os.environ.get('WAYLAND_DISPLAY')) and os.environ.get('XDG_SESSION_TYPE','wayland')=='wayland',os.environ.get('WAYLAND_DISPLAY','not set'))
    add('Python runtime',sys.version_info >= (3,10),sys.version.split()[0])
    add('GTK 3 runtime',library_available('gtk-3','libgtk-3.so.0'))
    add('Cairo runtime',library_available('cairo','libcairo.so.2'))
    add('GTK Layer Shell runtime',library_available('gtk-layer-shell','libgtk-layer-shell.so.0'),'required for native Wayland layer surface')
    add('PulseAudio/PipeWire tools',bool(shutil.which('pactl') and shutil.which('parec')),'pactl and parec')
    try:
        subprocess.run(['systemctl','--user','show-environment'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
        systemd=True
    except (OSError,subprocess.SubprocessError):systemd=False
    add('systemd user manager',systemd)
    managed_ok=False
    try:managed_ok=marker().is_file() and read_mark(root).get('root')==str(root)
    except (OSError,ValueError,KeyError,TypeError):pass
    add('Managed integration',managed_ok,'service-install marker')
    audio_active=active(AUDIO) if systemd else False;ui_active=active(UI) if systemd else False
    add('Independent audio service',audio_active,AUDIO)
    http_ok=bridge_http() if systemd else False
    add('Audio bridge HTTP',http_ok,'127.0.0.1:18742')
    add('Notch UI service',ui_active,UI)
    running=process_running(root)
    add('Notch process',running,'single-instance process')
    legacy=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'plasma/plasmoids/io.boringnotch.kde'
    if legacy.exists():
        print('[WARN] Legacy KDE Plasmoid is still installed; it is not required by the independent service.')
    print(version_text())
    for name,ok,detail in checks:
        print(f"[{'PASS' if ok else 'WARN'}] {name}"+(f': {detail}' if detail else ''))
    required=('Installation files','Wayland session','Python runtime','GTK 3 runtime','Cairo runtime','GTK Layer Shell runtime','PulseAudio/PipeWire tools','systemd user manager','Managed integration','Independent audio service','Audio bridge HTTP')
    failed=[name for name,ok,_ in checks if name in required and not ok]
    if failed:
        print('DOCTOR_RESULT: NEEDS_ATTENTION - '+', '.join(failed))
        return 1
    print('DOCTOR_RESULT: PASS' if ui_active and running else 'DOCTOR_RESULT: PASS (UI is currently stopped)')
    return 0

def uninstall(root):
    if not marker().is_file():
        print('SERVICE_UNINSTALL_SKIPPED: no managed integration marker');return
    restore(root)
    print('SERVICE_UNINSTALL_OK: previous user integration restored; app data preserved')

def main():
    cmd=sys.argv[1] if len(sys.argv)==2 else ''
    if cmd not in ('install','restore','uninstall','start','login','stop','status','logs','doctor','verify'):
        raise ValueError('Usage: manage.sh install|start|stop|status|logs|doctor|verify|uninstall|restore')
    if cmd=='install':install(HERE)
    elif cmd in ('restore','uninstall'):uninstall(HERE) if cmd=='uninstall' else restore(HERE)
    elif cmd in ('start','login'):start(HERE,cmd=='login')
    elif cmd=='stop':ctl('stop',UI,check=False)
    elif cmd=='status':ctl('--no-pager','status',UI,AUDIO,check=False)
    elif cmd in ('doctor','verify'):sys.exit(doctor(HERE))
    else:subprocess.run(['journalctl','--user','-u',UI,'-u',AUDIO,'-b','-n','80','--no-pager'],check=False)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError) as e:print('SERVICE_ERROR:',e,file=sys.stderr);sys.exit(1)
