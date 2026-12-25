"""Optional transient KWin observer. Only the fullscreen boolean leaves KWin."""
import threading, tempfile
from pathlib import Path

SCRIPT="""
let observed = null;
function report() {
    const active = workspace.activeWindow;
    callDBus('DESTINATION','/Notch','org.boringnotch.Observer','Changed',Boolean(active && active.fullScreen));
}
function watch() {
    if (observed) {
        try { observed.fullScreenChanged.disconnect(report); } catch(e) {}
    }
    observed = workspace.activeWindow;
    if (observed) observed.fullScreenChanged.connect(report);
    report();
}
workspace.windowActivated.connect(watch);
watch();
"""
NAME='boring-notch-rc5-fullscreen'
class Observer:
    def __init__(self):
        self.hidden=False
        self.status=''
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True)

    def close(self):
        self.stop.set()
        if self.thread.is_alive():self.thread.join(1.5)
        self.hidden=False

    def run(self):
        loaded=False
        token=None
        try:
            from gi.repository import Gio,GLib
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            def call(method,signature,args,path='/Scripting',iface='org.kde.kwin.Scripting'):
                return bus.call_sync('org.kde.KWin',path,iface,method,GLib.Variant(signature,args),None,0,1000,None).unpack()
            owner=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','GetNameOwner',
                         GLib.Variant('(s)',('org.kde.KWin',)),None,0,1000,None).unpack()[0]
            def changed(conn,sender,path,iface,method,params,invocation):
                if sender==owner and not self.stop.is_set():
                    self.hidden=params.unpack()[0]
                    self.status='Ready'
                invocation.return_value(None)
            xml='<node><interface name="org.boringnotch.Observer"><method name="Changed"><arg type="b" direction="in"/></method></interface></node>'
            info=Gio.DBusNodeInfo.new_for_xml(xml)
            token=bus.register_object('/Notch',info.interfaces[0],changed,None,None)
            if call('isScriptLoaded','(s)',(NAME,))[0]:call('unloadScript','(s)',(NAME,))
            with tempfile.TemporaryDirectory() as folder:
                file=Path(folder)/'observer.js'
                file.write_text(SCRIPT.replace('DESTINATION',bus.get_unique_name()))
                n=call('loadScript','(ss)',(str(file),NAME))[0]
                if n<0:raise RuntimeError('Script unavailable')
                loaded=True
                call('run','()',(),f'/Scripting/Script{n}','org.kde.kwin.Script')
                if not self.stop.wait(2) and not self.status:self.status='Unavailable'
                while not self.stop.wait(3):
                    if not call('isScriptLoaded','(s)',(NAME,))[0]:raise RuntimeError('KWin restarted')
        except Exception as exc:
            self.status='Unavailable'
            print('[BN] Fullscreen unavailable',type(exc).__name__,flush=True)
        finally:
            self.hidden=False
            if loaded:
                try:call('unloadScript','(s)',(NAME,))
                except Exception:pass
            if token:bus.unregister_object(token)
