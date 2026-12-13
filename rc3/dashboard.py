"""Dashboard layout and read-only local system state; standard library only."""
from datetime import date, timedelta
from pathlib import Path
from dataclasses import dataclass

WIDTH, HEIGHT = 600, 190
ART = (26, 56, 102)
MEDIA_X, MEDIA_W = 150, 212
PROGRESS = (MEDIA_X, 117, MEDIA_W, 4)
CONTROLS = (202, 256, 310)
CAL_X = 382
DAYS = ('Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab', 'Min')
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des')

@dataclass(frozen=True)
class Battery:
    percent: int | None = None
    status: str = 'Unknown'
    plugged: bool = False


def read_value(path):
    try: return path.read_text().strip()
    except (OSError, UnicodeError): return ''


def read_battery(root='/sys/class/power_supply'):
    try: entries = sorted(Path(root).iterdir())
    except OSError: return Battery()
    # Prefer a system battery, exclude Bluetooth/peripheral power supplies.
    batteries = [p for p in entries if read_value(p/'type') == 'Battery'
                 and read_value(p/'scope') != 'Device' and read_value(p/'present') != '0']
    batteries.sort(key=lambda p: (not p.name.startswith('BAT'), p.name))
    plugged = any(read_value(p/'type') in ('Mains','USB','USB_C','USB_PD','Wireless')
                  and read_value(p/'online') == '1' for p in entries)
    for p in batteries:
        try: capacity = int(read_value(p/'capacity'))
        except ValueError: continue
        if not 0 <= capacity <= 100: continue
        status = read_value(p/'status') or 'Unknown'
        return Battery(capacity, status, plugged or status == 'Charging')
    return Battery(None, 'Unknown', plugged)


def week(today):
    monday = today - timedelta(days=today.weekday())
    return tuple((DAYS[i], monday+timedelta(days=i), monday+timedelta(days=i)==today) for i in range(7))


PAGES={
    "General":(("hover","Hover to expand"),("always_title","Show compact title"),("reduced_motion","Reduce motion"),("sensitivity","Spectrum sensitivity"),("desktop_notifications","Desktop alerts"),("autostart","Start at login")),
    "Motion":(("speed","Animation speed"),("hover_delay","Hover delay"),("close_delay","Collapse delay"),("banner_time","Banner duration"),("tab_motion","Tab transitions"),("switch_motion","Animate switches")),
    "Style":(("accent","Accent color"),("bars","Spectrum bars"),("visualizer","Music visualizer"),("compact_clock","Compact clock"),("track_banner","Track banners"),("compact_timer","Compact timer")),
}

def hit(x,y,tab="home",page="General"):
    """Use the same design coordinates for drawing and hit testing."""
    if 552 <= x <= 586 and 0 <= y <= 32: return ('close',None)
    if 24 <= x <= 60 and 4 <= y <= 33: return ('tab','home')
    if 64 <= x <= 105 and 4 <= y <= 33: return ('tab','audio')
    if 106 <= x <= 143 and 4 <= y <= 33: return ('tab','shelf')
    if 147 <= x <= 184 and 4 <= y <= 33: return ('tab','notices')
    if 188 <= x <= 225 and 4 <= y <= 33: return ('tab','settings')
    if 229<=x<=265 and 4<=y<=33:return ('tab','focus')
    if tab=='focus':
        if 273<=x<573 and 72<=y<=104:
            from focus import PRESETS
            return ('preset',PRESETS[int((x-273)//60)])
        if 119<=y<=156 and 273<=x<=573:return ('timer','toggle' if x<465 else 'reset')
        return ('noop',None)
    if tab=='settings':
        if 346<=x<574 and 34<=y<59:return ('page',tuple(PAGES)[int((x-346)//76)])
        if 477<=x<=574 and 155<=y<=180:return ('setting','reset')
        keys=[item[0] for item in PAGES[page]]
        for i,key in enumerate(keys):
            xx=26+(i//3)*278;yy=61+(i%3)*32
            if xx<=x<=xx+272 and yy<=y<=yy+28:return ('setting',key)
        return ('noop',None)
    if tab=='shelf':
        if 485<=x<=520 and 153<=y<=181: return ('shelf_page',-1)
        if 526<=x<=576 and 153<=y<=181: return ('shelf_page',1)
        if 25<=x<=575 and 65<=y<149:
            row=int((y-65)//28)
            if x>=541: return ('shelf_remove',row)
            if x>=463: return ('shelf_folder',row)
            return ('shelf_item',row)
        return ('noop',None)
    if tab=='notices':
        if 482<=x<=575 and 153<=y<=181: return ('notice_clear',None)
        if 25<=x<=70 and 153<=y<=181: return ('notice_page',-1)
        if 75<=x<=120 and 153<=y<=181: return ('notice_page',1)
        return ('noop',None)
    if tab=='home' and 432 <= x < 579 and 44 <= y <= 91: return ('day',int((x-432)//21))
    if tab=='audio' and 382 <= x <= 576:
        if 94 <= y <= 116: return ('output',None)
        if 145 <= y <= 180:
            if x<=425: return ('volume_down',None)
            if x<=530: return ('mute',None)
            return ('volume_up',None)
    if 149 <= x <= 364 and 109 <= y <= 134:
        return ('seek',max(0.,min(1.,(x-PROGRESS[0])/PROGRESS[2])))
    if 143 <= y <= 180:
        if 149<=x<=181: return ('media','ShuffleToggle')
        if 333<=x<=367: return ('media','RepeatCycle')
        for center,action in zip(CONTROLS,('Previous','PlayPause','Next')):
            if abs(x-center)<=22: return ('media',action)
    return ('pin',None)
