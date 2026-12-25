"""Read levels only. No recording, changes to devices, or radio controls."""
from collections import deque
from pathlib import Path
import os, re, subprocess, time
from settings import config_dir

def microphone():
    def read(*args):
        return subprocess.check_output(['pactl',*args],text=True,timeout=.8,
             stderr=subprocess.DEVNULL,env={**os.environ,'LC_ALL':'C'}).strip()
    try:
        source=read('get-default-source')
        if not source or source.endswith('.monitor'):return None
        mute=read('get-source-mute',source)
        levels=[int(x) for x in re.findall(r'(\d+)%',read('get-source-volume',source))]
        if levels and mute in ('Mute: yes','Mute: no'):
            return source,round(sum(levels)/len(levels)),mute=='Mute: yes'
    except (OSError,subprocess.SubprocessError):pass

def led(path):
    if not path:return None
    try:
        maximum=int((path/'max_brightness').read_text())
        value=int((path/'brightness').read_text())
        if maximum>0:return min(100,max(0,round(value*100/maximum)))
    except (OSError,ValueError):pass

def airplane(path):
    try:
        section=''
        for line in path.read_text().splitlines():
            if line.startswith('['):section=line.strip()
            if section=='[General]' and line.startswith('AirplaneModeEnabled='):
                return line.split('=',1)[1].strip().lower() in ('true','yes','1','on')
    except (OSError,UnicodeError):pass
    return False

def plasma_event(icon,value=None):
    if icon.startswith('microphone-sensitivity-'):
        if icon=='microphone-sensitivity-muted':return ('Mic muted',0)
        if value is not None:return ('Microphone',value)
    if icon=='input-keyboard-brightness' and value is not None:return ('Keyboard',value)
    if icon in ('network-flightmode-on','network-flightmode-off','airplane-mode-on','airplane-mode-off'):
        return ('Airplane',icon.endswith('-on'))
    if icon=='audio-volume-muted':return ('Muted',0)
    if icon.startswith('audio-volume-') and value is not None:return ('Volume',value)
    if icon=='video-display-brightness' and value is not None:return ('Brightness',value)

KEYS={'Mic muted':'mic_hud','Microphone':'mic_hud','Keyboard':'keyboard_hud',
      'Airplane':'airplane_hud','Muted':'volume_hud','Volume':'volume_hud','Brightness':'brightness_hud'}

class Hardware:
    def __init__(self):
        self.events=deque(maxlen=16)
        self.token=None
        self.last={}
        self.keyboard=next(Path('/sys/class/leds').glob('*::kbd_backlight'),None)
        self.radio=next(Path('/sys/class/leds').glob('*::airplane'),None)
        self.network=config_dir().parent/'plasma-nm'
        self.stamp=None
        self.flight=False
        self.next_check=0.
        self.last_mic=None

    def start(self):
        try:
            from gi.repository import Gio
            self.bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            def receive(bus,sender,path,interface,signal,params):
                args=params.unpack()
                if signal=='osdProgress':event=plasma_event(args[0],args[1])
                elif signal=='osdText':event=plasma_event(args[0])
                else:return
                if event:self.events.append(event)
            self.token=self.bus.signal_subscribe('org.kde.plasmashell','org.kde.osdService',None,
                                 '/org/kde/osdService',None,0,receive)
        except Exception:self.token=None

    def close(self):
        if self.token:self.bus.signal_unsubscribe(self.token)
        self.token=None

    def mic_changed(self,current):
        previous=self.last_mic
        self.last_mic=current
        if current and previous and current[0]==previous[0] and current!=previous:
            self.events.append(('Mic muted',0) if current[2] else ('Microphone',current[1]))

    def sample(self):
        level=led(self.keyboard)
        if level is not None:
            if self.last.get('keyboard',level)!=level:self.events.append(('Keyboard',level))
            self.last['keyboard']=level
        now=time.monotonic()
        if now<self.next_check:return
        self.next_check=now+.25
        try:stamp=self.network.stat().st_mtime_ns
        except OSError:stamp=0
        if stamp!=self.stamp:
            self.flight=airplane(self.network)
            self.stamp=stamp
        # A physical airplane key can also block all radios without Plasma.
        state=self.flight or bool(led(self.radio))
        if self.last.get('flight',state)!=state:self.events.append(('Airplane',state))
        self.last['flight']=state

    def next_event(self,prefs):
        event=None
        while self.events:
            candidate=self.events.popleft()
            if prefs[KEYS[candidate[0]]]:event=candidate
        return event

def caption(label,value,indo):
    if label=='Airplane':
        return ('Mode pesawat' if indo else 'Airplane mode',('Aktif' if value else 'Nonaktif') if indo else ('On' if value else 'Off'))
    if label in ('Muted','Mic muted'):
        return ('Mikrofon' if indo else 'Microphone','Senyap' if indo else 'Muted') if label=='Mic muted' else ('Volume','Senyap' if indo else 'Muted')
    if indo:label={'Keyboard':'Lampu keyboard','Microphone':'Mikrofon','Brightness':'Kecerahan'}.get(label,label)
    return label,None
