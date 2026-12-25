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
    'General':(('hover','Hover to expand'),('always_title','Show compact title'),('reduced_motion','Reduce motion'),('language','Settings language'),('compact_clock','Clock during playback'),('autostart','Start at login')),
    'Appearance':(('accent','Accent color'),('size','Notch size'),('radius','Corner radius'),('position','Position'),('bars','Spectrum bars'),('hover_fx','Button feedback')),
    'Motion':(('speed','Animation speed'),('hover_delay','Hover delay'),('close_delay','Collapse delay'),('easing','Easing'),('tab_motion','Tab transitions'),('switch_motion','Animate switches')),
    'Media':(('scroll_titles','Scroll long titles'),('scroll_speed','Scroll speed'),('art_motion','Cover fade'),('time_display','Track time'),('strip_hold','Music strip delay'),('response','Spectrum response')),
    'Notifications':(('low_battery','Low battery'),('charger','Charger'),('bluetooth','Bluetooth devices'),('track_banner','Track banners'),('desktop_notifications','Desktop alerts'),('banner_time','Banner duration')),
    'Features':(('volume_hud','Volume HUD'),('brightness_hud','Brightness HUD'),('pomodoro','Pomodoro'),('monitor','System monitor'),('fullscreen','Hide in fullscreen'),('compact_timer','Compact timer')),
    'About':(),
    'Playback':(('player','Preferred player'),('artwork','Album artwork'),('visualizer','Music visualizer'),('sensitivity','Spectrum sensitivity'),
                ('compact_refresh','Compact refresh rate'),('compact_scroll','Scroll compact title')),
}
NAV=tuple(PAGES)[:-1]
PAGES['Apps']=(('app_notifications','Receive app alerts'),('app_banners','Show banners'),('private_notices','Hide message text'),('respect_dnd','Respect Do Not Disturb'))
PAGES['HUD']=(('volume_hud','Volume and mute'),('mic_hud','Microphone and mute'),('brightness_hud','Screen brightness'),('keyboard_hud','Keyboard backlight'),('airplane_hud','Airplane mode'))
PAGES['Idle']=(('idle_style','Idle design'),('idle_hold','Logo hold time'),('idle_paused','Show when paused'),('idle_font','Clock font'))
EDGES=(26,96,194,262,325,426,506,574)
ID=dict(zip(PAGES,('Umum','Tampilan','Gerak','Media','Notifikasi','Fitur','Tentang','Pemutar','Aplikasi','HUD','Siaga')))
ID.update({'Adaptive':'Adaptif','Full':'Penuh'})
ID.update(dict(zip([label for group in PAGES.values() for _,label in group],[
    'Buka saat disorot','Judul saat ringkas','Kurangi gerakan','Bahasa pengaturan','Jam saat musik','Mulai saat masuk',
    'Warna aksen','Ukuran notch','Lengkung sudut','Posisi','Batang spektrum','Sorotan tombol',
    'Kecepatan animasi','Jeda membuka','Jeda menutup','Kurva animasi','Transisi halaman','Animasi sakelar',
    'Gulir judul panjang','Kecepatan gulir','Transisi sampul','Waktu lagu','Jeda bilah musik','Respons spektrum',
    'Baterai lemah','Pengisi daya','Perangkat Bluetooth','Banner lagu','Notifikasi desktop','Durasi banner',
    'HUD volume','HUD kecerahan','Pomodoro','Monitor sistem','Sembunyi layar penuh','Pewaktu ringkas',
    'Pemutar utama','Sampul album','Visualisasi musik','Sensitivitas spektrum','Laju mode ringkas','Gulir judul ringkas','Terima notifikasi','Tampilkan banner','Sembunyikan isi','Ikuti Jangan Ganggu','Volume dan mute','Mikrofon dan mute','Kecerahan layar','Lampu keyboard','Mode pesawat','Desain siaga','Jeda antarlogo','Tampil saat dijeda','Font jam'])))
ID.update({'Reset defaults':'Atur ulang','Local preferences':'Preferensi lokal','Remaining':'Sisa','Duration':'Durasi','Center':'Tengah','Left':'Kiri','Right':'Kanan','Slow':'Lambat','Fast':'Cepat','High':'Tinggi','Low':'Rendah','Artwork':'Sampul','Auto':'Otomatis','Round':'Bulat','Small':'Kecil','Soft':'Lembut','Natural':'Alami','Classic':'Klasik','Smooth':'Halus','Quick':'Cepat','Relaxed':'Santai','Bold':'Tebal','Fine':'Tipis','Snappy':'Responsif'})

def lyric_area(x,y):
    return 378<=x<579 and 39<=y<182

def hit(x,y,tab="home",page="General",lyrics=False,lyric_controls=False,lyric_sync=False,lyric_pages=False):
    """Use the same design coordinates for drawing and hit testing."""
    if 552 <= x <= 586 and 0 <= y <= 32: return ('close',None)
    if 24 <= x <= 60 and 4 <= y <= 33: return ('tab','home')
    if 64 <= x <= 105 and 4 <= y <= 33: return ('tab','audio')
    if 106 <= x <= 143 and 4 <= y <= 33: return ('tab','shelf')
    if 147 <= x <= 184 and 4 <= y <= 33: return ('tab','notices')
    if 188 <= x <= 225 and 4 <= y <= 33: return ('tab','settings')
    if 229<=x<=265 and 4<=y<=33:return ('tab','focus')
    if 273<=x<339 and 5<=y<=30:return ('tab','monitor')
    if tab=='monitor':return ('noop',None)
    if tab=='focus':
        if 273<=x<573 and 72<=y<=104:
            from focus import PRESETS
            return ('preset',PRESETS[int((x-273)//60)])
        if 119<=y<=156 and 273<=x<=573:return ('timer','toggle' if x<465 else 'reset')
        return ('noop',None)
    if tab=='settings':
        if 26<=x<574 and 34<=y<59:
            return ('page',next(name for i,name in enumerate(NAV) if x<EDGES[i+1]))
        if page=='About':
            if 120<=y<156 and 26<=x<574:return ('link',min(2,int((x-26)//183)))
            return ('noop',None)
        if page in ('Appearance','Idle') and 337<=x<470 and 155<=y<=181:
            return ('page','Idle' if page=='Appearance' else 'Appearance')
        if page in ('Features','HUD') and 337<=x<470 and 155<=y<=181:
            return ('page','HUD' if page=='Features' else 'Features')
        if page in ('Notifications','Apps') and 337<=x<470 and 155<=y<=181:
            return ('page','Apps' if page=='Notifications' else 'Notifications')
        if page=='Apps' and 305<=x<=575 and 93<=y<=121:return ('unmute',None)
        if page in ('Media','Playback') and 337<=x<470 and 155<=y<=181:
            return ('page','Playback' if page=='Media' else 'Media')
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
        if 26<=x<=576 and 65<=y<149:return ('mute_app' if x>=508 else 'open_notice',int((y-65)//28))
        if 482<=x<=575 and 153<=y<=181: return ('notice_clear',None)
        if 25<=x<=70 and 153<=y<=181: return ('notice_page',-1)
        if 75<=x<=120 and 153<=y<=181: return ('notice_page',1)
        return ('noop',None)
    if tab=='home':
        if 26<=x<128 and 160<=y<183:return ('lyrics','toggle')
        if lyrics and lyric_area(x,y):
            if lyric_sync and 493<=x<=578 and 42<=y<65:return ('lyrics','timing')
            if lyric_controls and 155<=y<180:
                if 382<=x<431:return ('lyrics',-1)
                if 529<=x<578:return ('lyrics',1)
                if 435<=x<525:return ('lyrics',0)
            if lyric_pages and y>=66:return ('lyrics','more')
            return ('noop',None)
        if 432 <= x < 579 and 44 <= y <= 91: return ('day',int((x-432)//21))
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
