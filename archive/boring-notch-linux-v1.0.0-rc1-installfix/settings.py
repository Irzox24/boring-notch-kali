"""Local, validated, atomically saved settings. No capture or system changes."""
import json, os, tempfile
from pathlib import Path

DEFAULTS={'hover':True,'always_title':False,'reduced_motion':False,
          'sensitivity':'Normal','desktop_notifications':False,'autostart':True}
SENSITIVITY={'Low':.70,'Normal':1.,'High':1.35}

def config_dir():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'boring-notch'

def clean(data):
    data=data if isinstance(data,dict) else {}
    return {k:(data[k] if k in data and (type(data[k]) is bool if type(v) is bool else isinstance(data[k],str) and data[k] in SENSITIVITY) else v) for k,v in DEFAULTS.items()}

def atomic_write(path,data,mode=0o600):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.bn-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

class Settings:
    def __init__(self,path=None,ephemeral=False):
        self.path=None if ephemeral else Path(path or config_dir()/'settings.json')
        self.error='';self.values=DEFAULTS.copy()
        if self.path is not None:
            try:self.values=clean(json.loads(self.path.read_text()))
            except FileNotFoundError:pass
            except (OSError,ValueError,UnicodeError):self.error='Settings unreadable - defaults used'
    def __getitem__(self,k):return self.values[k]
    def save(self,new):
        new=clean(new)
        try:
            if self.path is not None:atomic_write(self.path,(json.dumps(new,indent=2)+'\n').encode())
        except OSError as e:
            self.error='Could not save settings';return False
        self.values=new;self.error='';return True
    def toggle(self,key):
        if key not in DEFAULTS:raise ValueError('Unknown setting')
        new=self.values.copy()
        if key=='sensitivity':new[key]=list(SENSITIVITY)[(list(SENSITIVITY).index(new[key])+1)%len(SENSITIVITY)]
        else:new[key]=not new[key]
        return self.save(new)
    def reset(self):return self.save(DEFAULTS.copy())
    def signature(self):return tuple(self.values.items()),self.error

def managed():return (config_dir()/'service-install.json').is_file()
