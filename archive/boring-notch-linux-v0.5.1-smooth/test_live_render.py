"""Real GTK/X11 drawing with simulated measured spectrum, not a KWin/audio test."""
import ctypes as C
import math
import time
from types import SimpleNamespace
import notch

class SimulatedClient:
    def __init__(self): self.start_time=time.monotonic()
    def start(self): pass
    def close(self): pass
    def read(self):
        phase=int((time.monotonic()-self.start_time)*23.4375)
        bands=[.5+.4*math.sin(phase*.47+i*.18) for i in range(16)]
        return ({'title':'Test signal','artist':'Fixture','status':'Playing','position':0,'length':100000000},bands,'live',True),('',b'')

notch.Client=SimulatedClient
notch.load(True)
assert notch.gtk.gtk_init_check(None,None)
class InstrumentedNotch(notch.Notch):
    def __init__(self,args):
        self.draws=0; self.static_renders=0; self.live_frames=0
        super().__init__(args)
    def render_static(self,*args):
        self.static_renders+=1
        return super().render_static(*args)
    def draw(self,*args):
        self.draws+=1
        if self.audio=='live': self.live_frames+=1
        return super().draw(*args)
app=InstrumentedNotch(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=2))
app.change(True)
notch.gtk.gtk_main()
print('draws',app.draws,'live_frames',app.live_frames,'static_renders',app.static_renders,'elapsed',round(time.monotonic()-app.start,2))
assert app.closed and not app.failed
assert app.live_frames>=45, 'Insufficient live renders in two seconds'
assert app.static_renders<=8, 'Static cache rebuilt too frequently'
print('PASS: live animated spectrum and reusable static cache')
