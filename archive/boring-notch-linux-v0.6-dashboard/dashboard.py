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


def hit(x,y):
    """Use the same design coordinates for drawing and hit testing."""
    if 552 <= x <= 586 and 0 <= y <= 32: return ('close',None)
    if 149 <= x <= 364 and 109 <= y <= 134:
        return ('seek',max(0.,min(1.,(x-PROGRESS[0])/PROGRESS[2])))
    if 143 <= y <= 180:
        for center,action in zip(CONTROLS,('Previous','PlayPause','Next')):
            if abs(x-center)<=22: return ('media',action)
    return ('pin',None)
