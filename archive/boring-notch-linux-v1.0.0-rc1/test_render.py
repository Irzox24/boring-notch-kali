"""Real GTK render loop with synthetic test input, not a Wayland/audio benchmark."""
import math,time
from types import SimpleNamespace
import notch
class Client:
    def __init__(self): self.t=time.monotonic()
    def start(self): pass
    def close(self): pass
    def read(self):
        elapsed=time.monotonic()-self.t
        phase=int(elapsed*23.4375)
        bands=[.5+.4*math.sin(phase*.47+i*.18) for i in range(16)]
        return ({'title':'Track A' if elapsed<1.3 else 'Track B','artist':'Fixture','status':'Playing','position':0,'length':100000000},bands,'live',True),('',b'')
notch.Client=Client; notch.load(True); assert notch.gtk.gtk_init_check(None,None)
class App(notch.Notch):
    def __init__(self,args):
        self.frames=0; self.morphs=0; self.banner_frames=0; self.renders=0; self.collapse_sent=False
        super().__init__(args)
    def render_static(self,*args):
        self.renders+=1; return super().render_static(*args)
    def draw(self,*args):
        self.frames+=1; p,b,*_=self.geometry
        if 0<p<1: self.morphs+=1
        if b>.99 and p<.01: self.banner_frames+=1
        return super().draw(*args)
    def tick(self,*args):
        if time.monotonic()-self.start>.65 and not self.collapse_sent:
            self.collapse_sent=True; self.change(False)
        return super().tick(*args)
app=App(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=2.7,always_title=False)); app.change(True)
notch.gtk.gtk_main(); elapsed=time.monotonic()-app.start
print(f'frames={app.frames} elapsed={elapsed:.3f}s FPS={app.frames/elapsed:.1f} morph_frames={app.morphs} banner_frames={app.banner_frames} static_renders={app.renders}')
assert app.closed and not app.failed and app.morphs>=12 and app.banner_frames>=10 and app.renders<=12
print('PASS: render loop, continuous transitions, track announcement, cache reuse')
