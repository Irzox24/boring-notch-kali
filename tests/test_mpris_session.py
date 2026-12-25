"""Only run under a fresh private session bus, without desktop players."""
import os, threading, time
from gi.repository import Gio, GLib
from audio_bridge import State
from mpris_watch import watch, PATH, PLAYER, BUS, BUS_PATH

if os.environ.get('BN_PRIVATE_BUS') != 'yes':
    raise RuntimeError('Use dbus-run-session with BN_PRIVATE_BUS=yes')
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
def call(method, args=None):
    return bus.call_sync(BUS,BUS_PATH,BUS,method,args,None,Gio.DBusCallFlags.NONE,2000,None).unpack()
assert not any(name.startswith('org.mpris.MediaPlayer2.') for name in call('ListNames')[0])
name='org.mpris.MediaPlayer2.BoringNotchFixture'
props={
    'Metadata':GLib.Variant('a{sv}',{'xesam:title':GLib.Variant('s','Fixture'),'xesam:artist':GLib.Variant('as',['Test'])}),
    'PlaybackStatus': GLib.Variant('s','Playing'), 'Position': GLib.Variant('x',500000),
    'Shuffle':GLib.Variant('b',False),'LoopStatus':GLib.Variant('s','None'),'CanControl': GLib.Variant('b',True)}
xml='<node><interface name="'+PLAYER+'">' + ''.join(f'<property type="{v.get_type_string()}" name="{k}" access="read"/>' for k,v in props.items()) + '<signal name="Seeked"><arg type="x"/></signal></interface></node>'
info=Gio.DBusNodeInfo.new_for_xml(xml)
object_id=bus.register_object(PATH,info.interfaces[0],None,lambda *args:props[args[-1]],None)
state=State()
stop=threading.Event()
thread=threading.Thread(target=watch,args=(state,stop))
thread.start()
def wait_for(check):
    end=time.monotonic()+2
    while time.monotonic()<end:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        tracks=state.get(False)['media']
        if check(tracks):return
        time.sleep(.005)
    raise AssertionError('D-Bus event timeout')
try:
    time.sleep(.15)
    assert call('RequestName',GLib.Variant('(su)',(name,0)))[0]==1
    wait_for(lambda a:a and a[0]['status']=='Playing' and a[0]['shuffle'] is False)
    print('PASS: private player discovered')
    changes={'Shuffle':GLib.Variant('b',True),'PlaybackStatus':GLib.Variant('s','Paused'),'LoopStatus':GLib.Variant('s','Track')}
    props.update(changes)
    bus.emit_signal(None,PATH,'org.freedesktop.DBus.Properties','PropertiesChanged',GLib.Variant('(sa{sv}as)',(PLAYER,changes,[])))
    wait_for(lambda a:a and a[0]['shuffle'] and a[0]['repeat']=='Track' and a[0]['status']=='Paused')
    print('PASS: pause, shuffle and repeat via PropertiesChanged')
    props['Position']=GLib.Variant('x',12345000)
    bus.emit_signal(None,PATH,PLAYER,'Seeked',GLib.Variant('(x)',(12345000,)))
    wait_for(lambda a:a and a[0]['position']==12345000)
    print('PASS: Seeked position readback')
    call('ReleaseName',GLib.Variant('(s)',(name,)))
    wait_for(lambda a:not a)
    print('PASS: departed player removed')
finally:
    stop.set()
    thread.join(2)
    bus.unregister_object(object_id)
    assert not thread.is_alive()
