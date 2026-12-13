"""Non-blocking local system integration. Only explicit clicks enqueue commands."""
from dataclasses import dataclass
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
        self.state=SystemState(); self.track={}; self.commands=queue.Queue(maxsize=8)
        self.thread=threading.Thread(target=self.loop,daemon=True)
    def start(self): self.thread.start()
    def close(self): self.stop.set(); self.wake.set()
    def read(self,track):
        with self.lock:
            if key(track)!=key(self.track) or track.get("status")!=self.track.get("status"):
                self.track=dict(track); self.wake.set()
            return self.state
    def send(self,action,sink):
        try: self.commands.put_nowait((action,sink)); self.wake.set()
        except queue.Full: pass
    def loop(self):
        flags_at=0; flags_key=(); shuffle=repeat=None; message=''; expires=0
        while not self.stop.is_set():
            self.wake.clear()
            while not self.stop.is_set():
                try: action,sink=self.commands.get_nowait()
                except queue.Empty: break
                ok=audio_action(action,sink); message='Audio updated' if ok else 'Audio action unavailable'; expires=time.monotonic()+4
                print('[BN-SYSTEM]',action,'OK' if ok else 'NOT_SENT',flush=True)
            with self.lock: track=dict(self.track)
            now=time.monotonic(); tk=key(track)
            if tk!=flags_key or now>=flags_at:
                shuffle,repeat=media_flags(track); flags_key=tk; flags_at=time.monotonic()+3
            sinks,default,ok=read_audio()
            state=SystemState(read_battery(),read_agenda(),sinks,default,ok,tk,shuffle,repeat,message if time.monotonic()<expires else '')
            with self.lock: self.state=state
            self.wake.wait(2)
