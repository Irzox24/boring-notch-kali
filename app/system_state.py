"""Non-blocking local system integration. Only explicit clicks enqueue commands."""
from dataclasses import dataclass, replace
from pathlib import Path
import json, queue, subprocess, threading, time
from agenda import Agenda, read_agenda
from dashboard import Battery, read_battery
import media

@dataclass(frozen=True)
class Sink:
    name: str
    description: str
    volume: int|None
    muted: bool
    bluetooth: bool

@dataclass(frozen=True)
class SystemState:
    battery: Battery=Battery()
    agenda: Agenda=Agenda()
    sinks: tuple=()
    default: str=''
    audio_ok: bool=False
    track_key: tuple=()
    shuffle: bool|None=None
    repeat: str|None=None
    message: str=''
    def current(self): return next((s for s in self.sinks if s.name==self.default),None)
    def next_sink(self):
        if len(self.sinks)<2: return None
        for i,s in enumerate(self.sinks):
            if s.name==self.default: return self.sinks[(i+1)%len(self.sinks)]
        return self.sinks[0]

def call(*args):
    try: return subprocess.check_output(args,text=True,stderr=subprocess.DEVNULL,timeout=2).strip()
    except (OSError,subprocess.SubprocessError): return None

def parse_sinks(raw):
    data=json.loads(raw)
    if not isinstance(data,list): raise ValueError('sink list expected')
    out=[]
    for s in data[:64]:
        if not isinstance(s,dict): continue
        name=s.get('name'); desc=s.get('description') or name
        if not isinstance(name,str) or not name or not isinstance(desc,str): continue
        vals=[]; volume=s.get('volume')
        if isinstance(volume,dict):
            for c in volume.values():
                try: vals.append(int(c['value_percent'].rstrip('%')))
                except (TypeError,ValueError,KeyError,AttributeError): pass
        out.append(Sink(name,desc,round(sum(vals)/len(vals)) if vals else None,s.get('mute') is True,name.startswith('bluez_output.')))
    return tuple(out)

def read_audio():
    try:
        default=call('pactl','get-default-sink'); raw=call('pactl','-f','json','list','sinks')
        if not default or raw is None: return (), '', False
        sinks=parse_sinks(raw)
        return sinks,default,any(s.name==default for s in sinks)
    except (ValueError,TypeError): return (), '', False

def audio_action(action,sink_name):
    # Re-check current default before a volume operation; never touch the microphone.
    sinks,default,ok=read_audio()
    if not ok: return False
    current=next((s for s in sinks if s.name==default),None)
    if action=='output':
        if sink_name not in {s.name for s in sinks} or sink_name==default: return False
        args=('set-default-sink',sink_name)
    else:
        if not current or current.name!=sink_name: return False
        if action=='mute': args=('set-sink-mute',sink_name,'toggle')
        elif action in ('volume_up','volume_down') and current.volume is not None:
            # Never amplify above 100%; if currently above 100%, decrease to 100 first.
            v=max(0,min(100,current.volume+(5 if action=='volume_up' else -5)))
            if action=='volume_up' and current.volume>=100: return False
            args=('set-sink-volume',sink_name,str(v)+'%')
        else: return False
    return call('pactl',*args) is not None

def key(track): return (track.get('title'),track.get('artist')) if track.get('title') else ()

def media_flags(track):
    service=media.match_player(track) if key(track) else None
    if not service or media.getprop(service,'CanControl') is not True: return None,None
    shuffle=media.getprop(service,'Shuffle'); repeat=media.getprop(service,'LoopStatus')
    return shuffle if isinstance(shuffle,bool) else None,repeat if repeat in ('None','Playlist','Track') else None

class SystemClient:
    def __init__(self):
        self.lock=threading.Lock(); self.stop=threading.Event(); self.wake=threading.Event()
        self.media_wake=threading.Event()
        self.audio_subscribed=threading.Event()
        self.state=SystemState(); self.track={}; self.commands=queue.Queue(maxsize=8)
        self.thread=threading.Thread(target=self.loop,daemon=True)
        self.media_thread=threading.Thread(target=self.media_loop,daemon=True)
    def start(self): self.thread.start(); self.media_thread.start()
    def close(self): self.stop.set(); self.wake.set(); self.media_wake.set()
    def read(self,track):
        with self.lock:
            if "shuffle" in track and "repeat" in track:
                # The Gio backend already follows the selected player.
                self.track = track
                values = key(track), track["shuffle"], track["repeat"]
                if values != (self.state.track_key, self.state.shuffle, self.state.repeat):
                    self.state = replace(self.state, track_key=values[0], shuffle=values[1], repeat=values[2])
            elif "shuffle" in self.track or key(track)!=key(self.track) or track.get("status")!=self.track.get("status"):
                self.track=dict(track); self.media_wake.set()
            return self.state
    def refresh_media(self):
        # Called by command worker after successful D-Bus write, never by rendering.
        self.media_wake.set()
    def send(self,action,sink):
        try: self.commands.put_nowait((action,sink)); self.wake.set()
        except queue.Full: pass
    def media_loop(self):
        # Keep media status independent of slow audio, power and calendar reads.
        # Read back the actual player state; do not assume a successful write changed it.
        while not self.stop.is_set():
            self.media_wake.clear()
            if self.stop.is_set(): return
            with self.lock: track=dict(self.track)
            if "shuffle" in track and "repeat" in track:
                self.media_wake.wait()
                continue
            tk=key(track)
            shuffle,repeat=media_flags(track) if tk else (None,None)
            with self.lock:
                if "shuffle" not in self.track and tk==key(self.track) and track.get('status')==self.track.get('status'):
                    before=(self.state.track_key,self.state.shuffle,self.state.repeat)
                    after=(tk,shuffle,repeat)
                    if before!=after:
                        self.state=replace(self.state,track_key=tk,shuffle=shuffle,repeat=repeat)
                        print('[BN-MEDIA] FLAGS','shuffle='+str(shuffle),'repeat='+str(repeat),flush=True)
            self.media_wake.wait(1.0 if tk else None)
    def loop(self):
        message=''; expires=0.
        last_audio=-15.
        next_system=0.
        sinks,default,ok=(),'',False
        while not self.stop.is_set():
            refresh=self.wake.is_set()
            if refresh:
                # Read the latest volume once per burst. Drain commands only
                # after clearing the event, so a concurrent send wakes us again.
                delay=last_audio+.07-time.monotonic()
                if delay>0 and self.stop.wait(delay): break
                self.wake.clear()
            if self.stop.is_set(): break
            while not self.stop.is_set():
                try: action,sink=self.commands.get_nowait()
                except queue.Empty: break
                refresh=True
                sent=audio_action(action,sink); message='Audio updated' if sent else 'Audio action unavailable'; expires=time.monotonic()+4
                print('[BN-SYSTEM]',action,'OK' if sent else 'NOT_SENT',flush=True)
            now=time.monotonic()
            # Trust the subscription only while healthy. A lost subscription
            # or a failed read falls back to the existing two-second poll.
            if refresh or not ok or not self.audio_subscribed.is_set() or now-last_audio>=15:
                last_audio=now
                sinks,default,ok=read_audio()
            if now>=next_system:
                battery=read_battery(); agenda=read_agenda()
                next_system=time.monotonic()+2
            with self.lock:
                self.state=replace(self.state,battery=battery,agenda=agenda,sinks=sinks,default=default,audio_ok=ok,message=message if time.monotonic()<expires else '')
            self.wake.wait(max(0.,next_system-time.monotonic()))
