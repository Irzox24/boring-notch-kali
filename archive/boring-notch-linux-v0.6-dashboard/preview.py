"""Render the real dashboard to PNG with explicitly synthetic demo data."""
import ctypes as C
from datetime import date
from types import SimpleNamespace
import sys
import notch
import dashboard as dash
class Fixture:
    def start(self): pass
    def close(self): pass
    def read(self): return ({},[0]*16,'offline',False),('',b'')
notch.Client=Fixture
notch.load(True)
assert notch.gtk.gtk_init_check(None,None)
app=notch.Notch(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=0,always_title=False))
app.track={'title':'Yalla Habibi','artist':'Whisnu Santika','status':'Playing','position':137000000,'length':148000000}
app.battery=dash.Battery(100,'Charging',True);app.today=date(2026,12,10);app.audio='live';app.online=True
app.motion.values=[.7,.55,.73,.65,.42,.51,.25,.36,.16,.26,.2,.14,.18,.08,.13,.05]
# Fixture artwork is a generated geometric test pattern, not actual album cover.
if len(sys.argv)>2:
    from pathlib import Path
    app.decode(('fixture','fixture'),Path(sys.argv[2]).read_bytes())
write=notch.bind(notch.ca,'cairo_surface_write_to_png',notch.I,notch.P,notch.S)
surface=notch.ca.cairo_image_surface_create(0,dash.WIDTH,dash.HEIGHT); cr=notch.ca.cairo_create(surface)
app.geometry=(1,0,dash.WIDTH,dash.HEIGHT)
# Allocations are settled by pumping the GTK event loop before drawing.
notch.bind(notch.gtk,'gtk_events_pending',notch.I);notch.bind(notch.gtk,'gtk_main_iteration_do',notch.I,notch.I)
# No timer should overwrite fixture while preparing; draw manually using a fixed width proxy.
get_width=notch.gtk.gtk_widget_get_allocated_width
notch.gtk.gtk_widget_get_allocated_width=lambda _:dash.WIDTH
assert app.draw(app.w,cr,None) and not app.failed
assert write(surface,sys.argv[1].encode())==0
notch.ca.cairo_destroy(cr);notch.ca.cairo_surface_destroy(surface)
notch.gtk.gtk_widget_get_allocated_width=get_width
app.client.close();app.release_cache()
if app.pix: notch.go.g_object_unref(app.pix);app.pix=None
print('PREVIEW_OK (synthetic media and power data)')
