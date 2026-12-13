"""Exercise the new tab and click dispatch through real GTK/X11 with mocked system data."""
import ctypes as C, time
from datetime import date, datetime
from types import SimpleNamespace
import notch, dashboard as dash
from agenda import Agenda,Event
from system_state import SystemState,Sink

media_actions=[]; audio_actions=[]
track={'title':'Fixture','artist':'Artist','status':'Playing','position':0,'length':1000000}
class MediaFixture:
    def start(self): pass
    def close(self): pass
    def read(self): return (track,[.2]*16,'live',True),('',b'')
    def send(self,track,action): media_actions.append(action)
class SystemFixture:
    def start(self): pass
    def close(self): pass
    def read(self,track): return SystemState(dash.Battery(90,'Charging',True),Agenda('ready',(Event('Test event',datetime(2026,12,10,9),datetime(2026,12,10,10)),)),(Sink('bluez_output.test','Headphones',50,False,True),Sink('alsa_output.test','Speaker',60,False,False)),'bluez_output.test',True,('Fixture','Artist'),False,'None')
    def send(self,action,sink): audio_actions.append((action,sink))
notch.Client=MediaFixture; notch.SystemClient=SystemFixture
notch.load(True); assert notch.gtk.gtk_init_check(None,None)
app=notch.Notch(SimpleNamespace(windowed=True,edge=False,margin=0,no_hover=True,smoke=0,always_title=False))
app.pinned=True;app.change(True)
# Send actual synthesized GDK button events through the window signal.
gdk=notch.gdk; gtk=notch.gtk; P=notch.P; I=notch.I;D=notch.D
# GdkEventButton C ABI fields through button; remainder padded by GDK allocation.
class EventButton(C.Structure):
    _fields_=[('type',I),('window',P),('send_event',C.c_byte),('time',C.c_uint32),('x',D),('y',D),('axes',P),('state',C.c_uint),('button',C.c_uint),('device',P),('x_root',D),('y_root',D)]
new=notch.bind(gdk,'gdk_event_new',P,I);free=notch.bind(gdk,'gdk_event_free',None,P)
getwin=notch.bind(gtk,'gtk_widget_get_window',P,P)
emit=notch.go.g_signal_emit_by_name;emit.restype=None;emit.argtypes=[P,C.c_char_p]

def click(x,y):
    ptr=new(4); e=C.cast(ptr,C.POINTER(EventButton)).contents
    e.window=notch.go.g_object_ref(getwin(app.w));e.x=x;e.y=y;e.button=1;e.send_event=1
    ret=I();emit(app.w,b'button-press-event',ptr,C.byref(ret));free(ptr);assert ret.value

error=[]
def test(_):
    try:
        assert app.geometry[0]==1
        click(470,75);assert app.selected_day==dash.week(app.today)[1][1]
        click(83,18);assert app.tab=='audio'
        click(470,105);click(404,158);click(480,158);click(550,158)
        click(165,158);click(350,158)
        assert audio_actions==[('output','alsa_output.test'),('volume_down','bluez_output.test'),('mute','bluez_output.test'),('volume_up','bluez_output.test')],audio_actions
        assert media_actions==['ShuffleToggle','RepeatCycle'],media_actions
        click(206,18);assert app.tab=='settings'
        click(100,75);assert not app.settings['hover']
        click(100,107);assert app.settings['always_title']
        click(100,139);assert app.settings['reduced_motion'] and app.transition.reduced
        click(400,75);assert app.settings['sensitivity']=='High'
        click(400,107);assert app.settings['desktop_notifications'] and app.tasks.enabled
        click(400,139);assert not app.settings['autostart']
        click(530,166);assert app.settings['hover'] and not app.settings['reduced_motion'] and app.settings['sensitivity']=='Normal'
        assert app.settings.path is None
        print('PASS: actual GTK Settings clicks, immediate preferences and reset',flush=True)
        click(42,18);assert app.tab=='home'
        click(569,15);assert not app.expanded and app.selected_day is None
        print('PASS: GTK click dispatch for calendar, tabs, default output, volume, mute, shuffle and repeat',flush=True)
    except Exception as exc: error.append(exc)
    finally: gtk.gtk_widget_destroy(app.w)
    return 0
cb=C.CFUNCTYPE(I,P)(test);app.callbacks.append(cb);notch.gl.g_timeout_add(800,C.cast(cb,P),None)
gtk.gtk_main(); assert not error,error;assert app.closed and not app.failed
