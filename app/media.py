"""Client for the previously installed Boring Notch local bridge, no new capture."""
from song_alerts import spotify_tracks
import json, math, os, queue, subprocess, threading, time
from http.client import HTTPConnection, HTTPException
from collections import OrderedDict
from urllib.parse import urlsplit
from artwork import SPOTIFY, candidate, fetch_art

URL = 'http://127.0.0.1:%d/state?audio=' % int(os.getenv('BN_PORT', '18742'))
ART_CACHE_BYTES = 8 * 1024 * 1024
ART_CACHE_ITEMS = 40
ART_RETRY = (.2, 1., 4., 15., 45.)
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


def choose(media, previous=None, preferred='Auto'):
    if preferred!='Auto':
        matches=[m for m in media if str(m.get('service','')).removeprefix(PREFIX).lower().split('.')[0].startswith(preferred.lower())]
        if matches:media=matches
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
        self.spotify=()
        self.preferred='Auto'
        self.art_enabled=True
        self.refresh = threading.Event()
        self.art_changed = threading.Condition(self.lock)
        self.art_pending = set()
        self.art_song = None
        self.art_attempt = 0
        self.art_due = None
        self.art_cache = OrderedDict()
        self.cache_bytes = 0
        self.missing_since = 0.
        self.missing_checks = 0
        # No queue of obsolete tracks. A second slot can start the current
        # request while a skipped track is still waiting on a network timeout.
        self.threads = [threading.Thread(target=f,daemon=True)
                        for f in (self.poll,self.artwork,self.artwork,self.commands)]

    def start(self):
        for t in self.threads: t.start()

    def close(self):
        self.stop.set()
        with self.art_changed:self.art_changed.notify_all()
        # A full queue already wakes the worker; don't block GTK on shutdown.
        try: self.actions.put_nowait(None)
        except queue.Full: pass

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
        media_revision=None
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
                    # Audio frames change much more often than media metadata.
                    generation=str(revision).split('-',1)[0]
                    if revision is None or generation!=media_revision:
                        self.spotify=spotify_tracks(data['media'])
                        media_revision=generation
                    previous_audio = audio
                    track = choose(data["media"], track,self.preferred)
                    if track.get("status") == "Playing" and number(track.get("sampled")) is not None and number(track.get("position")) is not None:
                        track["position_time"] = time.monotonic()
                        elapsed = max(0, track["position_time"] - track["sampled"])
                        pos = track["position"] + int(elapsed * (number(track.get("rate")) or 1) * 1e6)
                        track["position"] = max(0, min(pos, number(track.get("length")) or pos))
                    bands = data["bands"] if self.visible and track.get("status") == "Playing" and data["audio"] == "live" else [0]*16
                    with self.lock:
                        self._select_art(track)
                        self.snapshot = (track, bands, data["audio"], True)
                    if revision is None:
                        self.stop.wait(.043 if self.visible and track.get("status") == "Playing" else .6)
                except (OSError, HTTPException, ValueError, TypeError, AttributeError):
                    conn.close()
                    revision = None
                    media_revision=None
                    self.spotify=()
                    track = {}
                    with self.lock:
                        self.snapshot = ({}, [0]*16, "offline", False)
                        self._select_art(track)
                    self.stop.wait(.5)
        finally:
            conn.close()

    def _select_art(self, track):
        """Called under lock before publishing the new bridge snapshot."""
        song = (track.get('service'), track.get('title'), track.get('artist'), track.get('length'))
        url = track.get('art') if self.art_enabled else ''
        if not isinstance(url, str):
            url = ''
        if not url and self.art_enabled and str(song[0]).lower().startswith('org.mpris.mediaplayer2.spotify'):
            if self.art_song == song and self.wanted_art:
                # A transient, incomplete MPRIS update for the same track.
                track['art'] = self.wanted_art
                return
            now = time.monotonic()
            if song != self.art_song or not self.missing_since:
                self.missing_since, self.missing_checks = now, 0
            elif self.missing_checks < 2 and now-self.missing_since >= (.3, 1.5)[self.missing_checks]:
                self.refresh.set()
                self.missing_checks += 1
        else:
            self.missing_since = 0.
        if url == self.wanted_art and song == self.art_song:
            return
        self.art_song = song
        self.wanted_art = url
        self.art_attempt = 0
        self.art_due = None
        self.art = ('', b'')
        if url in self.art_cache:
            self.art_cache.move_to_end(url)
            self.art = (url, self.art_cache[url])
        elif url:
            self.art_due = 0.
        self.art_changed.notify_all()

    def _retry_art(self, url):
        self.art = (url, b'')
        if self.art_attempt < len(ART_RETRY):
            self.art_due = time.monotonic() + ART_RETRY[self.art_attempt]
            self.art_attempt += 1
        else:
            self.art_due = None

    def reject_art(self, url, data):
        """A complete HTTP response can still contain an undecodable image."""
        with self.art_changed:
            if self.art_cache.get(url) is data:
                self.cache_bytes -= len(self.art_cache.pop(url))
            if self.wanted_art == url and self.art[1] is data:
                self._retry_art(url)
                self.art_changed.notify_all()

    def artwork(self):
        while True:
            with self.art_changed:
                while True:
                    if self.stop.is_set():
                        return
                    url = self.wanted_art
                    if self.art_due is None or url in self.art_pending:
                        self.art_changed.wait()
                        continue
                    delay = self.art_due - time.monotonic()
                    if delay > 0:
                        self.art_changed.wait(delay)
                        continue
                    self.art_pending.add(url)
                    self.art_due = None
                    target = candidate(url, self.art_attempt)
                    break
            try:
                data = fetch_art(target)
            except (OSError, ValueError, HTTPException, subprocess.SubprocessError):
                data = b''
            with self.art_changed:
                self.art_pending.remove(url)
                if self.stop.is_set():
                    return
                if url == self.wanted_art:
                    if not data:
                        self._retry_art(url)
                    else:
                        self.art = (url, data)
                        self.art_due = None
                        if SPOTIFY.fullmatch(url):
                            self.art_cache[url] = data
                            self.cache_bytes += len(data)
                            while self.cache_bytes > ART_CACHE_BYTES or len(self.art_cache) > ART_CACHE_ITEMS:
                                _, evicted = self.art_cache.popitem(last=False)
                                self.cache_bytes -= len(evicted)
                self.art_changed.notify_all()

    def commands(self):
        while not self.stop.is_set():
            item = self.actions.get()
            if item is None or self.stop.is_set(): return
            track,action = item
            ok = control(track,action)
            print('[BN-STANDALONE] CONTROL',action,'OK' if ok else 'NOT_SENT',flush=True)
            if ok: self.refresh.set()
            if ok and action in ('ShuffleToggle','RepeatCycle') and self.on_control:
                self.on_control()
