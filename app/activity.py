"""Read-only system indicators. All I/O runs outside GTK."""
import threading, time, subprocess, os
from pathlib import Path
from hardware import Hardware, microphone

def brightness(root=Path('/sys/class/backlight')):
    for device in sorted(root.glob('*')):
        try:
            level=int((device/'brightness').read_text())
            maximum=int((device/'max_brightness').read_text())
            if maximum>0:return min(100,max(0,round(100*level/maximum)))
        except (OSError,ValueError):continue

def sample(root=Path('/proc')):
    cpu=list(map(int,(root/'stat').read_text().splitlines()[0].split()[1:9]))
    mem={s.split(':')[0]:int(s.split()[1]) for s in (root/'meminfo').read_text().splitlines() if s.startswith(('MemTotal:', 'MemAvailable:'))}
    rx=tx=0
    for line in (root/'net/dev').read_text().splitlines()[2:]:
        name,data=line.split(':',1)
        if name.strip()=='lo':continue
        values=data.split()
        rx+=int(values[0]);tx+=int(values[8])
    return time.monotonic(),sum(cpu),sum(cpu[3:5]),mem['MemTotal'],mem['MemAvailable'],rx,tx

def metrics(old,new):
    t,total,idle,ram,free,rx,tx=new
    delta=max(1,total-old[1])
    seconds=max(.01,t-old[0])
    return (max(0,min(100,round(100*(1-(idle-old[2])/delta)))),round(100*(ram-free)/max(1,ram)),
            max(0,round((rx-old[5])/seconds/1024)),max(0,round((tx-old[6])/seconds/1024)))

class Activity:
    def __init__(self,client):
        self.client=client
        self.stop=threading.Event()
        self.monitor=False
        self.light=None
        self.read_light=True
        self.stats=None
        self.proc=None
        self.hardware=Hardware()
        self.mic_dirty=threading.Event()
        self.mic_dirty.set()

    def start(self):
        self.hardware.start()
        for work in (self.loop,self.audio):
            threading.Thread(target=work,daemon=True).start()

    def close(self):
        self.hardware.close()
        self.stop.set()
        proc=self.proc
        if proc and proc.poll() is None:proc.terminate()

    def audio(self):
        # Drain PulseAudio events immediately. SystemClient coalesces bursts
        # without delaying microphone events behind volume key repeats.
        while not self.stop.is_set():
            try:
                with subprocess.Popen(['pactl','subscribe'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                      env={**os.environ,'LC_ALL':'C'}) as proc:
                    self.proc=proc
                    if self.stop.is_set():proc.terminate()
                    for line in proc.stdout:
                        if self.stop.is_set():break
                        if not self.client.audio_subscribed.is_set():
                            # A successful spawn alone does not prove that
                            # pactl could connect to the audio server.
                            self.client.audio_subscribed.set()
                        if b' on source ' in line or b' on server ' in line:
                            self.mic_dirty.set()
                        if b' on sink ' in line or b' on server ' in line:
                            self.client.wake.set()
            except OSError:pass
            finally:
                self.proc=None
                self.client.audio_subscribed.clear()
            # Recover after the audio server restarts.
            if self.stop.wait(5):return

    def loop(self):
        old=None
        due=0
        while not self.stop.is_set():
            self.hardware.sample()
            if self.mic_dirty.is_set():
                self.mic_dirty.clear()
                self.hardware.mic_changed(microphone())
            if self.read_light:self.light=brightness()
            else:self.light=None
            if not self.monitor:
                old=self.stats=None
            elif time.monotonic()>=due:
                due=time.monotonic()+1
                try:
                    new=sample()
                    if old:self.stats=metrics(old,new)
                    old=new
                except (OSError,KeyError,IndexError,ValueError):old=self.stats=None
            self.stop.wait(.16 if self.read_light else .5)

class Changes:
    def __init__(self):
        self.level=self.audio=self.devices=None

    def observe(self,state,light,prefs,fallback=True):
        if light is not None and self.level not in (None,light) and prefs['brightness_hud']:
            yield ('Brightness',light)
        self.level=light
        if not state.audio_ok:return
        devices={s.name:s.description for s in state.sinks if s.bluetooth}
        if fallback and self.devices is not None and prefs['bluetooth']:
            for name in devices.keys()-self.devices.keys():yield ('Bluetooth connected',devices[name])
            for name in self.devices.keys()-devices.keys():yield ('Bluetooth disconnected',self.devices[name])
        self.devices=devices
        sink=state.current()
        if not sink or sink.volume is None:return
        audio=(sink.name,sink.volume,sink.muted)
        if self.audio and self.audio[0]==audio[0] and audio!=self.audio and prefs['volume_hud']:
            yield ('Muted' if sink.muted else 'Volume',0 if sink.muted else sink.volume)
        self.audio=audio

class Bluetooth:
    """React to BlueZ connection events only. No discovery or pairing."""
    def __init__(self):
        from collections import deque
        self.events=deque(maxlen=12)
        self.token=None
        self.enabled=True

    def start(self):
        try:
            from gi.repository import Gio,GLib
            self.bus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
            def changed(bus,sender,path,interface,signal,params):
                _,properties,_=params.unpack()
                if not self.enabled or 'Connected' not in properties:return
                connected=properties['Connected']
                def complete(conn,result):
                    try:
                        props=conn.call_finish(result).unpack()[0]
                        name=props.get('Name') or props.get('Alias') or 'Bluetooth device'
                    except Exception:name='Bluetooth device'
                    if self.enabled:self.events.append(('Bluetooth connected' if connected else 'Bluetooth disconnected',name))
                bus.call('org.bluez',path,'org.freedesktop.DBus.Properties','GetAll',
                         GLib.Variant('(s)',('org.bluez.Device1',)),None,0,1200,None,complete)
            self.token=self.bus.signal_subscribe('org.bluez','org.freedesktop.DBus.Properties',
                'PropertiesChanged',None,'org.bluez.Device1',0,changed)
        except Exception:self.token=None

    def close(self):
        if self.token:self.bus.signal_unsubscribe(self.token)
        self.token=None
