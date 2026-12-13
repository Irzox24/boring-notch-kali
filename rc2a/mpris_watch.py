"""Track session MPRIS players on the bridge thread. Never activate a player."""
import time
from gi.repository import Gio, GLib

PREFIX = "org.mpris.MediaPlayer2."
PLAYER = PREFIX + "Player"
PATH = "/org/mpris/MediaPlayer2"
BUS = "org.freedesktop.DBus"
BUS_PATH = "/org/freedesktop/DBus"


def track(name, props):
    meta = props.get("Metadata") or {}
    if not isinstance(meta, dict) or not isinstance(meta.get("xesam:title"), str) or not meta["xesam:title"]:
        return None
    artists = meta.get("xesam:artist") or []
    art = meta.get("mpris:artUrl") or ""
    if not isinstance(art, str) or not art.startswith(("https://", "http://", "file://")):
        art = ""
    def usec(value):
        return max(0, value) if type(value) is int else None
    control = props.get("CanControl") is True
    repeat = props.get("LoopStatus")
    shuffle = props.get("Shuffle")
    return dict(service=name, title=meta["xesam:title"], artist=", ".join(map(str, artists)) if isinstance(artists, list) else str(artists),
                art=art, length=usec(meta.get("mpris:length")), position=usec(props.get("Position")),
                status=props.get("PlaybackStatus", ""), rate=props.get("Rate", 1.0),
                shuffle=shuffle if control and isinstance(shuffle, bool) else None,
                repeat=repeat if control and repeat in ("None","Track","Playlist") else None,
                sampled=time.monotonic())


class Players:
    def __init__(self, publish):
        self.publish = publish
        self.players = {}
        self.tracks = {}
        self.pending = set()
        self.dirty = set()
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.sub = self.bus.signal_subscribe(BUS, BUS, "NameOwnerChanged", BUS_PATH, None,
                                             Gio.DBusSignalFlags.NONE, self.owner)

    def discover(self):
        names, = self.bus.call_sync(BUS, BUS_PATH, BUS, "ListNames", None, None,
                                    Gio.DBusCallFlags.NONE, 2000, None).unpack()
        for name in sorted(names):
            self.add(name)

    def owner(self, bus, sender, path, iface, signal, params):
        name, old, new = params.unpack()
        if not name.startswith(PREFIX):
            return
        self.remove(name)
        if new:
            self.add(name)

    def remove(self, name):
        entry = self.players.pop(name, None)
        if entry:
            proxy, handlers = entry
            for h in handlers:
                proxy.disconnect(h)
        if self.tracks.pop(name, None) is not None:
            self.publish(list(self.tracks.values()))

    def add(self, name):
        if not name.startswith(PREFIX) or name in self.players or len(self.players) >= 8:
            return
        token = object()
        self.players[name] = (token, [])
        def ready(source, result):
            if self.players.get(name, (None,))[0] is not token:
                return
            try:
                p = Gio.DBusProxy.new_finish(result)
            except GLib.Error:
                self.remove(name)
                return
            handlers = [
                p.connect("g-properties-changed", lambda *args: self.refresh(name)),
                p.connect("g-signal", lambda obj, sender, sig, args: self.refresh(name) if sig == "Seeked" else None),
            ]
            self.players[name] = (p, handlers)
            self.refresh(name)
        Gio.DBusProxy.new(self.bus, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None, name, PATH, PLAYER, None, ready)

    def refresh(self, name):
        p, handlers = self.players.get(name, (None, []))
        if not handlers:
            return
        if p in self.pending:
            self.dirty.add(p)
            return
        self.pending.add(p)
        def done(proxy, result):
            self.pending.discard(proxy)
            again = proxy in self.dirty
            self.dirty.discard(proxy)
            if self.players.get(name, (None,))[0] is not proxy:
                return
            try:
                props, = proxy.call_finish(result).unpack()
                value = track(name, props)
                if value:
                    self.tracks[name] = value
                else:
                    self.tracks.pop(name, None)
                self.publish(list(self.tracks.values()))
            except GLib.Error:
                # Avoid keeping a dead player's capture alive indefinitely.
                if time.monotonic() - self.tracks.get(name, {}).get("sampled", 0) > 10:
                    self.tracks.pop(name, None)
                    self.publish(list(self.tracks.values()))
            if again:
                self.refresh(name)
        p.call("org.freedesktop.DBus.Properties.GetAll", GLib.Variant("(s)", (PLAYER,)),
               Gio.DBusCallFlags.NO_AUTO_START, 1400, None, done)

    def close(self):
        self.bus.signal_unsubscribe(self.sub)
        for name in list(self.players):
            self.remove(name)


def watch(state, stop):
    context = GLib.MainContext.new()
    context.push_thread_default()
    players = None
    try:
        players = Players(state.publish)
        players.discover()
        print("MPRIS: Gio signals", flush=True)
        loop = GLib.MainLoop.new(context, False)
        next_sync = time.monotonic() + 5
        def heartbeat(*args):
            nonlocal next_sync
            if stop.is_set() or players.bus.is_closed():
                loop.quit()
                return False
            if state.requested() and (time.monotonic() >= next_sync or state.refresh.is_set()):
                state.refresh.clear()
                for name in list(players.players):
                    players.refresh(name)
                next_sync = time.monotonic() + 5
            return True
        timer = GLib.timeout_source_new(400)
        timer.set_callback(heartbeat)
        timer.attach(context)
        try:
            loop.run()
        finally:
            timer.destroy()
        if players.bus.is_closed() and not stop.is_set():
            raise RuntimeError("Session bus closed")
    finally:
        if players:
            players.close()
        context.pop_thread_default()
