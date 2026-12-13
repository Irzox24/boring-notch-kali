"""Persistent, bounded references to local files. No copy, move, deletion or upload."""
from pathlib import Path
from urllib.parse import urlsplit, unquote_to_bytes
import json, os, tempfile

MAX_ITEMS = 64
PAGE_SIZE = 3
MAX_URI = 16384

def local_path(uri):
    if not isinstance(uri, str) or not uri or len(uri)>MAX_URI: return None
    try:
        u=urlsplit(uri)
        if u.scheme!='file' or u.netloc.lower() not in ('','localhost') or u.query or u.fragment: return None
        # Keep the original lexical path; don't dereference symlinks or touch disks.
        raw=unquote_to_bytes(u.path)
        if not raw.startswith(b'/') or b'\0' in raw or len(raw)>4096: return None
        p=os.fsdecode(raw)
        if p=='/' or any(ord(c)<32 or ord(c)==127 for c in p): return None
        return os.path.normpath(p)
    except (ValueError,UnicodeError): return None

def uri_for(path):
    return Path(path).as_uri()

def state_file():
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'boring-notch'/'shelf.json'

class Shelf:
    def __init__(self, file=None):
        self.file=Path(file) if file is not None else state_file()
        self.items=();self.error=''
        try:
            with self.file.open('rb') as f: data=json.loads(f.read(2*1024*1024+1))
            if not isinstance(data,list): raise ValueError('invalid shelf')
            found=[]
            for uri in data[:MAX_ITEMS]:
                p=local_path(uri)
                if p and p not in found: found.append(p)
            self.items=tuple(found)
        except FileNotFoundError: pass
        except (OSError, ValueError, UnicodeError): self.error='Shelf could not be read'
    def commit(self,items):
        try:
            self.file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix='.shelf-',dir=self.file.parent)
            try:
                with os.fdopen(fd,'w',encoding='utf-8') as f:
                    json.dump([uri_for(p) for p in items],f,ensure_ascii=True);f.write('\n')
                os.replace(tmp,self.file)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
        except (OSError,ValueError,UnicodeError):
            self.error='Shelf could not be saved';return False
        self.error='';self.items=tuple(items);return True
    def add(self,uris):
        # Drop order is preserved; duplicates stay where they are.
        current=list(self.items);n=0;valid=0
        for uri in uris:
            p=local_path(uri)
            if p is None: continue
            valid+=1
            if p in current: continue
            if len(current)>=MAX_ITEMS: continue
            current.append(p);n+=1
        if n and not self.commit(current): return 0,'Shelf could not be saved',False
        if n: return n,f'{n} item'+('s' if n!=1 else '')+' added to Shelf',True
        if valid and len(current)>=MAX_ITEMS: return 0,'Shelf full (64 items)',False
        if valid: return 0,'Already on Shelf',True
        return 0,'Only local files or folders supported',False
    def remove(self,index):
        if not 0<=index<len(self.items): return False
        return self.commit(self.items[:index]+self.items[index+1:])
    def pages(self): return max(1,(len(self.items)+PAGE_SIZE-1)//PAGE_SIZE)
    def visible(self,page): return self.items[page*PAGE_SIZE:(page+1)*PAGE_SIZE]
