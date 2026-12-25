"""Plasma notification watcher. KDE owns the notification service and actions."""
from collections import deque
from datetime import datetime
from html import unescape
import re,time
from song_alerts import SongAlerts
from notices import Notice

SERVICE='org.freedesktop.Notifications'
PATH='/org/freedesktop/Notifications'
MANAGER='org.kde.NotificationManager'
WATCHER='org.kde.NotificationWatcher'
XML='<node><interface name="'+WATCHER+'"><method name="Notify">'+''.join(
    '<arg type="'+t+'" direction="in"/>' for t in ('u','s','u','s','s','s','as','a{sv}','i')
    )+'</method><method name="CloseNotification"><arg type="u" direction="in"/></method></interface></node>'

def plain(value):
    text=re.sub(r'<(?:/?(?:b|i|u|a|img|br|p|span)\b)[^>]*>',' ',value[:2048],flags=re.I)
    return ' '.join(unescape(text).split()).replace('\x00','')

def parse(params,private=False):
    # Read only strings and actions. Never unpack embedded image byte arrays.
    def get(i):return params.get_child_value(i).unpack()
    app=plain(get(1))[:70] or 'Application'
    if app.casefold() in ('boring notch','boring notch linux'):return
    name=get(3)
    if not re.fullmatch(r'[\w.-]{1,96}',name):
        field=params.get_child_value(7).lookup_value('desktop-entry',None)
        name=field.get_string() if field and field.get_type_string()=='s' else ''
    icon=name if re.fullmatch(r'[\w-][\w.-]{0,95}',name) else ''
    if not icon and re.fullmatch(r'[a-zA-Z0-9_.-]+',app):icon=app.lower()
    summary,body=('','') if private else (plain(get(4)),plain(get(5)))
    title=app if not summary or summary.casefold()==app.casefold() or not body else app+' • '+summary
    detail='••••••' if private else body or summary
    return Notice(title[:100],detail[:350],datetime.now().strftime('%H:%M'),app,get(0),icon,'default' in get(6)[::2])

class Inbox:
    def __init__(self,prefs,history):
        self.prefs=prefs
        self.history=history
        self.pending=deque(maxlen=30)
        self.songs=SongAlerts()
        self.proxy=None
        self.owner=None
        self.status='Off'
        self.active=set()
        self.inhibited=False

    def start(self):
        if self.proxy or not self.prefs['app_notifications']:return
        try:
            from gi.repository import Gio,GLib
            self.GLib=GLib
            self.proxy=Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION,Gio.DBusProxyFlags.DO_NOT_AUTO_START,
                None,SERVICE,PATH,SERVICE,None)
            self.bus=self.proxy.get_connection()
            self.info=Gio.DBusNodeInfo.new_for_xml(XML)
            self.token=self.bus.register_object('/NotificationWatcher',self.info.interfaces[0],self.receive,None,None)
            self.proxy.connect('notify::g-name-owner',self.register)
            self.proxy.connect('g-properties-changed',self.properties)
            self.register(self.proxy)
        except Exception as exc:
            self.status='Unavailable'
            print('[BN] KDE watcher unavailable',type(exc).__name__,flush=True)

    def properties(self,proxy,*_):
        prop=proxy.get_cached_property('Inhibited')
        self.inhibited=bool(prop and prop.unpack())
        if self.inhibited and self.prefs['respect_dnd']:
            self.pending.clear()
            self.songs.waiting.clear()

    def register(self,proxy,*_):
        if proxy is not self.proxy:return
        self.active.clear()
        self.pending.clear()
        self.songs.waiting.clear()
        self.owner=proxy.get_name_owner()
        self.status='Waiting'
        self.properties(proxy)
        if not self.owner:return
        owner=self.owner
        def ready(bus,result):
            if self.owner!=owner:return
            try:
                bus.call_finish(result)
                self.status='Connected'
            except Exception:self.status='Unavailable'
            print('[BN] KDE watcher',self.status,flush=True)
        self.bus.call(owner,PATH,MANAGER,'RegisterWatcher',None,None,0,2500,None,ready)

    def receive(self,bus,sender,path,interface,method,params,invocation):
        invocation.return_value(None)
        if sender!=self.owner or not self.prefs['app_notifications']:return
        if method=='CloseNotification':
            self.active.discard(params.get_child_value(0).unpack())
            return
        if self.inhibited and self.prefs['respect_dnd']:return
        event=parse(params,self.prefs['private_notices'])
        if not event:return
        self.songs.forget(event.ident)
        if event.app in self.prefs['muted_apps']:return
        if not self.songs.route(params,event,plain,time.monotonic()):self.accept(event)

    def accept(self,event):
        if event.app in self.prefs['muted_apps']:return
        # A progress notification can replace an earlier item in the same slot.
        for items in (self.history.entries,self.pending):
            for old in tuple(items):
                if old.app and old.ident==event.ident:items.remove(old)
        self.history.entries.appendleft(event)
        self.active.intersection_update(e.ident for e in self.history.entries if e.app)
        if event.action:self.active.add(event.ident)
        else:self.active.discard(event.ident)
        if self.prefs['app_banners']:self.pending.append(event)

    def invoke(self,event):
        if not self.owner or not event.action or event.ident not in self.active:return False
        args=self.GLib.Variant('(us)',(event.ident,'default'))
        self.bus.call(self.owner,PATH,MANAGER,'InvokeAction',args,None,0,2000,None,None)
        self.active.discard(event.ident)
        return True

    def close(self):
        if self.owner:
            self.bus.call(self.owner,PATH,MANAGER,'UnRegisterWatcher',None,None,0,1500,None,None)
        if getattr(self,'token',None):self.bus.unregister_object(self.token)
        self.token=None
        self.proxy=self.owner=None
        self.status='Off'
        self.active.clear()
        self.pending.clear()
        self.songs.waiting.clear()
