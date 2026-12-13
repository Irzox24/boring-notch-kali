"""Real GTK/X11 scheduling with synthetic quiet and live input; no hardware access."""
import time, math, ctypes as C
from types import SimpleNamespace
import notch
from system_state import SystemState

class Client:
    def __init__(self): self.live=False; self.pos=0
    def start(self):pass
    def close(self):pass
    def read(self):
        self.pos+=100000
        return ({'title':'Fixture','artist':'Artist','status':'Playing' if self.live else 'Paused','position':self.pos,'length':100000000},[.55+.20*math.sin(self.pos/200000+i/4) for i in range(16)] if self.live else [0]*16,'live' if self.live else 'idle',True),('',b'')
class System:
    def start(self):pass
    def close(self):pass
    def read(self,*_):return SystemState()
notch.Client=Client; notch.SystemClient=System
notch.load(True);assert notch.gtk.gtk_init_check(None,None)
class App(notch.Notch):
    def __init__(self,args):self.ticks=0;self.frames=0;super().__init__(args)
    def tick(self,*a):self.ticks+=1;return super().tick(*a)
    def draw(self,*a):self.frames+=1;return super().draw(*a)
app=App(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=0,always_title=False)); error=[]; checks={}
def at(ms,fn):
    def wrapper(_):
        try:fn()
        except Exception as e:
            error.append(e);notch.gtk.gtk_widget_destroy(app.w)
        return 0
    cb=C.CFUNCTYPE(notch.I,notch.P)(wrapper);app.callbacks.append(cb);notch.gl.g_timeout_add(ms,C.cast(cb,notch.P),None)
def quiet():
    checks['ticks']=app.ticks;checks['frames']=app.frames
    assert not app.tick_id,app.tick_id
    assert app.frames<=4,app.frames
    assert 2<=app.ticks<=15,app.ticks
    app.client.live=True
    print('PASS: idle frame clock detached; ticks=',app.ticks,'draws=',app.frames,flush=True)
def live():
    assert app.tick_id and app.frames>checks['frames']+5,(app.tick_id,app.frames)
    assert max(app.motion.values)>.5
    print('PASS: real GTK frame clock resumes on live spectrum',flush=True)
    app.client.live=False
    app.add_notice('Power connected','Battery 87%')
def banner():
    assert app.notice and app.transition.banner.value>.9
    assert app.geometry[2]>app.transition.COMPACT_W
    print('PASS: charging banner animates on actual GTK event loop',flush=True)
def done():
    assert app.transition.banner.value==0 and app.notice is None
    assert not app.tick_id
    print('PASS: banner expires, frame clock returns to idle',flush=True)
    notch.gtk.gtk_widget_destroy(app.w)
at(850,quiet);at(1400,live);at(1950,banner);at(4750,done)
notch.gtk.gtk_main();assert not error,error;assert app.closed and not app.failed
