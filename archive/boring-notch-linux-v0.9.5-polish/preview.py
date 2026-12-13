"""Real Cairo render with synthetic data, not a live screen capture."""
from datetime import date, datetime
from types import SimpleNamespace
from pathlib import Path
import sys
import notch
import dashboard as dash
from agenda import Agenda, Event
from system_state import SystemState, Sink

class Fixture:
    def start(self): pass
    def close(self): pass
    def read(self,*args): return ({},[0]*16,'offline',False),('',b'')
notch.Client=Fixture; notch.SystemClient=Fixture
notch.load(True)
assert notch.gtk.gtk_init_check(None,None)
app=notch.Notch(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=0,always_title=False))
app.track={'title':'Yalla Habibi','artist':'Whisnu Santika','status':'Playing','position':137000000,'length':148000000}
app.battery=dash.Battery(100,'Charging',True);app.today=date(2026,12,10);app.audio='live';app.online=True
app.system=SystemState(app.battery,Agenda('ready',(Event('Project review',datetime(2026,12,10,14),datetime(2026,12,10,15)),Event('Study session',datetime(2026,12,10,19),datetime(2026,12,10,20)))),(Sink('bluez_output.fixture','Bluetooth headphones',65,False,True),Sink('alsa_output.fixture','Laptop speakers',40,False,False)),'bluez_output.fixture',True,('Yalla Habibi','Whisnu Santika'),True,'Playlist')
app.motion.values=[.7,.55,.73,.65,.42,.51,.25,.36,.16,.26,.2,.14,.18,.08,.13,.05]
if len(sys.argv)>2: app.decode(('fixture','fixture'),Path(sys.argv[2]).read_bytes())
write=notch.bind(notch.ca,'cairo_surface_write_to_png',notch.I,notch.P,notch.S)
app.geometry=(1,0,dash.WIDTH,dash.HEIGHT)
get_width=notch.gtk.gtk_widget_get_allocated_width
notch.gtk.gtk_widget_get_allocated_width=lambda _:dash.WIDTH
app.shelf.items=('/home/demo/Documents/Proposal.pdf','/home/demo/Pictures/Wallpaper.png','/home/demo/Projects/Boring Notch')
app.history.add('Power connected','Battery 92%');app.history.add('Audio output changed','Bluetooth audio');app.history.add('Shelf updated','3 items added to Shelf')
for tab in ('home','audio','shelf','notices','settings'):
    app.tab=tab
    surface=notch.ca.cairo_image_surface_create(0,dash.WIDTH,dash.HEIGHT); cr=notch.ca.cairo_create(surface)
    assert app.draw(app.w,cr,None) and not app.failed
    assert write(surface,(sys.argv[1]+'-'+tab+'.png').encode())==0
    notch.ca.cairo_destroy(cr);notch.ca.cairo_surface_destroy(surface)
app.tab='home';app.geometry=(0,0,260,30)
for name,geometry,notice in [('compact',(0,0,260,30),None),('charging',(0,1,352,30),app.history.add('Power connected','Battery 87%'))]:
    app.geometry=geometry;app.notice=notice
    # Use the exact surface width in draw so the reference is cropped to the notch.
    w=int(geometry[2]);notch.gtk.gtk_widget_get_allocated_width=lambda _:w
    surface=notch.ca.cairo_image_surface_create(0,w,30);cr=notch.ca.cairo_create(surface)
    assert app.draw(app.w,cr,None) and not app.failed
    assert write(surface,(sys.argv[1]+'-'+name+'.png').encode())==0
    notch.ca.cairo_destroy(cr);notch.ca.cairo_surface_destroy(surface)
notch.gtk.gtk_widget_get_allocated_width=get_width
app.client.close();app.release_cache()
if app.pix: notch.go.g_object_unref(app.pix);app.pix=None
print('PREVIEW_OK (synthetic media, calendar, audio and battery data)')
