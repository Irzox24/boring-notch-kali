"""Client for the previously installed Boring Notch local bridge, no new capture."""
import json, math, os, queue, subprocess, threading, time
from http.client import HTTPConnection, HTTPException
from urllib.request import Request, urlopen
from urllib.parse import urlsplit, unquote

URL = 'http://127.0.0.1:%d/state?audio=' % int(os.getenv('BN_PORT', '18742'))
LIMIT = 2 * 1024 * 1024
PREFIX = 'org.mpris.MediaPlayer2.'
PATH = '/org/mpris/MediaPlayer2'
IFACE = PREFIX + 'Player'
# The actual MPRIS interface is org.mpris.MediaPlayer2.Player.
ACTIONS = {'Previous','PlayPause','Next','ShuffleToggle','RepeatCycle'}


def number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def normalize(data):
    if data.get('version') != '0.2.0':
        raise ValueError('Unsupported bridge version')
    bands = data.get('bands', [])
    if not isinstance(bands, list) or len(bands) != 16:
        bands = [0] * 16
    bands = [max(0, min(1, number(v) or 0)) for v in bands]
    media = data.get('media', [])
    if not isinstance(media, list):
        media = []
    media = [m for m in media if isinstance(m, dict) and isinstance(m.get('title'), str) and m['title']]
    return {'online': True, 'bands': bands, 'audio': str(data.get('audioState', 'waiting')), 'media': media}


def choose(media, previous=None):
    if not media: return {}
    playing = [m for m in media if m.get('status') == 'Playing']
    candidates = playing or media
    if previous:
        if previous.get("service"):
            for m in candidates:
                if m.get("service") == previous["service"]:
                    return m
        for m in candidates:
            if (m.get('title'), m.get('artist')) == (previous.get('title'), previous.get('artist')):
                return m
    return candidates[0]


def stamp(value):
    v = number(value)
    if v is None: return '--:--'
    s = max(0, int(v / 1000000))
    return f'{s//60}:{s%60:02}'


def run(*args):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=2).strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def unwrap(v):
    return v.get('data') if isinstance(v, dict) and 'data' in v else v


def getprop(service, prop):
    try:
        return unwrap(json.loads(run('busctl','--user','--json=short','get-property',service,PATH,IFACE,prop)))
    except (ValueError, TypeError):
        return None


def metadata(v):
    if isinstance(v, list):
        v = {k:x for item in v if isinstance(item,dict) for k,x in item.items()}
    return {k:unwrap(x) for k,x in v.items()} if isinstance(v,dict) else {}


def artist_string(a):
    return ', '.join(map(str,a)) if isinstance(a,list) else str(a or '')


def match_player(track):
    listing = run('busctl','--user','--no-pager','--no-legend','--full','list')
    matches = []
    for line in listing.splitlines():
        fields = line.split()
        if not fields or not fields[0].startswith(PREFIX): continue
        service = fields[0]
        if track.get('service') and track['service'] != service:
            continue
        m = metadata(getprop(service,'Metadata'))
        if m.get('xesam:title') == track.get('title') and artist_string(m.get('xesam:artist')) == str(track.get('artist') or ''):
            matches.append((service,getprop(service,'PlaybackStatus')))
    if len(matches) == 1: return matches[0][0]
    selected = [name for name,status in matches if status == track.get('status')]
    return selected[0] if len(selected) == 1 else None


def control(track, action):
    seeking = isinstance(action, tuple) and len(action)==2 and action[0]=='SeekFraction'
    if (not seeking and (not isinstance(action,str) or action not in ACTIONS)) or not track.get('title'): return False
    service = match_player(track)
    if not service: return False
    try:
        args = ['busctl','--user','call',service,PATH,IFACE]
        if seeking:
            frac = number(action[1])
            if frac is None or not 0<=frac<=1 or getprop(service,'CanSeek') is not True: return False
            current = metadata(getprop(service,'Metadata'))
            if current.get('xesam:title') != track.get('title') or artist_string(current.get('xesam:artist')) != str(track.get('artist') or ''): return False
            tid = current.get('mpris:trackid'); length = number(current.get('mpris:length'))
            if not isinstance(tid,str) or not tid.startswith('/') or tid=='/org/mpris/MediaPlayer2/TrackList/NoTrack' or not length or length<=0: return False
            args += ['SetPosition','ox',tid,str(min(int(length)-1,int(length*frac)))]
        elif action in ('ShuffleToggle','RepeatCycle'):
            if getprop(service,'CanControl') is not True: return False
            prop='Shuffle' if action=='ShuffleToggle' else 'LoopStatus'
            value=getprop(service,prop)
            if prop=='Shuffle':
                if not isinstance(value,bool): return False
                typ,new='b','false' if value else 'true'
            else:
                if value not in ('None','Playlist','Track'): return False
                typ,new='s',{'None':'Playlist','Playlist':'Track','Track':'None'}[value]
            args=['busctl','--user','set-property',service,PATH,IFACE,prop,typ,new]
        else: args += [action]
        subprocess.run(args,check=True,timeout=3,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return True
    except (OSError,subprocess.SubprocessError): return False


def fetch_art(url):
    if not isinstance(url,str) or not url: return b''
    parts = urlsplit(url)
    try:
        if parts.scheme == 'file' and parts.netloc in ('','localhost'):
            path = unquote(parts.path)
            if not os.path.isfile(path): return b''
            with open(path,'rb') as f: data = f.read(LIMIT+1)
        elif parts.scheme == 'https':
            with urlopen(Request(url,headers={'User-Agent':'BoringNotchLinux/0.5'}),timeout=3) as f:
                if urlsplit(f.geturl()).scheme != 'https': return b''
                data = f.read(LIMIT+1)
        else: return b''
        return data if len(data) <= LIMIT else b''
    except (OSError,ValueError): return b''


class Client:
    def __init__(self):
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.snapshot = ({}, [0]*16, 'offline', False)
        self.art = ('',b'')
        self.wanted_art = ''
        self.actions = queue.Queue(maxsize=3)
        self.on_control = None
        self.visible = True
        self.refresh = threading.Event()
        self.art_changed = threading.Event()
        self.threads = [threading.Thread(target=f,daemon=True) for f in (self.poll,self.artwork,self.commands)]

    def start(self):
        for t in self.threads: t.start()

    def close(self):
        self.stop.set()
        self.art_changed.set()

    def read(self):
        with self.lock: return self.snapshot, self.art

    def send(self,track,action):
        try: self.actions.put_nowait((dict(track),action))
        except queue.Full: pass

    def poll(self):
        track = {}
        url = urlsplit(URL)
        conn = HTTPConnection(url.hostname, url.port, timeout=1.2)
        revision = None
        previous_audio = False
        try:
            while not self.stop.is_set():
                try:
                    audio = self.visible and track.get("status") == "Playing"
                    path = url.path + "?" + url.query + str(int(audio))
                    if revision is not None:
                        path += "&watch=1"
                        if self.refresh.is_set():
                            self.refresh.clear()
                            path += "&refresh=1"
                        elif previous_audio == audio:
                            path += "&since=" + revision
                    conn.request("GET", path, headers={"X-Boring-Notch":"0.2"})
                    response = conn.getresponse()
                    if response.status != 200:
                        raise ValueError("Bridge error")
                    payload = json.loads(response.read(65536))
                    data = normalize(payload)
                    revision = payload.get("rev")
                    previous_audio = audio
                    track = choose(data["media"], track)
                    if track.get("status") == "Playing" and number(track.get("sampled")) is not None and number(track.get("position")) is not None:
                        elapsed = max(0, time.monotonic() - track["sampled"])
                        pos = track["position"] + int(elapsed * (number(track.get("rate")) or 1) * 1e6)
                        track["position"] = max(0, min(pos, number(track.get("length")) or pos))
                    bands = data["bands"] if self.visible and track.get("status") == "Playing" and data["audio"] == "live" else [0]*16
                    with self.lock:
                        self.snapshot = (track, bands, data["audio"], True)
                        art = track.get("art") or ""
                        if art != self.wanted_art:
                            self.wanted_art = art
                            self.art_changed.set()
                    if revision is None:
                        self.stop.wait(.043 if self.visible and track.get("status") == "Playing" else .6)
                except (OSError, HTTPException, ValueError, TypeError, AttributeError):
                    conn.close()
                    revision = None
                    track = {}
                    with self.lock:
                        self.snapshot = ({}, [0]*16, "offline", False)
                        self.wanted_art = ""
                        self.art_changed.set()
                    self.stop.wait(.5)
        finally:
            conn.close()

    def artwork(self):
        previous = None
        while not self.stop.is_set():
            self.art_changed.wait()
            self.art_changed.clear()
            if self.stop.is_set():
                return
            with self.lock: url = self.wanted_art
            if url != previous:
                data = fetch_art(url)
                with self.lock:
                    if url == self.wanted_art: self.art = (url,data)
                previous = url

    def commands(self):
        while not self.stop.is_set():
            try: track,action = self.actions.get(timeout=.2)
            except queue.Empty: continue
            ok = control(track,action)
            print('[BN-STANDALONE] CONTROL',action,'OK' if ok else 'NOT_SENT',flush=True)
            if ok: self.refresh.set()
            if ok and action in ('ShuffleToggle','RepeatCycle') and self.on_control:
                self.on_control()
