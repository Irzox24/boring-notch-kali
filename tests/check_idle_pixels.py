"""Compare real Cairo layers across an entire icon cut with the clock held still."""
from unittest.mock import patch
from datetime import datetime
import ctypes as C
import notch as n
from settings import Settings
from idle_logo import LogoCycle

n.load(True)
assert n.gtk.gtk_init_check(None,None)
ca=n.ca
pixels=n.bind(ca,'cairo_image_surface_get_data',n.P,n.P)
flush=n.bind(ca,'cairo_surface_flush',None,n.P)
app=n.Notch.__new__(n.Notch)
app.layer_cache={}
app.track={}
app.online=False
app.settings=Settings(ephemeral=True)
app.logo=LogoCycle()
def render(scale,phase):
    app.logo.phase=phase
    surface=ca.cairo_image_surface_create(0,260*scale,30*scale)
    ca.cairo_surface_set_device_scale(surface,scale,scale)
    cr=ca.cairo_create(surface)
    try:
        app.paint_logo(cr,scale,1.)
        assert not ca.cairo_status(cr)
        flush(surface)
        rgba=C.string_at(pixels(surface),260*30*4*scale*scale)
        # Transparent space between the logo strokes must expose the notch.
        icon=[rgba[(y*260*scale+x)*4+3] for y in range(5*scale,25*scale)
              for x in range(22*scale,42*scale)]
        assert max(icon)>100 and icon.count(0)>len(icon)*.35, (scale,phase)
        return rgba
    finally:
        ca.cairo_destroy(cr)
        ca.cairo_surface_destroy(surface)

def different(first,second,s):
    return {(i//4//s%260,i//4//(260*s*s)) for i,(a,b) in enumerate(zip(first,second)) if a!=b}

with patch.object(n,'datetime') as clock:
    for s in (1,2):
        clock.now.return_value=datetime(2026,12,17,16,55)
        original=render(s,0)
        columns=[x for x in range(50*s,210*s)
                 if any(original[(y*260*s+x)*4+3]>80 for y in range(30*s))]
        middle=(min(columns)+max(columns)+1)/(2*s)
        assert abs(middle-130)<=1.5, (middle,s,n.clock_family)
        changed=set()
        for step in range(1,21):
            changed.update(different(original,render(s,step/20),s))
        assert changed and all(22<=x<42 and 5<=y<25 for x,y in changed)
        assert not app.settings['compact_clock']
        clock.now.return_value=datetime(2026,12,17,16,56)
        digits=different(original,render(s,0),s)
        assert digits and all(90<=x<170 for x,y in digits)
        print('PASS: only icon animated, clock centered at',middle,'scale',s,'font',n.clock_family)
app.release_cache()
