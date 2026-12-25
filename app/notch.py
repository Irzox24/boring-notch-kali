#!/usr/bin/env python3
"""Standalone GTK3 layer surface. Stable C ABI via ctypes; no build/typelibs needed."""
import argparse, ctypes as C, ctypes.util, fcntl, os, queue, signal, sys, time
import json
from pathlib import Path
from datetime import datetime, date
import dashboard as dash
from palette import DEFAULT as DEFAULT_ACCENT, artwork_accent
from shelf import Shelf, PAGE_SIZE
import lyrics_layout
from lyrics import LyricsPanel
from inbox import Inbox
from hardware import caption
from idle_logo import LogoCycle, eligible
from notices import History, SystemNotices, DesktopTasks
import dnd
from settings import Settings, SENSITIVITY, managed, ACCENTS, CHOICES, seconds
from motion import Tween, title_offset
from focus import Pomodoro, PRESETS
from activity import Activity, Changes, Bluetooth
from fullscreen import Observer
from palette import transition_color
from media import Client, stamp, number
from system_state import SystemClient, SystemState, key as track_key
from motion import CompactFrames, SpectrumMotion, NotchMotion, HudMotion, mix, smooth, input_rectangles
P, I, D, S = C.c_void_p, C.c_int, C.c_double, C.c_char_p

def display_version():
    try:
        data = json.loads(Path(__file__).with_name("version.json").read_text(encoding="utf-8"))
        return data["display_version"]
    except (OSError, ValueError, TypeError, KeyError):
        return "Version unavailable"


DISPLAY_VERSION = display_version()


class RegionRect(C.Structure):
    _fields_=[("x",I),("y",I),("width",I),("height",I)]

def lib(name): return C.CDLL(name)
def bind(l,n,r,*a):
    f=getattr(l,n); f.restype=r; f.argtypes=a; return f

def register_clock_font():
    # Private Fontconfig registration leaves all desktop font settings intact.
    base=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
    local=base/'plasma/plasmoids/org.irzaox.desktopcards/contents/ui/rog.ttf'
    if local.is_file():
        try:
            fc=lib('libfontconfig.so.1')
            current=bind(fc,'FcConfigGetCurrent',P)
            add=bind(fc,'FcConfigAppFontAddFile',I,P,S)
            if add(current(),os.fsencode(local)):return b'ROG Fonts - ES'
        except (OSError,AttributeError):pass
    return b'ROG Fonts, Sans'

def load(windowed):
    global clock_family
    clock_family=register_clock_font()
    global gtk,gdk,ca,go,gl,px,pa,pc,ls
    gtk=lib('libgtk-3.so.0'); gdk=lib('libgdk-3.so.0'); ca=lib('libcairo.so.2')
    go=lib('libgobject-2.0.so.0'); gl=lib('libglib-2.0.so.0'); px=lib('libgdk_pixbuf-2.0.so.0')
    pa=lib('libpango-1.0.so.0'); pc=lib('libpangocairo-1.0.so.0')
    ls=None if windowed else lib('libgtk-layer-shell.so.0')
    specs=[(gtk,'gtk_init_check',I,P,P),(gtk,'gtk_window_new',P,I),(gtk,'gtk_window_set_title',None,P,S),
    (gtk,'gtk_window_set_decorated',None,P,I),(gtk,'gtk_window_set_resizable',None,P,I),
    (gtk,'gtk_window_set_accept_focus',None,P,I),(gtk,'gtk_window_set_focus_on_map',None,P,I),
    (gtk,'gtk_window_set_default_size',None,P,I,I),(gtk,'gtk_window_resize',None,P,I,I),
    (gtk,'gtk_widget_set_size_request',None,P,I,I),(gtk,'gtk_widget_set_app_paintable',None,P,I),
    (gtk,'gtk_widget_get_screen',P,P),(gtk,'gtk_widget_set_visual',None,P,P),
    (gtk,'gtk_widget_get_allocated_width',I,P),(gtk,'gtk_widget_get_allocated_height',I,P),
    (gtk,'gtk_widget_add_events',None,P,I),(gtk,'gtk_widget_show_all',None,P),(gtk,'gtk_widget_queue_draw',None,P),
    (gtk,'gtk_widget_queue_draw_area',None,P,I,I,I,I),
    (ca,'cairo_clip_extents',None,P,C.POINTER(D),C.POINTER(D),C.POINTER(D),C.POINTER(D)),
    (gtk,'gtk_widget_get_scale_factor',I,P),
    (gtk,'gtk_icon_theme_get_default',P),(gtk,'gtk_icon_theme_load_icon',P,P,S,I,I,P),
    (gtk,'gtk_widget_input_shape_combine_region',None,P,P),
    (ca,'cairo_region_create_rectangles',P,C.POINTER(RegionRect),I),
    (ca,'cairo_region_status',I,P),(ca,'cairo_region_destroy',None,P),
    (ca,'cairo_paint_with_alpha',None,P,D),(ca,'cairo_mask_surface',None,P,P,D,D),
    (gtk,'gtk_widget_add_tick_callback',C.c_uint,P,P,P,P),
    (gdk,'gdk_frame_clock_get_frame_time',C.c_int64,P),
    (gtk,'gtk_widget_destroy',None,P),(gtk,'gtk_main',None),(gtk,'gtk_main_quit',None),
    (gdk,'gdk_screen_get_rgba_visual',P,P),(gdk,'gdk_event_get_coords',I,P,C.POINTER(D),C.POINTER(D)),
    (gdk,'gdk_event_get_button',I,P,C.POINTER(C.c_uint)),(gdk,'gdk_cairo_set_source_pixbuf',None,P,P,D,D),
    (go,'g_signal_connect_data',C.c_ulong,P,S,P,P,P,I),(go,'g_object_ref',P,P),(go,'g_object_unref',None,P),
    (gl,'g_timeout_add',C.c_uint,C.c_uint,P,P),
    (ca,'cairo_image_surface_create',P,I,I,I),(ca,'cairo_surface_status',I,P),
    (ca,'cairo_surface_set_device_scale',None,P,D,D),(ca,'cairo_surface_destroy',None,P),
    (ca,'cairo_create',P,P),(ca,'cairo_destroy',None,P),
    (ca,'cairo_pattern_create_linear',P,D,D,D,D),
    (ca,'cairo_pattern_add_color_stop_rgba',None,P,D,D,D,D,D),
    (ca,'cairo_set_source',None,P,P),(ca,'cairo_pattern_destroy',None,P),
    (ca,'cairo_set_source_surface',None,P,P,D,D),(ca,'cairo_status',I,P),
    (px,'gdk_pixbuf_new_from_file_at_scale',P,S,I,I,I,P),
    (px,'gdk_pixbuf_loader_set_size',None,P,I,I),
    (px,'gdk_pixbuf_loader_new',P),(px,'gdk_pixbuf_loader_write',I,P,P,C.c_size_t,P),
    (px,'gdk_pixbuf_loader_close',I,P,P),(px,'gdk_pixbuf_loader_get_pixbuf',P,P),
    (px,'gdk_pixbuf_get_width',I,P),(px,'gdk_pixbuf_get_height',I,P),(px,'gdk_pixbuf_scale_simple',P,P,I,I,I),
    (px,'gdk_pixbuf_get_pixels',P,P),(px,'gdk_pixbuf_get_rowstride',I,P),(px,'gdk_pixbuf_get_n_channels',I,P),
    (pc,'pango_cairo_create_layout',P,P),(pc,'pango_cairo_show_layout',None,P,P),
    (pa,'pango_layout_get_pixel_size',None,P,C.POINTER(I),C.POINTER(I)),
    (pa,'pango_layout_get_iter',P,P),(pa,'pango_layout_iter_next_line',I,P),
    (pa,'pango_layout_iter_get_line_yrange',None,P,P,P),(pa,'pango_layout_iter_free',None,P),
    (pa,'pango_layout_set_wrap',None,P,I),(pa,'pango_layout_set_height',None,P,I),
    (pa,'pango_layout_set_alignment',None,P,I),(pa,'pango_layout_set_text',None,P,S,I),(pa,'pango_layout_set_width',None,P,I),
    (pa,'pango_layout_set_single_paragraph_mode',None,P,I),(pa,'pango_layout_set_ellipsize',None,P,I),
    (pa,'pango_layout_set_font_description',None,P,P),(pa,'pango_font_description_from_string',P,S),
    (pa,'pango_font_description_set_family',None,P,S),
    (pa,'pango_font_description_set_absolute_size',None,P,D),(pa,'pango_font_description_free',None,P)]
    for n,r,args in [('save',None,()),('restore',None,()),('set_operator',None,(I,)),('paint',None,()),
        ('set_source_rgba',None,(D,D,D,D)),('move_to',None,(D,D)),('line_to',None,(D,D)),
        ('curve_to',None,(D,D,D,D,D,D)),('close_path',None,()),('fill',None,()),('rectangle',None,(D,D,D,D)),
        ('clip',None,()),('stroke',None,()),('set_line_width',None,(D,)),('set_line_cap',None,(I,)),('translate',None,(D,D)),('scale',None,(D,D)),('new_path',None,()),('push_group',None,()),('pop_group_to_source',None,())]:
        specs.append((ca,'cairo_'+n,r,P,*args))
    if ls:
        specs.extend([(ls,'gtk_layer_is_supported',I),(ls,'gtk_layer_init_for_window',None,P),
        (ls,'gtk_layer_set_layer',None,P,I),(ls,'gtk_layer_set_anchor',None,P,I,I),
        (ls,'gtk_layer_set_exclusive_zone',None,P,I),(ls,'gtk_layer_set_margin',None,P,I,I)])
        if hasattr(ls,'gtk_layer_set_keyboard_mode'): specs.append((ls,'gtk_layer_set_keyboard_mode',None,P,I))
    for spec in specs: bind(*spec)
    dnd.bind_api(sys.modules[__name__])


def trace(*s): print('[BN-STANDALONE]',*s,flush=True)

def color(cr,r,g,b,a=1): ca.cairo_set_source_rgba(cr,r,g,b,a)
def rect(cr,x,y,w,h,c):
    if w<=0 or h<=0: return
    color(cr,*c); ca.cairo_rectangle(cr,x,y,w,h); ca.cairo_fill(cr)
def rounded(cr,x,y,w,h,r):
    r=min(r,w/2,h/2); k=.55228475; ca.cairo_new_path(cr)
    ca.cairo_move_to(cr,x+r,y); ca.cairo_line_to(cr,x+w-r,y)
    ca.cairo_curve_to(cr,x+w-r+k*r,y,x+w,y+r-k*r,x+w,y+r)
    ca.cairo_line_to(cr,x+w,y+h-r); ca.cairo_curve_to(cr,x+w,y+h-r+k*r,x+w-r+k*r,y+h,x+w-r,y+h)
    ca.cairo_line_to(cr,x+r,y+h); ca.cairo_curve_to(cr,x+r-k*r,y+h,x,y+h-r+k*r,x,y+h-r)
    ca.cairo_line_to(cr,x,y+r); ca.cairo_curve_to(cr,x,y+r-k*r,x+r-k*r,y,x+r,y); ca.cairo_close_path(cr)
def fill_round(cr,x,y,w,h,r,c): rounded(cr,x,y,w,h,r); color(cr,*c); ca.cairo_fill(cr)
def shape(cr,w,h,radius=20):
    wing=min(14,w/10); r=min(radius,h*.43)
    ca.cairo_new_path(cr); ca.cairo_move_to(cr,0,0); ca.cairo_line_to(cr,w,0)
    ca.cairo_curve_to(cr,w-wing*.7,0,w-wing,4,w-wing,12)
    ca.cairo_line_to(cr,w-wing,h-r); ca.cairo_curve_to(cr,w-wing,h-2,w-wing-r*.45,h,w-wing-r,h)
    ca.cairo_line_to(cr,wing+r,h); ca.cairo_curve_to(cr,wing+r*.45,h,wing,h-2,wing,h-r)
    ca.cairo_line_to(cr,wing,12); ca.cairo_curve_to(cr,wing,4,wing*.7,0,0,0); ca.cairo_close_path(cr)
def text(cr,x,y,value,size,width,c=(1,1,1),bold=False,align=0,measure=False,family=None,box=None):
    if width<=0: return
    layout=pc.pango_cairo_create_layout(cr)
    font=pa.pango_font_description_from_string(b'Sans Bold' if bold else b'Sans')
    if family:pa.pango_font_description_set_family(font,family)
    pa.pango_font_description_set_absolute_size(font,size*1024)
    pa.pango_layout_set_font_description(layout,font); pa.pango_font_description_free(font)
    pa.pango_layout_set_alignment(layout,align); pa.pango_layout_set_single_paragraph_mode(layout,1); pa.pango_layout_set_width(layout,int(width*1024)); pa.pango_layout_set_ellipsize(layout,3)
    raw=str(value or '').encode('utf-8','replace'); pa.pango_layout_set_text(layout,raw,len(raw))
    if box:
        pa.pango_layout_set_single_paragraph_mode(layout,0)
        pa.pango_layout_set_wrap(layout,2)
        pa.pango_layout_set_height(layout,int(box*1024))
        height=I()
        pa.pango_layout_get_pixel_size(layout,None,C.byref(height))
        y+=max(0,(box-height.value)//2)
    if measure:
        used=I()
        pa.pango_layout_get_pixel_size(layout,C.byref(used),None)
    color(cr,*c); ca.cairo_move_to(cr,x,y); pc.pango_cairo_show_layout(cr,layout); go.g_object_unref(layout)
    if measure:return used.value

def polygon(cr,points,c):
    ca.cairo_new_path(cr); ca.cairo_move_to(cr,*points[0])
    for p in points[1:]: ca.cairo_line_to(cr,*p)
    ca.cairo_close_path(cr); color(cr,*c); ca.cairo_fill(cr)

def icon(cr,name,x,y,size,c):
    # Hand-drawn vector glyphs; avoid font-specific media symbols.
    u=size/2
    if name in ('play','previous','next'):
        if name=='play': polygon(cr,[(x-u*.65,y-u),(x+u,y),(x-u*.65,y+u)],c)
        else:
            d=1 if name=='next' else -1
            for center in (x-u*.42,x+u*.42):
                polygon(cr,[(center-d*u*.4,y-u*.60),(center+d*u*.5,y),(center-d*u*.4,y+u*.60)],c)
    elif name=='pause':
        for dx in (-u*.57,u*.12): fill_round(cr,x+dx,y-u*.85,u*.46,u*1.7,1.2,c)
    elif name=='timer':
        fill_round(cr,x-6,y-5,12,12,6,c)
        fill_round(cr,x-4.5,y-3.5,9,9,4.5,(.06,.06,.08))
        rect(cr,x-2,y-7,4,1.5,c)
        rect(cr,x-.7,y-2,1.4,4,c)
        rect(cr,x,y+1,3,1.4,c)
    elif name=='home':
        polygon(cr,[(x-u,y),(x,y-u),(x+u,y),(x+u*.65,y),(x+u*.65,y+u*.85),(x-u*.65,y+u*.85),(x-u*.65,y)],c)
        rect(cr,x-1.2,y+1,2.4,4,(.085,.085,.09))
    elif name in ('shuffle','repeat'):
        color(cr,*c); ca.cairo_set_line_width(cr,1.5); ca.cairo_set_line_cap(cr,1)
        paths=([(-7,-4),(-3,-4),(3,4),(7,4)], [(-7,4),(-3,4),(3,-4),(7,-4)]) if name=='shuffle' else ([(-6,-3),(5,-3),(7,-1)],[(6,3),(-5,3),(-7,1)])
        for points in paths:
            ca.cairo_move_to(cr,x+points[0][0],y+points[0][1])
            for dx,dy in points[1:]: ca.cairo_line_to(cr,x+dx,y+dy)
            ca.cairo_stroke(cr)
        if name=='shuffle':
            for yy in (-4,4): polygon(cr,[(x+4,y+yy-2.5),(x+8,y+yy),(x+4,y+yy+2.5)],c)
        else:
            polygon(cr,[(x+4,y-3),(x+7,y-1),(x+8,y-5)],c)
            polygon(cr,[(x-4,y+3),(x-7,y+1),(x-8,y+5)],c)
    elif name=='speaker':
        polygon(cr,[(x-6,y-3),(x-2,y-3),(x+2,y-7),(x+2,y+7),(x-2,y+3),(x-6,y+3)],c)
        color(cr,*c); ca.cairo_set_line_width(cr,1.3); ca.cairo_move_to(cr,x+4,y-4); ca.cairo_curve_to(cr,x+8,y-2,x+8,y+2,x+4,y+4); ca.cairo_stroke(cr)
    elif name=='shelf':
        color(cr,*c);ca.cairo_set_line_width(cr,1.5);ca.cairo_move_to(cr,x-7,y-5);ca.cairo_line_to(cr,x-4,y-5);ca.cairo_line_to(cr,x-2,y-7);ca.cairo_line_to(cr,x+6,y-7);ca.cairo_line_to(cr,x+7,y+5);ca.cairo_line_to(cr,x-7,y+5);ca.cairo_close_path(cr);ca.cairo_stroke(cr)
    elif name=='bell':
        color(cr,*c);ca.cairo_set_line_width(cr,1.5);ca.cairo_move_to(cr,x-6,y+4);ca.cairo_curve_to(cr,x-2,y+1,x-6,y-7,x,y-7);ca.cairo_curve_to(cr,x+6,y-7,x+2,y+1,x+6,y+4);ca.cairo_close_path(cr);ca.cairo_stroke(cr);fill_round(cr,x-1.5,y+5,3,2,1,c)
    elif name=='settings':
        color(cr,*c);ca.cairo_set_line_width(cr,1.5)
        for yy,offset in [(-4,-2),(0,3),(4,-1)]:
            ca.cairo_move_to(cr,x-7,y+yy);ca.cairo_line_to(cr,x+7,y+yy);ca.cairo_stroke(cr)
            fill_round(cr,x+offset-1.5,y+yy-2,3,4,1,c)
    elif name=='lyrics':
        fill_round(cr,x-u,y-u*.85,size,size*.78,2.5,c)
        polygon(cr,[(x-u*.55,y+u*.5),(x-u*.55,y+u),(x+u*.05,y+u*.5)],c)
        for i in range(2):
            fill_round(cr,x-u*.62,y-u*.43+i*u*.47,u*(1.24 if not i else .85),max(1.,size*.08),.7,(.04,.04,.05))
    elif name=='calendar':
        fill_round(cr,x-u,y-u*.8,size,size*.86,.15*size,c)
        fill_round(cr,x-u*.85,y-u*.4,size*.85,size*.61,.05*size,(.008,.008,.010))
        for i in range(3):
            for j in range(2): rect(cr,x+size*(i*.25-.30),y+size*(j*.2-.05),size*.10,size*.10,c)

def battery_icon(cr,x,y,power):
    muted=(.55,.56,.59); green=(.35,.81,.44)
    fill_round(cr,x,y,32,14,3,muted); fill_round(cr,x+1,y+1,30,12,2,(.008,.008,.010))
    fill_round(cr,x+33,y+4,2,6,1,muted)
    if power.percent is not None:
        c=green if power.plugged else ((.93,.31,.27) if power.percent<=15 else (.89,.90,.91))
        if power.percent>0: fill_round(cr,x+3,y+3,26*power.percent/100,8,1.5,c)
    if power.status=='Charging':
        polygon(cr,[(x+17,y+1),(x+11,y+8),(x+16,y+8),(x+14,y+13),(x+22,y+5),(x+17,y+5)],(1,1,1))


class Notch:
    def __init__(self,args):
        self.args=args; self.settings=Settings(ephemeral=args.windowed); self.client=Client(); self.callbacks=[]; self.expanded=False; self.pinned=False; self.inside=False
        self.suppress=False; self.entered=0; self.left=0; self.closed=False; self.failed=False; self.pix=None; self.art_key=None; self.previous_pix=None; self.art_wait=0.
        self.art_data=None; self.art_revision=0
        self.battery=dash.Battery(); self.today=date.today(); self.next_system=0.
        self.system_client=SystemClient(); self.system=SystemState(); self.tab="home"; self.selected_day=None
        self.client.on_control=getattr(self.system_client,"refresh_media",None)
        self.shelf=Shelf();self.history=History();self.system_notices=SystemNotices()
        self.tasks=DesktopTasks(getattr(args,"desktop_notifications",False) or self.settings["desktop_notifications"]);self.shelf_page=0;self.notice_page=0;self.shelf_message=""
        self.inbox=Inbox(self.settings,self.history)
        self.lyrics=LyricsPanel()
        self.lyric_painted=1.
        self.filtered_songs=0
        self.notice_icons={}
        self.notice=None;self.notice_until=0.;self.art_accent=DEFAULT_ACCENT
        self.logo=LogoCycle()
        self.logo_idle=eligible(self.settings,{},False)
        self.idle_blend=Tween(self.logo_idle,cubic=True)
        self.last_media=()
        self.logo_preview=False
        self.painted_phase=None
        self.track={}; self.bands=[0]*16; self.audio='offline'; self.online=False
        self.motion=SpectrumMotion(); self.transition=NotchMotion(); self.transition.reduced=self.settings["reduced_motion"]; self.geometry=self.transition.frame(time.monotonic()); self.last_frame=time.monotonic()
        self.page='General'
        self.art_fade=Tween(1.)
        self.title_width=0
        self.title_start=None
        self.scroll_x=0.
        self.scrolling=False
        self.compact_width=0
        self.compact_start=None
        self.compact_scroll=self.painted_compact_scroll=0.
        self.compact_frames=CompactFrames()
        self.painted_progress=0.
        self.focus=Pomodoro()
        self.activity=Activity(self.system_client)
        self.changes=Changes()
        self.bluetooth=Bluetooth()
        self.observer=None
        self.hidden=False
        self.hud=None
        self.hud_motion=HudMotion()
        self.hud_width=False
        self.hot=None
        self.update_status=''
        self.flash_until=0
        self.song_in=Tween(1.)
        self.bolt=Tween(1.)
        self.zoom=1.
        self.tab_in=Tween(1.)
        self.switches={k:Tween(float(v)) for k,v in self.settings.values.items() if isinstance(v,bool)}
        self.configure_motion()
        self.update_logo(time.monotonic())
        self.region_key=None; self.layer_cache={}; self.last_geometry=None; self.last_transition=False
        self.last_painted_bands=[-1.0]*16; self.last_painted_state=None
        self.tick_id=0; self.timer=None; self.idle_timer=None
        self.w=gtk.gtk_window_new(0)
        if not self.w: raise RuntimeError('GTK window failed')
        gtk.gtk_window_set_title(self.w,b'Boring Notch Linux - Standalone')
        gtk.gtk_window_set_decorated(self.w,0); gtk.gtk_window_set_resizable(self.w,0)
        gtk.gtk_window_set_accept_focus(self.w,int(args.windowed)); gtk.gtk_window_set_focus_on_map(self.w,0)
        gtk.gtk_widget_set_app_paintable(self.w,1)
        screen=gtk.gtk_widget_get_screen(self.w); visual=gdk.gdk_screen_get_rgba_visual(screen)
        if visual: gtk.gtk_widget_set_visual(self.w,visual)
        if not args.windowed:
            if not ls.gtk_layer_is_supported(): raise RuntimeError('Layer Shell not supported by active display')
            ls.gtk_layer_init_for_window(self.w)
            ls.gtk_layer_set_layer(self.w,3 if args.edge else 2)
            ls.gtk_layer_set_anchor(self.w,2,1)  # TOP, horizontally centered
            ls.gtk_layer_set_exclusive_zone(self.w,-1 if args.edge else 0)
            ls.gtk_layer_set_margin(self.w,2,args.margin)
            if hasattr(ls,'gtk_layer_set_keyboard_mode'): ls.gtk_layer_set_keyboard_mode(self.w,0)
        self.connect('motion-notify-event',C.CFUNCTYPE(I,P,P,P),self.pointer)
        self.connect('draw',C.CFUNCTYPE(I,P,P,P),self.draw)
        self.connect('enter-notify-event',C.CFUNCTYPE(I,P,P,P),self.enter)
        self.connect('leave-notify-event',C.CFUNCTYPE(I,P,P,P),self.leave)
        self.connect('button-press-event',C.CFUNCTYPE(I,P,P,P),self.click)
        self.connect('destroy',C.CFUNCTYPE(None,P,P),self.destroy)
        gtk.gtk_widget_add_events(self.w,(1<<8)|(1<<12)|(1<<13))
        self.layout()
        if not args.windowed:
            self.activity.start()
            self.bluetooth.start()
            self.inbox.start()
        # Keep one surface mapped: no repeated compositor resize during morph.
        self.dnd=dnd.FileDrag(self,sys.modules[__name__])
        gtk.gtk_widget_show_all(self.w); self.update_input_region()
        self.client.start(); self.system_client.start()
        self.start=time.monotonic(); self.last_frame=self.start
        self.timer=C.CFUNCTYPE(I,P,P,P)(self.frame_tick); self.callbacks.append(self.timer)
        self.idle_timer=C.CFUNCTYPE(I,P)(self.idle_tick); self.callbacks.append(self.idle_timer)
        gl.g_timeout_add(100,C.cast(self.idle_timer,P),None)
        self.wake()
        trace('READY','WINDOWED' if args.windowed else 'WAYLAND_LAYER', 'edge' if args.edge else 'avoid-panel')
    def wake(self):
        if not self.closed and self.timer is not None and not self.tick_id:
            self.tick_id=gtk.gtk_widget_add_tick_callback(self.w,C.cast(self.timer,P),None,None)
    def layout(self):
        self.zoom=int(self.settings['size'][:-1])/100
        w,h=round(600*self.zoom),round(190*self.zoom)
        gtk.gtk_widget_set_size_request(self.w,w,h)
        gtk.gtk_window_resize(self.w,w,h)
        if not self.args.windowed:
            for side,name in enumerate(('Left','Right')):
                ls.gtk_layer_set_anchor(self.w,side,int(self.settings['position']==name))
            if self.settings['fullscreen'] and not self.observer:
                self.observer=Observer()
                self.observer.thread.start()
            elif self.observer and not self.settings['fullscreen']:
                self.observer.close()
                self.observer=None
        self.region_key=None

    def design_point(self,x,y):
        width=gtk.gtk_widget_get_allocated_width(self.w)
        return (x-width/2)/self.zoom+300,y/self.zoom
    def target(self,x,y):
        panel=self.lyrics
        return dash.hit(*self.design_point(x,y),self.tab,self.page,self.settings['lyrics_open'],
                        bool(panel.sheet and (not panel.synced or panel.tuning)),panel.synced,panel.pages>1)

    def pointer(self,widget,event,_):
        if self.geometry[0]<.98 or not self.settings['hover_fx']:return 0
        x,y=D(),D()
        gdk.gdk_event_get_coords(event,C.byref(x),C.byref(y))
        hit=self.target(x.value,y.value)
        hot=hit if hit[0] in ('media','tab','setting','page','close','lyrics') else None
        if self.hot!=hot:
            self.hot=hot
            gtk.gtk_widget_queue_draw(self.w)
        return 0

    def configure_motion(self):
        prefs=self.settings
        self.client.preferred=prefs['player']
        self.client.art_enabled=prefs['artwork']
        self.bluetooth.enabled=prefs['bluetooth']
        self.activity.read_light=prefs['brightness_hud']
        self.radius={'Round':20,'Soft':13,'Small':7}[prefs['radius']]
        if self.focus.enabled!=prefs['pomodoro']:
            self.focus.enabled=prefs['pomodoro']
            if self.focus.phase!='Focus':self.focus.reset()
        for tween in (self.transition.open,self.transition.strip,self.idle_blend):
            tween.natural=prefs['easing']=='Natural'
            tween.cubic=prefs['easing']!='Smooth'
        self.transition.reduced=prefs['reduced_motion']
        self.transition.speed={'Smooth':1.,'Quick':.68,'Relaxed':1.35}[prefs['speed']]
        self.transition.STRIP_HOLD=seconds(prefs['strip_hold'])
        self.motion.attack,self.motion.release={'Normal':(.024,.073),'Soft':(.052,.155),'Snappy':(.014,.048)}[prefs['response']]
        if self.transition.reduced or not prefs['art_motion']:
            self.drop_old_art()
            self.song_in=Tween(1.)
            self.art_fade=Tween(1.)
        if not prefs['hover_fx']:self.hot=None
        self.transition.banner_time=seconds(prefs['banner_time'])
        self.transition.track_banner=prefs['track_banner']
        self.hover_delay=seconds(prefs['hover_delay'])
        self.close_delay=seconds(prefs['close_delay'])
        now=time.monotonic()
        for key,tween in self.switches.items():
            if self.transition.reduced or not prefs['switch_motion']:
                self.switches[key]=Tween(float(prefs[key]))
            else:
                tween.retarget(float(prefs[key]),now,.16*self.transition.speed)
        if self.transition.reduced or not prefs['tab_motion']:
            self.tab_in=Tween(1.)
    def tab_enter(self):
        if self.settings['tab_motion'] and not self.transition.reduced:
            self.tab_in=Tween(0.)
            self.tab_in.retarget(1.,time.monotonic(),.18*self.transition.speed)
        self.wake()
        gtk.gtk_widget_queue_draw(self.w)
    def spectrum_visible(self):
        return not self.hidden and self.settings['visualizer'] and (self.geometry[0]<.98 or self.tab in ('home','audio'))
    def bars_visible(self):
        # Keep the audio stream warm during a brief HUD, without painting under it.
        return self.spectrum_visible() and not (self.geometry[0]==0 and self.hud_motion.alpha.value==1)
    def needs_frame(self):
        pending_hover=(not self.args.no_hover and self.settings['hover'] and self.inside and not self.expanded and not self.suppress)
        pending_close=(not self.args.no_hover and not self.inside and self.expanded and not self.pinned and not (self.dnd.hover or self.dnd.pending or self.dnd.dragging))
        if self.lyrics.animation.duration or self.lyrics.slide:return True
        return bool(self.hud_motion.moving or self.logo.moving or self.idle_blend.duration or self.song_in.duration or self.bolt.duration or self.scrolling or self.art_fade.duration or self.tab_in.duration or any(t.duration for t in self.switches.values()) or pending_hover or pending_close or self.transition.moving or self.transition.banner.duration or
                    (self.bars_visible() and (max(self.motion.values,default=0)>.002 or
                    (self.audio=='live' and self.track.get('status')=='Playing' and max(self.bands,default=0)>.002))))
    def steady_playback(self):
        return (self.settings['compact_refresh']=='Adaptive' and self.transition.playing
                and not self.expanded and not self.inside and not self.hidden
                and self.geometry==(0,0,260,30) and not self.transition.moving
                and not self.transition.banner.duration and not self.idle_blend.duration
                and not self.art_fade.duration and not self.song_in.duration
                and not self.hud_motion.item and not self.hud and not self.notice
                and not self.activity.hardware.events and not self.inbox.pending
                and not (self.scrolling and self.settings['scroll_speed']=='Fast'))
    def frame_tick(self,widget,clock,data):
        now=gdk.gdk_frame_clock_get_frame_time(clock)*1e-6
        if not self.compact_frames.ready(now,self.steady_playback()) and not self.closed:
            return 1
        keep=self.tick(widget,clock,data)
        if not keep or not self.needs_frame():
            self.tick_id=0; return 0
        return 1
    def idle_tick(self,*_):
        if self.closed: return 0
        if not self.tick_id:
            if not self.tick(): return 0
            if self.needs_frame(): self.wake()
        return 1
    def connect(self,name,typ,func):
        cb=typ(func); self.callbacks.append(cb)
        go.g_signal_connect_data(self.w,name.encode(),C.cast(cb,P),None,None,0)
    def update_input_region(self):
        _,_,width,height=self.geometry
        canvas=max(round(600*self.zoom),gtk.gtk_widget_get_allocated_width(self.w))
        key=(canvas,round(width*self.zoom),0 if self.hidden else round(height*self.zoom),self.zoom,self.radius)
        if key==self.region_key: return
        rows=list(input_rectangles(*key))
        array=(RegionRect*len(rows))(*(RegionRect(*row) for row in rows))
        region=ca.cairo_region_create_rectangles(array,len(rows))
        if not region or ca.cairo_region_status(region)!=0:
            if region: ca.cairo_region_destroy(region)
            raise RuntimeError('Could not set safe input region')
        try: gtk.gtk_widget_input_shape_combine_region(self.w,region)
        finally: ca.cairo_region_destroy(region)
        self.region_key=key
    def change(self,expanded):
        if self.expanded==expanded: return
        self.expanded=expanded
        if not expanded: self.selected_day=None
        self.transition.set_open(expanded,time.monotonic())
        self.last_transition=True
        self.wake()
        gtk.gtk_widget_queue_draw(self.w)
        trace('EXPANDED' if expanded else 'COLLAPSED','pinned='+str(self.pinned))
    def enter(self,*_):
        self.inside=True; self.entered=time.monotonic(); self.wake(); trace('ENTER'); return 0
    def leave(self,*_):
        self.hot=None; self.inside=False; self.left=time.monotonic(); self.suppress=False; self.wake(); trace('LEAVE'); return 0
    def clear_apps(self):
        self.inbox.songs.waiting.clear()
        self.inbox.pending.clear()
        self.inbox.active.clear()
        for e in tuple(self.history.entries):
            if e.app:self.history.entries.remove(e)
        if self.notice and self.notice.app:self.dismiss_app()
        self.notice_page=0
        self.release_cache()
        self.last_painted_state=None

    def dismiss_app(self):
        self.notice=None
        self.notice_until=0
        self.transition.banner_until=0
        self.wake()

    def open_notice(self,event):
        if not self.inbox.invoke(event):
            self.tab='notices'
            if not self.expanded:
                self.pinned=True
                self.change(True)
            self.tab_enter()
        if self.notice and self.notice.app:self.dismiss_app()

    def app_tick(self,now):
        current=self.notice
        if self.hidden or (self.inbox.inhibited and self.settings['respect_dnd']):
            self.inbox.pending.clear()
            if current and current.app:self.dismiss_app()
            return
        if self.hud or self.transition.strip.value or not self.inbox.pending:return
        if current and now<self.notice_until:
            if not current.app:return
            match=next((e for e in self.inbox.pending if e.ident==current.ident),None)
            if not match:return
            self.inbox.pending.remove(match)
            self.notice=match
            return
        self.notice=self.inbox.pending.popleft()
        self.notice_page=0
        self.notice_until=now+self.transition.banner_time
        if not self.expanded:self.transition.banner_until=self.notice_until
        self.wake()
        trace('APP_BANNER',self.notice.ident)

    def click(self,widget,event,_):
        b=C.c_uint(); x=D(); y=D(); gdk.gdk_event_get_button(event,C.byref(b)); gdk.gdk_event_get_coords(event,C.byref(x),C.byref(y))
        if b.value==3: gtk.gtk_widget_destroy(self.w); return 1
        if b.value!=1: return 0
        self.dnd.origin=None
        w=gtk.gtk_widget_get_allocated_width(self.w)
        hit_header=270<=(x.value-w/2)/self.zoom+300<=543 and y.value/self.zoom<=30
        if (self.hud or self.hud_motion.item) and (self.geometry[0]<.05 or (self.geometry[0]>=.98 and hit_header)):
            # A HUD covers the notification beneath it. Never open it by accident.
            if self.hud and self.transition.banner_until==self.hud[2]:
                self.transition.banner_until=self.notice_until if self.notice else 0.
            self.hud=None
            self.wake()
            return 1
        if self.notice and self.notice.app:
            hit_header=272<=(x.value-w/2)/self.zoom+300<=545 and y.value/self.zoom<=31
            if self.geometry[0]<.05 or (self.geometry[0]>=.98 and hit_header and self.tab!='notices'):
                self.open_notice(self.notice)
                return 1
        if self.geometry[0]>=.98:
            kind,value=self.target(x.value,y.value)
            if self.settings['hover_fx']:
                self.hot=(kind,value)
                self.flash_until=time.monotonic()+.14
                gtk.gtk_widget_queue_draw(self.w)
            if kind=='lyrics':
                if value=='toggle':
                    self.settings.toggle('lyrics_open')
                    self.selected_day=None
                    self.lyrics.update(self.track,self.settings['lyrics_open'],time.monotonic(),
                                       self.transition.reduced,self.transition.speed)
                elif value=='timing':
                    self.lyrics.tuning=not self.lyrics.tuning
                    self.lyrics._reset_pages()
                elif value=='more':
                    self.lyrics.page=(self.lyrics.page+1)%self.lyrics.pages
                    self.lyrics.page_override=True
                else:
                    self.lyrics.adjust(value,time.monotonic(),self.transition.reduced,self.transition.speed)
                self.wake()
                gtk.gtk_widget_queue_draw(self.w)
                return 1
            if kind in ('mute_app','open_notice'):
                index=self.notice_page*3+value
                if index<len(self.history.entries):
                    e=self.history.entries[index]
                    if e.app and kind=='open_notice':self.open_notice(e)
                    elif e.app:
                        muted=list(self.settings['muted_apps'])
                        if e.app in muted:muted.remove(e.app)
                        else:muted.append(e.app)
                        if self.settings.save(dict(self.settings.values,muted_apps=muted)):
                            for other in tuple(self.inbox.pending):
                                if other.app in muted:self.inbox.pending.remove(other)
                            if self.notice and self.notice.app in muted:self.dismiss_app()
                return 1
            if kind=='unmute':
                self.settings.save(dict(self.settings.values,muted_apps=()))
                return 1
            if kind=='link':
                if value==2:
                    if self.update_status!='…':
                        self.update_status='…'
                        self.tasks.enqueue('check')
                else:self.tasks.enqueue('link',('','/releases')[value])
                return 1
            if kind=='tab' and value=='monitor' and not self.settings['monitor']:return 1
            if kind in ('tab','page'):
                if kind=='tab':
                    if self.tab==value:return 1
                    self.tab=value
                else:
                    if self.page==value:return 1
                    self.page=value
                self.tab_enter()
                return 1
            if kind in ('preset','timer'):
                if kind=='preset':
                    if not self.focus.badge:self.focus.reset(value)
                elif value=='reset':self.focus.reset()
                else:self.focus.toggle(time.monotonic())
                gtk.gtk_widget_queue_draw(self.w)
                return 1
            if kind=='noop': return 1
            if kind=='setting':
                if value=='reset':ok=self.settings.reset()
                elif value=='autostart' and not self.args.windowed and not managed():return 1
                else:ok=self.settings.toggle(value)
                self.configure_motion()
                if value in ('app_notifications','reset') and not self.args.windowed:
                    if self.settings['app_notifications']:self.inbox.start()
                    else:self.inbox.close()
                if value in ('private_notices','app_notifications','reset'):self.clear_apps()
                if not self.settings['app_banners']:
                    self.inbox.pending.clear()
                    if self.notice and self.notice.app:self.dismiss_app()
                if value in ('reset','size','position','fullscreen'):self.layout()
                self.wake()
                self.tasks.enabled=getattr(self.args,'desktop_notifications',False) or self.settings['desktop_notifications']
                trace('SETTING',value,'OK' if ok else 'NOT_SAVED');gtk.gtk_widget_queue_draw(self.w);return 1
            if kind=='shelf_page': self.shelf_page=max(0,min(self.shelf.pages()-1,self.shelf_page+value));return 1
            if kind=='notice_page': self.notice_page=max(0,min(max(0,(len(self.history.entries)-1)//3),self.notice_page+value));return 1
            if kind=='notice_clear': self.clear_apps(); self.history.clear();self.notice_page=0;return 1
            if kind.startswith('shelf_'):
                index=self.shelf_page*PAGE_SIZE+value
                if 0<=index<len(self.shelf.items):
                    path=self.shelf.items[index]
                    if kind=='shelf_item': self.dnd.arm(path,x.value,y.value)
                    elif kind=='shelf_folder':
                        if not self.tasks.open_folder(path):self.shelf_message='Desktop task busy'
                    elif kind=='shelf_remove':
                        if self.shelf.remove(index):
                            self.shelf_page=min(self.shelf_page,self.shelf.pages()-1);self.shelf_message='Reference removed (original file kept)'
                            self.add_notice('Shelf updated','Reference removed')
                        else:self.shelf_message=self.shelf.error
                return 1
            if kind=='day': self.selected_day=dash.week(self.today)[value][1]; gtk.gtk_widget_queue_draw(self.w); return 1
            if kind in ('output','volume_down','volume_up','mute'):
                sink=self.system.next_sink() if kind=='output' else self.system.current()
                if sink: self.system_client.send(kind,sink.name)
                return 1
            if kind=='media':
                flags_valid=self.system.track_key==track_key(self.track)
                if value=='ShuffleToggle' and (not flags_valid or self.system.shuffle is None): return 1
                if value=='RepeatCycle' and (not flags_valid or self.system.repeat is None): return 1
                self.client.send(self.track,value); return 1
            if kind=='seek':
                if self.track.get('length'): self.client.send(self.track,('SeekFraction',value))
                return 1
            if kind=='close':
                self.pinned=False; self.suppress=True; self.change(False); return 1
        if self.pinned:
            self.pinned=False; self.suppress=True; self.change(False)
        else:
            self.pinned=True; self.change(True)
        trace('PIN',self.pinned); return 1
    def add_notice(self,title,detail):
        if title=='Power connected' and not self.transition.reduced:
            self.bolt=Tween()
            self.bolt.retarget(1.,time.monotonic(),.85)
        self.notice=self.history.add(title,detail);self.notice_page=0;self.tasks.notify(self.notice)
        self.notice_until=time.monotonic()+self.transition.banner_time
        if not self.expanded:
            self.transition.banner_until=max(self.transition.banner_until,self.notice_until)
            self.wake()
        trace('NOTICE',title)
    def drag_enter(self):
        self.suppress=False;self.tab='shelf';self.change(True)
        trace('SHELF_DRAG_ENTER')
    def drag_leave(self):
        self.left=time.monotonic()
    def receive_files(self,uris,x,y):
        n,message,ok=self.shelf.add(uris);self.shelf_message=message
        self.tab='shelf';self.change(True)
        if n:
            self.shelf_page=self.shelf.pages()-1;self.add_notice('Shelf updated',message)
        trace('SHELF_DROP',n,ok)
        return ok
    def drop_old_art(self):
        if self.previous_pix:
            go.g_object_unref(self.previous_pix)
            self.previous_pix=None
            if not self.pix:self.art_accent=DEFAULT_ACCENT

    def read_cover(self,data):
        # Request a display-sized image during decoding. JPEG loaders can
        # downsample early, avoiding a full-resolution allocation and copy.
        limit=max(204,102*gtk.gtk_widget_get_scale_factor(self.w))
        def dimensions(w,h):
            ratio=limit/max(w,h)
            return max(1,round(w*ratio)),max(1,round(h*ratio))
        @C.CFUNCTYPE(None,P,I,I,P)
        def prepared(loader,w,h,_):
            if max(w,h)>limit:px.gdk_pixbuf_loader_set_size(loader,*dimensions(w,h))
        loader=px.gdk_pixbuf_loader_new()
        if not loader:return None
        try:
            go.g_signal_connect_data(loader,b'size-prepared',C.cast(prepared,P),None,None,0)
            ok=px.gdk_pixbuf_loader_write(loader,C.c_char_p(data),len(data),None)
            closed=px.gdk_pixbuf_loader_close(loader,None)
            if not ok or not closed:return None
            pix=px.gdk_pixbuf_loader_get_pixbuf(loader)
            if not pix:return None
            w,h=px.gdk_pixbuf_get_width(pix),px.gdk_pixbuf_get_height(pix)
            if min(w,h)<1:return None
            if max(w,h)>limit:return px.gdk_pixbuf_scale_simple(pix,*dimensions(w,h),2)
            return go.g_object_ref(pix)
        finally:
            go.g_object_unref(loader)

    def decode(self,key,data):
        # A retry can deliver new bytes for exactly the same URL. The client
        # reuses each immutable response, so this check is constant time.
        if key==self.art_key and data is self.art_data:return
        same_url=self.art_key and key[0]==self.art_key[0]
        self.art_key,self.art_data=key,data
        pix=self.read_cover(data) if data else None
        if data and not pix:
            reject=getattr(self.client,'reject_art',None)
            if reject:reject(key[0],data)
        if same_url and self.pix and not pix:return
        animate=bool(key[0] and self.settings['art_motion'] and not self.transition.reduced)
        if self.pix:
            self.drop_old_art()
            self.previous_pix,self.pix=self.pix,None
            # Do not let a slow request or repeated failures keep showing
            # an unrelated album. A quick response can still crossfade.
            self.art_wait=time.monotonic()+.20
        if not animate:self.drop_old_art()
        self.art_fade.reset(1.)
        if not pix:
            if not self.previous_pix:self.art_accent=DEFAULT_ACCENT
            return
        self.pix=pix
        self.art_revision+=1
        if animate:
            self.art_fade.reset()
            self.art_fade.retarget(1.,time.monotonic(),.20*self.transition.speed)
        aw,ah=px.gdk_pixbuf_get_width(pix),px.gdk_pixbuf_get_height(pix)
        stride=px.gdk_pixbuf_get_rowstride(pix); channels=px.gdk_pixbuf_get_n_channels(pix)
        ptr=px.gdk_pixbuf_get_pixels(pix)
        self.art_accent=DEFAULT_ACCENT
        if ptr and stride>=aw*channels and channels in (3,4):
            # Last pixbuf row is not guaranteed to include its padding.
            raw=C.string_at(ptr,(ah-1)*stride+aw*channels)
            self.art_accent=artwork_accent(raw,aw,ah,stride,channels)
        trace("ARTWORK_READY",aw,ah)
    def tick(self,*_):
        if self.closed: return 0
        try:
            now=time.monotonic()
            if self.focus.tick(now):
                if self.focus.enabled:self.add_notice(self.focus.phase,f'{self.focus.minutes} min • {self.focus.rounds} completed')
                else:self.add_notice('Timer complete',f'{self.focus.minutes} min session finished')
            self.song_in.sample(now)
            self.bolt.sample(now)
            if self.flash_until and now>=self.flash_until:
                self.flash_until=0
                gtk.gtk_widget_queue_draw(self.w)
            self.hidden=bool(self.observer and self.observer.hidden)
            self.activity.monitor=self.tab=='monitor' and self.expanded and not self.hidden
            self.tab_in.sample(now)
            self.art_fade.sample(now)
            if self.previous_pix and ((self.pix and not self.art_fade.duration) or (not self.pix and now>=self.art_wait)):
                self.drop_old_art()
            for tween in self.switches.values():
                if tween.duration:tween.sample(now)
            if self.args.smoke and now-self.start>self.args.smoke: gtk.gtk_widget_destroy(self.w); return 0
            if not self.args.no_hover and self.settings['hover']:
                if self.inside and not self.expanded and not self.suppress and now-self.entered>=self.hover_delay: self.change(True)
            if not self.args.no_hover:
                if not self.inside and self.expanded and not self.pinned and not (self.dnd.hover or self.dnd.pending or self.dnd.dragging) and now-self.left>=self.close_delay: self.change(False)
            if now>=self.next_system:
                self.today=date.today(); self.next_system=now+1
            self.client.visible = self.spectrum_visible()
            old_online,old_audio=self.online,self.audio
            previous=track_key(self.track)
            (self.track,self.bands,self.audio,self.online),(url,data)=self.client.read()
            lyrics_enabled=self.settings['lyrics_open'] and not self.hidden
            show=lyrics_enabled and self.expanded and self.tab=='home'
            prefetch=lyrics_enabled and not self.expanded and self.track.get('status')=='Playing'
            if show or prefetch or self.lyrics.active or self.lyrics.remote:
                self.lyrics.update(self.track,show,now,self.transition.reduced,self.transition.speed,
                                   prefetch=prefetch)
            self.system=self.system_client.read(self.track); self.battery=self.system.battery
            if previous and track_key(self.track)!=previous and self.track and not self.transition.reduced and self.settings['art_motion']:
                self.song_in=Tween()
                self.song_in.retarget(1.,now,.26*self.transition.speed)
            for title,detail in self.system_notices.observe(self.system):
                key='charger' if title.startswith('Power') else 'low_battery' if title=='Low battery' else 'bluetooth'
                if self.settings[key]:self.add_notice(title,detail)
            if self.hud and now>=self.hud[2]:self.hud=None
            while self.bluetooth.events:
                self.add_notice(*self.bluetooth.events.popleft())
            for title,value in self.changes.observe(self.system,self.activity.light,self.settings,not self.bluetooth.token):
                if isinstance(value,int):self.hud=(title,value,now+1.45)
                else:self.add_notice(title,value)
            hardware=self.activity.hardware.next_event(self.settings)
            if hardware:self.hud=(*hardware,now+1.45)
            self.hud_motion.update(self.hud,now,self.transition.speed,self.transition.reduced)
            if getattr(self.tasks,'update_status',None):
                self.update_status=self.tasks.update_status
                self.tasks.update_status=''
            try:
                message=self.tasks.results.get_nowait();self.history.add('Desktop task',message);self.shelf_message=message
            except queue.Empty:pass
            self.inbox.songs.update(getattr(self.client,'spotify',()),now,self.inbox.accept)
            if self.filtered_songs!=self.inbox.songs.filtered:
                self.filtered_songs=self.inbox.songs.filtered
                trace("MEDIA_DUPLICATE_FILTERED")
            self.app_tick(now)
            if self.notice and self.notice.app and not self.expanded and now<self.notice_until:
                self.transition.banner_until=self.notice_until
            if self.notice and now>=self.notice_until and (self.expanded or self.transition.banner.value<=.005):self.notice=None
            if old_online!=self.online: trace("BRIDGE_ONLINE",self.online)
            if old_audio!=self.audio: trace("AUDIO_STATE",self.audio)
            dt=now-self.last_frame; self.last_frame=now
            live=self.audio=='live' and self.track.get('status')=='Playing'
            self.motion.advance([min(1.,v*SENSITIVITY[self.settings['sensitivity']]) for v in self.bands] if live else [0.0]*16,dt)
            self.transition.observe(self.track,now,blocked=bool(self.notice or self.hud))
            if self.hud and not self.expanded and not self.transition.strip.value:
                self.transition.banner_until=max(self.transition.banner_until,self.hud[2])
                self.hud_width=True
            self.geometry=self.transition.frame(now)
            if not self.hud and (self.geometry[1]==0 or self.transition.song_until>now):
                self.hud_width=False
            self.update_logo(now)
            # Keep the outgoing cover until the idle clock takes over, even
            # when the player vanishes with its metadata in a single update.
            if self.expanded or not self.logo_idle or self.idle_blend.value==1:
                wanted=(self.track.get('art') or '') if self.settings['artwork'] else ''
                self.decode((wanted,url if url==wanted else None),data if url==wanted else b'')
            self.update_title(now)
            self.update_compact_scroll(now)
            self.update_input_region()
            if self.last_transition and not self.transition.moving and self.transition.fold_at is None:
                self.last_transition=False
                if not self.expanded: self.tab='home'
                trace('MORPH_END',self.expanded)
            if self.hidden and self.last_painted_state and self.last_painted_state[0]:return 1
            if self.geometry!=self.last_geometry or self.paint_state()!=self.last_painted_state:
                gtk.gtk_widget_queue_draw(self.w)
            elif self.painted_phase!=self.logo.phase and (self.logo_idle or self.logo_preview):
                if self.logo_preview:self.redraw_area(600,332,110,20,20)
                else:self.redraw_area(260,22,5,20,20)
            elif not self.hidden:
                self.redraw_media()
            return 1
        except Exception as exc:
            self.failed=True; trace('TICK_ERROR',repr(exc)); gtk.gtk_widget_destroy(self.w); return 0
    def redraw_media(self):
        # GTK merges dirty rectangles. A moving title must not starve the
        # spectrum or force conversion of the entire cover and dashboard.
        p,b,width,_=self.geometry
        if p==1 and self.tab in ('home','audio'):
            if self.lyrics.active and self.lyrics.sheet and self.lyrics.slide!=self.lyric_painted:
                self.redraw_area(width,377,65,204,116)
            if self.scroll_x!=getattr(self,'painted_scroll',0.):
                self.redraw_area(width,dash.MEDIA_X,51,dash.MEDIA_W,22)
            if round(self.progress()*dash.MEDIA_W,1)!=self.painted_progress:
                self.redraw_area(width,*dash.PROGRESS)
        if p==0 and b==0 and self.compact_scroll!=self.painted_compact_scroll:
            self.redraw_area(width,51,7,157,18)
        if not self.bars_visible():return
        if not any(abs(a-b)>=.003 for a,b in zip(self.motion.values,self.last_painted_bands)):return
        if p==0:self.redraw_area(width,width-50,7,28,16)
        elif p==1:self.redraw_area(width,dash.MEDIA_X-2,92,dash.MEDIA_W+4,19)
        else:gtk.gtk_widget_queue_draw(self.w)

    def redraw_area(self,width,x,y,w,h):
        left=(gtk.gtk_widget_get_allocated_width(self.w)-width*self.zoom)/2
        gtk.gtk_widget_queue_draw_area(self.w,int(left+x*self.zoom)-1,int(y*self.zoom)-1,
                                       round(w*self.zoom)+3,round(h*self.zoom)+3)
    def update_logo(self,now):
        p,b,_,_=self.geometry
        cfg=self.settings
        self.logo_idle=eligible(cfg,self.track,self.focus.badge)
        if self.transition.reduced:
            if self.idle_blend.duration or self.idle_blend.value!=self.logo_idle:
                self.idle_blend.reset(self.logo_idle)
        else:
            duration=(.38 if self.logo_idle else .44)*self.transition.speed
            self.idle_blend.retarget(float(self.logo_idle),now,duration)
        if self.transition.playing:
            self.last_media=track_key(self.track)
        elif self.idle_blend.value==1:
            self.last_media=()
        self.logo_preview=(p==1 and self.tab=='settings' and self.page=='Idle')
        free=(self.logo_idle and self.idle_blend.value==1 and p==0 and b==0 and not self.expanded and
              not self.transition.strip.value and not self.notice and not self.hud)
        self.logo.update(now,not self.hidden and (free or self.logo_preview),
                         cfg['idle_style'],cfg['idle_hold'],self.transition.speed,self.transition.reduced)

    def update_title(self,now):
        key=self.track.get("title")
        if key!=getattr(self,'title_key',None):
            self.title_key=key
            self.scroll_x=0.
            self.title_width=0
            self.title_start=None
        # Keep the last readable position until the dashboard has faded away.
        if .32<self.geometry[0]<1 and self.title_start is not None:
            self.scrolling=False
            return
        enabled=(not self.hidden and self.geometry[0]==1 and self.tab in ('home','audio')
                 and self.settings['scroll_titles'] and not self.transition.reduced)
        if not enabled or self.title_width<=dash.MEDIA_W:
            self.title_start=None
            self.scroll_x,self.scrolling=0.,False
            return
        if self.title_start is None:
            self.title_start=now
        speed={'Slow':20.,'Normal':32.,'Fast':48.}[self.settings['scroll_speed']]
        self.scroll_x,self.scrolling=title_offset(now-self.title_start,self.title_width-dash.MEDIA_W,speed)

    def compact_marquee(self):
        return (self.settings['scroll_titles'] and self.settings['compact_scroll'] and not self.transition.reduced
                and not self.settings['compact_clock'] and not (self.settings['compact_timer'] and self.focus.badge)
                and (self.settings['always_title'] or getattr(self.args,'always_title',False)))

    def update_compact_scroll(self,now):
        p,b,*_=self.geometry
        title=self.track.get('title')
        if title!=getattr(self,'compact_key',None):
            self.compact_key=title
            self.compact_start=None
            self.compact_scroll=0.
        if self.hidden or not self.compact_marquee() or self.compact_width<=157:
            self.compact_start=None
            self.compact_scroll=0.
            return
        if (p or b or self.transition.strip.value or self.hud_motion.item or
                self.idle_blend.value or not self.transition.playing):
            # Freeze while the text fades out. Restart at the beginning once hidden.
            if p>=.55 or b==1 or self.idle_blend.value==1 or self.transition.strip.value==1:
                self.compact_scroll=0.
                self.compact_start=None
            return
        if self.compact_start is None:self.compact_start=now
        speed={'Slow':20.,'Normal':32.,'Fast':48.}[self.settings['scroll_speed']]
        self.compact_scroll,self.scrolling=title_offset(now-self.compact_start,self.compact_width-157,speed)

    def cover(self,cr,x,y,size):
        # Avoid converting large album pixbufs during spectrum-only redraws.
        x1,y1,x2,y2 = D(),D(),D(),D()
        ca.cairo_clip_extents(cr,C.byref(x1),C.byref(y1),C.byref(x2),C.byref(y2))
        if x1.value>=x+size or x2.value<=x or y1.value>=y+size or y2.value<=y:
            return
        # A pending or failed download still gets a placeholder in compact mode.
        opacity=self.art_fade.value if self.pix and not self.previous_pix else 1.
        fill_round(cr,x,y,size,size,min(10,size/4),(.14,.15,.17,opacity))
        if self.previous_pix:self.paint_art(cr,x,y,size,self.previous_pix,1.)
        if self.pix:self.paint_art(cr,x,y,size,self.pix,self.art_fade.value)
        elif not self.previous_pix:
            text(cr,x+size*.31,y+size*.17,'\u266b',size*.53,size*.7,(.7,.73,.76)); return
    def paint_art(self,cr,x,y,size,pix,alpha):
        pw=px.gdk_pixbuf_get_width(pix); ph=px.gdk_pixbuf_get_height(pix)
        if pw<=0 or ph<=0: return
        scale=max(size/pw,size/ph)
        ca.cairo_save(cr); rounded(cr,x,y,size,size,min(10,size/4)); ca.cairo_clip(cr)
        ca.cairo_translate(cr,x+(size-pw*scale)/2,y+(size-ph*scale)/2); ca.cairo_scale(cr,scale,scale)
        gdk.gdk_cairo_set_source_pixbuf(cr,pix,0,0); ca.cairo_paint_with_alpha(cr,alpha); ca.cairo_restore(cr)
    @property
    def accent(self):
        return ACCENTS.get(self.settings['accent'],ACCENTS['Mint'] if self.art_accent==DEFAULT_ACCENT else self.art_accent)
    def compact_metadata(self):
        if self.logo_idle and self.last_media:
            return self.last_media
        return self.track.get('title'),self.track.get('artist')
    def compact_label(self):
        if self.settings['compact_timer'] and self.focus.badge:
            return ('Ⅱ  ' if self.focus.state=='Paused' else '◷  ')+self.focus.badge
        if self.settings['compact_clock']:
            return datetime.now().strftime('%H:%M')
        if self.settings['always_title'] or getattr(self.args,'always_title',False):
            return self.compact_metadata()[0] or datetime.now().strftime('%H:%M')
        return ''
    def spectrum(self,cr,x,y,w,h,n,alpha=1):
        if not self.settings['visualizer']:return
        live=self.audio=='live' and self.track.get('status')=='Playing'
        c=self.accent if live else (.32,.35,.36)
        step=w/n
        bar=max(1.,min(5.,step*{'Fine':.27,'Classic':.48,'Bold':.73}[self.settings['bars']]))
        cy=y+h/2
        ca.cairo_save(cr)
        ca.cairo_new_path(cr)
        color(cr,*c,alpha)
        ca.cairo_set_line_cap(cr,1)
        # One round-capped stroke for all vertical bars. When a bar is
        # shorter than its width, draw its capsule horizontally instead.
        flat=[]
        values=self.motion.values
        for j in range(n):
            v=values[j] if n==16 else max(values[2*j],values[2*j+1])
            bh=max(2,h*v)
            cx=x+(j+.5)*step
            if bh<bar:
                flat.append((cx,bh))
                continue
            r=(bh-bar)/2
            ca.cairo_move_to(cr,cx,cy-r)
            ca.cairo_line_to(cr,cx,cy+r)
        ca.cairo_set_line_width(cr,bar)
        ca.cairo_stroke(cr)
        for cx,bh in flat:
            r=(bar-bh)/2
            ca.cairo_move_to(cr,cx-r,cy)
            ca.cairo_line_to(cr,cx+r,cy)
            ca.cairo_set_line_width(cr,bh)
            ca.cairo_stroke(cr)
        ca.cairo_restore(cr)
    def progress(self):
        pos=number(self.track.get('position'));length=number(self.track.get('length'))
        return max(0.,min(1.,pos/length)) if pos is not None and length and length>0 else 0.
    def layer_state(self,mode):
        title=self.track.get('title'); artist=self.track.get('artist');status=self.track.get('status')
        if mode=='compact':
            return (self.compact_label(),self.focus.badge,self.settings['compact_clock'],self.accent if self.focus.badge else None)
        if mode=='strip': return self.compact_metadata()
        if mode=='banner': return (self.notice,*self.compact_metadata())
        header=(self.tab,self.battery,self.pinned,bool(self.history.entries),self.audio,status)
        header+=(self.focus.badge,self.accent,self.settings['monitor'],self.hot,bool(self.flash_until))
        if self.tab=='monitor':return header+(self.activity.stats,)
        if self.tab=='settings':header+=(self.update_status,self.inbox.status);header+=(self.observer.status if self.observer else '',)
        if self.tab=='focus':return header+(self.focus.phase,self.focus.rounds,self.focus.minutes,self.focus.label,self.focus.state)
        if self.tab=='settings': return header+(self.page,self.settings.signature(),tuple(t.value for t in self.switches.values()))
        if self.tab=='shelf': return header+(self.shelf.items,self.shelf_page,self.shelf_message,self.shelf.error)
        if self.tab=='notices': return header+(tuple(self.history.entries),self.notice_page,self.settings['muted_apps'],self.inbox.status)
        if self.tab=='home':
            header+=(self.settings['language'],self.lyrics.signature() if self.settings['lyrics_open'] else None)
        return header+(self.settings['time_display'],title,artist,(number(self.track.get('position')) or 0)//1000000,self.track.get('length'),self.online,
                       self.system,self.today,self.selected_day)
    def paint_state(self):
        p,b,*_=self.geometry
        return (self.hidden,self.hud_motion.item,self.hud_motion.alpha.value,self.hud_motion.level.value,
                self.hud_width,self.notice,self.logo_idle,self.logo_preview,self.idle_blend.value,
                datetime.now().strftime('%H:%M') if self.idle_blend.value or self.logo_preview else None,
                self.song_in.value,self.bolt.value,self.layer_state('strip') if self.transition.strip.value else None,
                self.layer_state('compact') if self.idle_blend.value<1 and p<.5 and b<1 else None,
                self.layer_state('banner') if p<.5 and b>0 else None,
                self.layer_state('expanded') if p>.3 else None,
                self.tab_in.value,self.art_fade.value,bool(self.previous_pix),self.art_key,self.art_revision,
                self.accent,self.audio,self.track.get('status'))
    def render_static(self,cr,w,h,mode):
        # Text and buttons in fixed coordinate spaces, separately cached from the morph.
        ca.cairo_set_operator(cr,0); ca.cairo_paint(cr); ca.cairo_set_operator(cr,2)
        title=self.track.get('title') or 'Boring Notch'; artist=self.track.get('artist') or ('Ready' if self.online else 'Audio bridge offline')
        if mode in ('strip','banner'):
            title,artist=self.compact_metadata()
        if mode=='idle-info':
            stamp=datetime.now().strftime('%H:%M')
            if self.settings['idle_font']=='ROG':
                text(cr,0,5,stamp,14,w,(.97,.98,1.),align=1,family=clock_family)
            else:
                text(cr,0,7,stamp,12,w,bold=True,align=1)
        elif mode in ('rog','kali'):
            # Rasterize each vector just once per device scale, in the layer cache.
            path=Path(__file__).with_name('idle-kali.svg')
            if mode=='rog':
                base=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
                path=base/'icons/hicolor/scalable/apps/rog-fearless-eye.svg'
                if not path.is_file():
                    path=Path(__file__).with_name('idle-wave.svg')
            pix=px.gdk_pixbuf_new_from_file_at_scale(os.fsencode(path),w*3,h*3,1,None)
            if pix:
                ca.cairo_save(cr)
                ca.cairo_scale(cr,1/3,1/3)
                gdk.gdk_cairo_set_source_pixbuf(cr,pix,0,0)
                ca.cairo_paint(cr)
                ca.cairo_restore(cr)
                go.g_object_unref(pix)
            else:
                text(cr,0,3,mode[0].upper(),11,w,(1,.24,.34) if mode=='rog' else (.3,.8,1),True,1)
        elif mode=='title':
            self.title_width=text(cr,0,0,title,16,w,(.96,.96,.98),True,measure=True)
        elif mode in ('fade-left','fade-right'):
            a,b=(0,w) if mode=='fade-left' else (w,0)
            gradient=ca.cairo_pattern_create_linear(a,0,b,0)
            ca.cairo_pattern_add_color_stop_rgba(gradient,0,.008,.008,.010,1)
            ca.cairo_pattern_add_color_stop_rgba(gradient,1,.008,.008,.010,0)
            ca.cairo_set_source(cr,gradient)
            ca.cairo_paint(cr)
            ca.cairo_pattern_destroy(gradient)
        elif mode=='compact':
            badge=self.settings['compact_timer'] and self.focus.badge
            self.compact_width=text(cr,0,0,self.compact_label(),12,w,self.accent if badge else (1,1,1),
                                    True,1 if badge or self.settings['compact_clock'] else 0,measure=True)
        elif mode=='strip':
            # One compact row. Reserve room for the artist until the sides close in.
            extra=max(0,w-260)
            available=w-103
            used=text(cr,51,7,title,12,available-int(extra*.48),bold=True,measure=True)
            if extra>24 and artist:
                text(cr,51+used,7,'   ·   '+artist,12,available-used,(.69,.70,.75,smooth(24,136,extra)))
        elif mode=='banner':
            if self.notice:
                text(cr,51,4,self.notice.title,11,245,bold=True)
                text(cr,51,17,self.notice.detail,9,245,(.66,.68,.72))
            else:
                text(cr,51,7,title,12,134,bold=True)
                text(cr,190,8,artist,10,104,(.66,.68,.72))
        else:
            self.render_dashboard(cr,title,artist)
    def render_dashboard(self,cr,title,artist):
        white=(.95,.95,.96); muted=(.56,.57,.60); green=(.53,.86,.62)
        # Header: selected home tab, live audio state, actual power status.
        tabs=(('home','home'),('audio','speaker'),('shelf','shelf'),('notices','bell'),('settings','settings'),('focus','timer'))
        for i,(tab,glyph) in enumerate(tabs):
            center=42+i*41
            if self.hot==('tab',tab):fill_round(cr,center-17,7,34,23,11,(*self.accent,.35 if self.flash_until else .12))
            if self.tab==tab:fill_round(cr,center-17,7,34,23,11,(*self.accent,.19))
            icon(cr,glyph,center,18,13,self.accent if self.tab==tab else muted)
        if self.history.entries:fill_round(cr,174,8,4,4,2,green)
        if self.settings['monitor']:
            selected=self.tab=='monitor' or self.hot==('tab','monitor')
            fill_round(cr,273,7,66,23,10,(*self.accent,.19 if selected else .07))
            text(cr,273,11,'System',10,66,self.accent if selected else muted,True,1)
        if self.pinned:fill_round(cr,21,16,4,4,2,self.accent)
        if self.hot==('close',None):fill_round(cr,555,6,25,24,10,(.8,.2,.2,.35))
        live=self.audio=='live' and self.track.get('status')=='Playing'
        if self.focus.badge:text(cr,344,10,self.focus.badge,11,74,self.accent,True)
        elif live and self.spectrum_visible(): text(cr,344,11,'LIVE FFT',9,74,green,True)
        power=self.battery
        text(cr,427,10,('--' if power.percent is None else str(power.percent)+'%'),12,64,white,False,2)
        battery_icon(cr,498,10,power)
        text(cr,553,5,'\u00d7',19,28,muted,False,1)
        if self.tab=='monitor':
            stats=self.activity.stats
            for i,label in enumerate(('CPU','RAM','Download','Upload')):
                x=26+i*139
                fill_round(cr,x,48,130,113,14,(*self.accent,.075))
                text(cr,x,61,label,12,130,muted,True,1)
                text(cr,x,85,str(stats[i]) if stats else '…',24,130,white,True,1)
                text(cr,x,123,'%' if i<2 else 'KiB/s',11,130,self.accent,True,1)
            return
        if self.tab=='focus': self.render_focus(cr,white,muted);return
        if self.tab=='shelf': self.render_shelf(cr,white,muted,green);return
        if self.tab=='notices': self.render_notices(cr,white,muted,green);return
        if self.tab=='settings': self.render_settings(cr,white,muted,green);return
        text(cr,dash.MEDIA_X,72,artist,12,dash.MEDIA_W,muted)
        pos=number(self.track.get('position')); length=number(self.track.get('length'))
        x,y,w,h=dash.PROGRESS
        fill_round(cr,x,y,w,h,2,(.19,.19,.21))
        text(cr,x,126,stamp(pos),10,75,muted)
        remaining='-'+stamp(max(0,length-pos)) if length and pos is not None else '--:--'
        if self.settings['time_display']=='Duration' and length:
            remaining=stamp(length)
        text(cr,x+w-75,126,remaining,10,75,muted,False,2)
        for center,cmd in zip((165,*dash.CONTROLS,350),('ShuffleToggle','Previous','PlayPause','Next','RepeatCycle')):
            if self.hot==('media',cmd):
                fill_round(cr,center-15,143,30,30,15,(*green,.38 if self.flash_until else .17))
        for center,action in zip(dash.CONTROLS,('previous','pause' if self.track.get('status')=='Playing' else 'play','next')):
            icon(cr,action,center,158,19 if action in ('play','pause') else 16,white if self.track else muted)
        flags=self.system.track_key==track_key(self.track) and bool(self.track)
        shuffle=self.system.shuffle if flags else None; repeat=self.system.repeat if flags else None
        dim=(.28,.28,.30)
        icon(cr,'shuffle',165,158,15,green if shuffle is True else white if shuffle is False else dim)
        icon(cr,'repeat',350,158,15,green if repeat in ('Playlist','Track') else white if repeat=='None' else dim)
        if repeat=='Track': text(cr,355,145,'1',8,8,green,True)
        if self.tab=='audio': self.render_audio(cr,white,muted,green); return
        self.lyric_button(cr)
        if self.settings['lyrics_open']:
            self.render_lyrics(cr,white,muted)
            return
        # Date strip is driven by the local calendar file and system date.
        today=self.today; selected_day=self.selected_day or today; agenda=self.system.agenda
        text(cr,dash.CAL_X,51,dash.MONTHS[today.month-1],16,48,white,True)
        text(cr,dash.CAL_X,72,str(today.year),14,48,muted)
        for i,(label,day,selected) in enumerate(dash.week(today)):
            dx=432+i*21
            if day==selected_day: fill_round(cr,dx,46,21,43,8,(.22,.085,.15))
            text(cr,dx,51,label,9,21,white if day==selected_day else muted,False,1)
            if selected: fill_round(cr,dx+1,68,19,19,9.5,(.80,.17,.40))
            text(cr,dx,69,str(day.day),11,21,white if day==selected_day or selected else (.78,.78,.8),selected,1)
            if agenda.on(day): fill_round(cr,dx+9,91,3,3,1.5,green)
        events=agenda.on(selected_day)
        if events:
            for i,event in enumerate(events[:2]):
                yy=103+i*29
                fill_round(cr,382,yy+3,3,20,1.5,(.79,.27,.45))
                text(cr,390,yy,event.title,11,184,white,True)
                text(cr,390,yy+13,event.label(selected_day),10,184,muted)
            if len(events)>2 or agenda.status=='partial': text(cr,382,163,('+'+str(len(events)-2)+' more ' if len(events)>2 else '')+('Partial calendar' if agenda.status=='partial' else ''),9,194,muted)
        else:
            icon(cr,'calendar',478,116,20,muted)
            headline={'missing':'Calendar not connected','invalid':'Cannot read calendar','partial':'No imported events','ready':'No events today' if selected_day==today else 'No events this day'}.get(agenda.status,'Calendar unavailable')
            sub={'missing':'Import a local .ics file','invalid':'Check calendar.ics','partial':'Some events unsupported','ready':'Enjoy your free time!'}.get(agenda.status,'')
            text(cr,382,133,headline,11,194,white,True,1)
            text(cr,382,151,sub,10,194,muted,False,1)
    def lyric_button(self,cr):
        indo=self.settings['language']=='Indonesia'
        active=self.settings['lyrics_open']
        hot=self.hot==('lyrics','toggle')
        label=('Kalender' if indo else 'Calendar') if active else ('Lirik' if indo else 'Lyrics')
        fill_round(cr,26,162,102,19,9,(*self.accent,.25 if hot else .12))
        icon(cr,'calendar' if active else 'lyrics',44,171.5,11,self.accent)
        text(cr,53,165,label,10,66,self.accent,True,1)

    def render_lyrics(self,cr,white,muted):
        panel=self.lyrics
        indo=self.settings['language']=='Indonesia'
        icon(cr,'lyrics',390,53,13,self.accent)
        text(cr,403,45,'Lirik' if indo else 'Lyrics',11,68,white,True)
        status='LRCLIB'
        if panel.synced:status='Sinkron' if indo else 'Synced'
        elif panel.sheet:status='Teks' if indo else 'Text only'
        accent=self.accent if panel.synced else muted
        if panel.pages>1:
            text(cr,442,46,f'{panel.page+1}/{panel.pages}',10,48,muted,False,1)
        hot=self.hot==('lyrics','timing')
        fill_round(cr,493,43,85,20,10,(*accent,.24 if hot or panel.tuning else .12))
        fill_round(cr,501,50,6,6,3,accent)
        text(cr,510,46,status,10,51,accent,True,1)
        if panel.synced:
            up=panel.tuning
            polygon(cr,[(564,55 if up else 51),(572,55 if up else 51),(568,51 if up else 55)],accent)
        if not panel.sheet:
            if not panel.query:
                headline='Putar lagu di Spotify' if indo else 'Play a song on Spotify'
                note='Lirik muncul otomatis' if indo else 'Lyrics will appear automatically'
            elif panel.remote or not panel.source:
                headline='Mencari lirik…' if indo else 'Finding lyrics…'
                note='Mengikuti Spotify' if indo else 'Following Spotify'
            elif panel.source=='instrumental':
                headline='Instrumental'
                note='Lagu ini tanpa lirik' if indo else 'This track has no lyrics'
            elif panel.source=='offline':
                headline='LRCLIB belum tersedia' if indo else 'LRCLIB unavailable'
                note='Akan dicoba lagi otomatis' if indo else 'Will retry automatically'
            else:
                headline='Lirik belum tersedia' if indo else 'No matching lyrics'
                note='Menunggu lagu berikutnya' if indo else 'Waiting for the next track'
            fill_round(cr,382,76,196,94,11,(*self.accent,.055))
            icon(cr,'lyrics',480,97,20,self.accent)
            text(cr,387,116,headline,12,186,white,True,1)
            text(cr,386,137,note,10,188,muted,False,1)
            return
        if panel.synced:
            if not panel.tuning:return
            left,right=('−0,5','+0,5') if indo else ('−0.5','+0.5')
            center=f'{panel.shift/1000:+.1f}' if panel.shift else '0.0'
            center=(center.replace('.',',')+' dtk') if indo else center+' s'
        else:
            left,right='↑','↓'
            center=f'{panel.index+1} / {len(panel.sheet.lines)}'
        for action,x,w,label in ((-1,382,49,left),(0,435,90,center),(1,529,49,right)):
            hot=self.hot==('lyrics',action)
            fill_round(cr,x,156,w,22,9,(*self.accent,.24 if hot else .09))
            text(cr,x,160,label,10 if panel.synced or not action else 12,w,self.accent if action else white,True,1)

    def lyric_mask(self,cr,index,value,scale):
        # Each cue has one wrapped glyph mask. Reuse it as the line moves from
        # preview to active to previous, so glyphs do not reflow mid-scroll.
        slot=('lyric-mask',index%4)
        scale=min(scale,3)
        key=(self.lyrics.revision,index,scale,value)
        old=self.layer_cache.get(slot)
        if old and old[0][0]==key:return old[1],old[0][1]
        layout=pc.pango_cairo_create_layout(cr)
        font=pa.pango_font_description_from_string(b'Sans Bold')
        raw=value.encode('utf-8','replace')
        pa.pango_layout_set_text(layout,raw,len(raw))
        pa.pango_layout_set_width(layout,192*1024)
        pa.pango_layout_set_wrap(layout,2)
        pa.pango_layout_set_alignment(layout,1)
        pa.pango_layout_set_ellipsize(layout,0)
        h=I()
        for size in (12.5,11.5,11.):
            pa.pango_font_description_set_absolute_size(font,size*1024)
            pa.pango_layout_set_font_description(layout,font)
            pa.pango_layout_get_pixel_size(layout,None,C.byref(h))
            if h.value<=49:break
        pa.pango_font_description_free(font)
        ends=[]
        it=pa.pango_layout_get_iter(layout)
        while True:
            bottom=I()
            pa.pango_layout_iter_get_line_yrange(it,None,C.byref(bottom))
            ends.append(round(bottom.value/1024))
            if not pa.pango_layout_iter_next_line(it):break
        pa.pango_layout_iter_free(it)
        surface=ca.cairo_image_surface_create(2,196*scale,max(1,h.value)*scale)
        if not surface or ca.cairo_surface_status(surface):
            if surface:ca.cairo_surface_destroy(surface)
            go.g_object_unref(layout)
            raise RuntimeError('Cannot allocate lyric mask')
        ca.cairo_surface_set_device_scale(surface,scale,scale)
        ctx=ca.cairo_create(surface)
        ca.cairo_move_to(ctx,2,0)
        color(ctx,1,1,1)
        pc.pango_cairo_show_layout(ctx,layout)
        ca.cairo_destroy(ctx)
        go.g_object_unref(layout)
        if old:ca.cairo_surface_destroy(old[1])
        self.layer_cache[slot]=((key,ends),surface)
        return surface,ends

    def paint_lyrics(self,cr,scale,offset,alpha):
        panel=self.lyrics
        height=114 if panel.synced and not panel.tuning else 86
        top=66+offset
        x1,y1,x2,y2=D(),D(),D(),D()
        ca.cairo_clip_extents(cr,C.byref(x1),C.byref(y1),C.byref(x2),C.byref(y2))
        if x2.value<=378 or x1.value>=580 or y2.value<=top or y1.value>=top+height:return
        slide=panel.slide
        ca.cairo_save(cr)
        ca.cairo_rectangle(cr,378,top,202,height)
        ca.cairo_clip(cr)
        ca.cairo_translate(cr,479,top)
        soft=(.59,.60,.64)
        intro=not panel.line(0)
        if intro:
            upcoming,ms=panel.upcoming()
            if not upcoming:
                for i in range(3):fill_round(cr,-11+i*9,height/2-2,4,4,2,(*self.accent,alpha*(.55+i*.20)))
                ca.cairo_restore(cr)
                self.lyric_painted=slide
                return
            label='Berikutnya' if self.settings['language']=='Indonesia' else 'Up next'
            text(cr,-94,3,label+'  ·  '+stamp(ms*1000),10,188,(*soft,alpha),False,1)
            ca.cairo_translate(cr,0,18)
            height-=18
        masks={}
        heights={}
        first,last=(-2,1) if slide>0 else (-1,2) if slide<0 else (-1,1)
        for delta in ([0] if intro else range(first,last+1)):
            value=upcoming if intro else panel.line(delta)
            if not value:continue
            surface,ends=self.lyric_mask(cr,panel.index+delta,value,max(2,scale))
            pages=lyrics_layout.paginate(ends,height)
            if delta==0:
                panel.pages=len(pages)
                panel.page=min(panel.pages-1,panel.page)
            # A long cue takes the whole space. Its neighbors return on the next cue.
            page=panel.page if delta==0 else (-1 if delta<0 else 0)
            start,end=pages[page]
            masks[delta]=(surface,start)
            heights[delta]=end-start
        rows=lyrics_layout.frame(heights,slide,height)
        for delta,(y,zoom,opacity,focus) in rows.items():
            if opacity<=.001:continue
            surface,start=masks[delta]
            tint=(.79,.80,.83) if intro else tuple(mix(a,b,focus) for a,b in zip(soft,self.accent))
            ca.cairo_save(cr)
            ca.cairo_translate(cr,0,y)
            ca.cairo_scale(cr,zoom,zoom)
            ca.cairo_rectangle(cr,-98,0,196,heights[delta])
            ca.cairo_clip(cr)
            color(cr,*tint,alpha*opacity)
            ca.cairo_mask_surface(cr,surface,-98,-start)
            ca.cairo_restore(cr)
        ca.cairo_restore(cr)
        self.lyric_painted=slide

    def render_shelf(self,cr,white,muted,green):
        from pathlib import Path
        text(cr,26,39,'File Shelf',15,125,white,True)
        text(cr,155,42,str(len(self.shelf.items))+' / 64  |  Drop files here',10,415,muted)
        for i,path in enumerate(self.shelf.visible(self.shelf_page)):
            y=65+i*28;fill_round(cr,26,y,550,26,6,(.075,.075,.08))
            icon(cr,'shelf',40,y+13,12,green)
            text(cr,52,y+5,Path(path).name,12,216,white,True)
            text(cr,275,y+7,str(Path(path).parent),10,176,muted)
            text(cr,463,y+6,'Folder',11,72,white,False,1)
            text(cr,541,y+3,'\u00d7',17,34,muted,False,1)
        if not self.shelf.items:
            fill_round(cr,26,65,550,82,11,(.055,.055,.06))
            icon(cr,'shelf',301,90,22,green)
            text(cr,26,108,'Drag files or folders from Dolphin',13,550,white,True,1)
            text(cr,26,126,'References only - originals stay in place',10,550,muted,False,1)
        text(cr,26,158,self.shelf.error or self.shelf_message or 'Drag a row out to another app',10,440,muted)
        text(cr,421,172,f'{self.shelf_page+1}/{self.shelf.pages()}',9,58,muted,False,2)
        for x,w,label,enabled in [(485,35,'<',self.shelf_page>0),(526,50,'>',self.shelf_page+1<self.shelf.pages())]:
            fill_round(cr,x,154,w,26,6,(.10,.10,.11));text(cr,x,159,label,13,w,white if enabled else muted,False,1)
    def notice_icon(self,cr,event,x,y,c):
        key=event.icon
        if key and key not in self.notice_icons:
            if len(self.notice_icons)>=32:
                old=self.notice_icons.pop(next(iter(self.notice_icons)))
                if old:go.g_object_unref(old)
            theme=gtk.gtk_icon_theme_get_default()
            self.notice_icons[key]=gtk.gtk_icon_theme_load_icon(theme,key.encode(),18,0,None)
        pix=self.notice_icons.get(key)
        if pix:self.paint_art(cr,x-9,y-9,18,pix,1.)
        else:icon(cr,'bell',x,y,13,c)

    def render_notices(self,cr,white,muted,green):
        text(cr,26,39,'Activity',15,110,white,True)
        text(cr,143,42,'KDE • '+self.inbox.status+'    |    This session',10,425,muted)
        items=tuple(self.history.entries)[self.notice_page*3:self.notice_page*3+3]
        for i,event in enumerate(items):
            y=65+i*28;fill_round(cr,26,y,550,26,6,(.075,.075,.08))
            self.notice_icon(cr,event,40,y+13,green)
            if event.app:
                muted_app=event.app in self.settings['muted_apps']
                fill_round(cr,509,y+3,63,20,6,(*green,.13))
                text(cr,509,y+6,'Unmute' if muted_app else 'Mute',10,63,green,True,1)
            text(cr,54,y+5,event.title,11,188,white,True);text(cr,246,y+6,event.detail,10,204,muted)
            text(cr,455,y+6,event.when,10,45,muted,False,2)
        if not items:
            icon(cr,'bell',301,87,22,muted);text(cr,26,108,'No recent activity',13,550,white,True,1)
            text(cr,26,126,'Power, audio and Shelf events appear here',10,550,muted,False,1)
        for x,label in [(25,'<'),(75,'>')]:
            fill_round(cr,x,154,45,26,6,(.10,.10,.11));text(cr,x,159,label,13,45,white,False,1)
        text(cr,130,160,f'{self.notice_page+1}/{max(1,(len(self.history.entries)+2)//3)}',10,60,muted)
        fill_round(cr,482,154,93,26,6,(.10,.10,.11));text(cr,482,160,'Clear',11,93,white,False,1)
    def render_focus(self,cr,white,muted):
        timer=self.focus
        accent=self.accent
        fill_round(cr,26,43,225,128,18,(*accent,.09))
        text(cr,32,54,timer.phase.upper()+'  •  '+timer.state.upper(),10,213,accent,True,1)
        text(cr,32,73,timer.label,42,213,white,True,1)
        remaining=timer.left/(timer.minutes*60)
        fill_round(cr,49,144,179,4,2,(.18,.19,.21))
        if remaining:fill_round(cr,49,144,179*remaining,4,2,accent)
        text(cr,274,45,f'Pomodoro  •  {timer.rounds} completed' if timer.enabled else ('Reset to change duration' if timer.badge else 'Session length'),13,293,white,True)
        for i,minutes in enumerate(PRESETS):
            x=273+60*i
            selected=minutes==timer.minutes
            fill_round(cr,x,73,55,30,9,(*accent,.2) if selected else (.08,.08,.09))
            text(cr,x,80,f'{minutes}m',12,55,accent if selected else muted if timer.badge else white,True,1)
        fill_round(cr,273,119,185,37,12,accent)
        label={'Ready':'Start focus','Running':'Pause','Paused':'Resume','Complete':'Start again'}[timer.state]
        text(cr,273,128,label,14,185,(.04,.05,.06),True,1)
        fill_round(cr,470,119,98,37,12,(.105,.105,.12))
        text(cr,470,129,'Reset',12,98,white,True,1)
    def render_settings(self,cr,white,muted,green):
        green=self.accent
        indo=self.settings['language']=='Indonesia'
        def tr(label):return dash.ID.get(label,label) if indo else label
        fill_round(cr,26,34,548,24,11,(.075,.075,.09))
        for i,name in enumerate(dash.NAV):
            x=dash.EDGES[i];width=dash.EDGES[i+1]-x
            selected=self.page==name or (self.page=='Idle' and name=='Appearance') or (self.page=='HUD' and name=='Features') or (self.page=='Apps' and name=='Notifications') or (self.page=='Playback' and name=='Media')
            if selected:fill_round(cr,x+1,35,width-2,22,10,(*green,.20))
            elif self.hot==('page',name):fill_round(cr,x+1,35,width-2,22,10,(1,1,1,.08))
            text(cr,x,39,tr(name),11,width,green if selected else muted,True,1)
        if self.page=='About':
            text(cr,30,66,'Boring Notch Linux   '+DISPLAY_VERSION,15,500,white,True)
            text(cr,30,92,'HUD  •  Pomodoro  •  Monitor sistem  •  Skala tampilan' if indo else 'HUD  •  Pomodoro  •  System monitor  •  Display scaling',12,525,muted)
            for i,label in enumerate(('GitHub','Riwayat versi' if indo else 'Changelog','Cek rilis' if indo else 'Check releases')):
                x=26+183*i
                fill_round(cr,x,120,175,34,9,(*green,.14))
                text(cr,x,129,label+'  ↗',12,175,green,True,1)
            text(cr,28,161,self.update_status or ('Cek rilis melalui GitHub' if indo else 'Check for releases on GitHub'),10,510,muted)
            return
        if self.page in ('Appearance','Idle'):
            fill_round(cr,337,155,133,25,7,(*green,.14))
            text(cr,337,161,tr('Idle' if self.page=='Appearance' else 'Appearance')+'  ›',10,133,green,True,1)
            if self.page=='Idle':
                fill_round(cr,304,93,272,60,8,(.01,.01,.014))
                if self.settings['idle_style']=='Classic':
                    text(cr,304,111,tr('Classic'),12,272,muted,True,1)
        if self.page in ('Features','HUD'):
            fill_round(cr,337,155,133,25,7,(*green,.14))
            text(cr,337,161,tr('HUD' if self.page=='Features' else 'Features')+'  ›',10,133,green,True,1)
        if self.page in ('Notifications','Apps'):
            fill_round(cr,337,155,133,25,7,(*green,.14))
            text(cr,337,161,tr('Apps' if self.page=='Notifications' else 'Notifications')+'  ›',10,133,green,True,1)
            if self.page=='Apps':
                fill_round(cr,304,93,272,28,7,(.085,.085,.09))
                label='Bunyikan semua' if indo else 'Unmute all'
                text(cr,313,100,label+'  ('+str(len(self.settings['muted_apps']))+')',11,255,green)
                text(cr,313,133,'KDE • '+self.inbox.status,11,255,muted)
        if self.page in ('Media','Playback'):
            fill_round(cr,337,155,133,25,7,(*green,.14))
            text(cr,337,161,tr('Playback' if self.page=='Media' else 'Media')+'  ›',10,133,green,True,1)
        for i,(key,label) in enumerate(dash.PAGES[self.page]):
            x=26+(i//3)*278;y=61+(i%3)*32
            fill_round(cr,x,y,272,28,7,(.085,.085,.09))
            if self.hot==('setting',key):fill_round(cr,x,y,272,28,7,(*green,.21 if self.flash_until else .08))
            text(cr,x+9,y+7,tr(label),11,175,white)
            value=self.settings[key]
            if key in CHOICES:
                fill_round(cr,x+185,y+4,80,20,6,(.16,.16,.18));text(cr,x+185,y+7,tr(value)+'  ›',10,80,green,True,1)
            else:
                disabled=key=='autostart' and not self.args.windowed and not managed()
                fraction=0 if disabled else self.switches[key].value
                fill_round(cr,x+232,y+6,31,16,8,transition_color((.25,.25,.27),green,fraction))
                fill_round(cr,x+234+13*fraction,y+8,12,12,6,white if not disabled else muted)
        note=self.settings.error or ('Login setting needs managed service setup' if not self.args.windowed and not managed() else DISPLAY_VERSION+' | '+tr('Local preferences'))
        if self.page=='Playback' and not self.settings.error:
            if self.settings['compact_refresh']=='Adaptive':
                note='Hingga 30 fps saat musik ringkas • Transisi penuh' if indo else 'Up to 30 fps when compact • Full-speed transitions'
            else:
                note='Mengikuti laju layar' if indo else 'Uses display refresh rate'
        if self.page=='Features' and self.observer:note='KWin • '+(self.observer.status or '…')
        text(cr,26,164,note,10,305,muted)
        fill_round(cr,477,155,97,25,7,(.12,.12,.13));text(cr,477,161,tr('Reset defaults'),10,97,white,False,1)
    def render_audio(self,cr,white,muted,green):
        s=self.system; cur=s.current(); nxt=s.next_sink()
        text(cr,382,43,'Audio output',13,194,white,True)
        if not cur:
            text(cr,382,73,'Audio unavailable',11,194,muted); return
        text(cr,382,63,cur.description,12,194,white,True)
        text(cr,382,80,'Bluetooth' if cur.bluetooth else 'System output',10,194,green)
        fill_round(cr,382,96,194,20,5,(.10,.10,.11))
        text(cr,389,99,('Switch: '+nxt.description) if nxt else 'No other output',10,180,white if nxt else muted)
        text(cr,382,122,'Muted' if cur.muted else ('--' if cur.volume is None else str(cur.volume)+'%'),11,194,white,True,1)
        for xx,ww,label in [(382,43,'-'),(431,99,'Unmute' if cur.muted else 'Mute'),(536,40,'+')]:
            fill_round(cr,xx,146,ww,24,7,(.12,.12,.13)); text(cr,xx,151,label,12,ww,white,False,1)
        if s.message: text(cr,382,173,s.message,9,194,muted,False,1)
    def release_cache(self):
        for _,surface in self.layer_cache.values(): ca.cairo_surface_destroy(surface)
        self.layer_cache.clear()
    def paint_layer(self,cr,mode,w,h,scale,key,x,y,alpha):
        if alpha<.005: return
        old=self.layer_cache.get(mode)
        cache_key=(w,h,scale,key)
        if old is None or old[0]!=cache_key:
            if old: ca.cairo_surface_destroy(old[1]); self.layer_cache.pop(mode)
            surface=ca.cairo_image_surface_create(0,w*scale,h*scale)
            if not surface or ca.cairo_surface_status(surface)!=0:
                if surface: ca.cairo_surface_destroy(surface)
                raise RuntimeError('Cannot allocate Cairo layer')
            ca.cairo_surface_set_device_scale(surface,scale,scale)
            cache_cr=ca.cairo_create(surface)
            try:
                self.render_static(cache_cr,w,h,mode)
                if ca.cairo_status(cache_cr)!=0: raise RuntimeError('Cairo cache rendering failed')
            except Exception:
                ca.cairo_surface_destroy(surface); raise
            finally: ca.cairo_destroy(cache_cr)
            self.layer_cache[mode]=(cache_key,surface)
        ca.cairo_set_source_surface(cr,self.layer_cache[mode][1],x,y)
        ca.cairo_paint_with_alpha(cr,alpha)
    def fade_edges(self,cr,scale,x,y,width,offset,total,alpha):
        if total<=width:return
        # Fade each edge only when it hides text, leaving both endpoints readable.
        for mode,pos,amount in (('fade-left',x,offset),('fade-right',x+width-10,total-width-offset)):
            if amount>0:
                self.paint_layer(cr,mode,10,22,scale,None,pos,y,alpha*smooth(0,8,amount))

    def paint_compact(self,cr,scale,offset,alpha):
        if alpha<.005:return
        key=self.layer_state('compact')
        if not key[0]:return
        # Shape the whole line once and move the cached surface under a clip.
        w=2048 if self.compact_marquee() else 157
        ca.cairo_save(cr)
        ca.cairo_rectangle(cr,51,7+offset,157,18)
        ca.cairo_clip(cr)
        self.paint_layer(cr,'compact',w,18,scale,key,51-self.compact_scroll,7+offset,alpha)
        self.fade_edges(cr,scale,51,7+offset,157,self.compact_scroll,self.compact_width,alpha)
        ca.cairo_restore(cr)
        self.painted_compact_scroll=self.compact_scroll

    def paint_logo(self,cr,scale,alpha,music=0.):
        if alpha<.005:return
        # Only the former music icon moves. Cache the clock separately so
        # changing the cut position never re-renders the time or spectrum.
        stamp=datetime.now().strftime('%H:%M')
        key=(stamp,self.settings['idle_font'])
        out=smooth(0,.66,music)
        self.paint_layer(cr,'idle-info',260,30,scale,key,0,-5*out,alpha*(1-out))
        if self.settings['visualizer']:
            for i in range(8):fill_round(cr,212.5+3*i,14,1.5,2,.75,(.32,.35,.36,alpha))
        ca.cairo_save(cr)
        ca.cairo_translate(cr,22,5)
        ca.cairo_rectangle(cr,0,0,20,20)
        ca.cairo_clip(cr)
        phase=self.logo.phase
        edge=mix(-5,25,phase)
        for mode,side in (('rog',1),('kali',-1)):
            if (side==1 and phase==1) or (side==-1 and phase==0):continue
            ca.cairo_save(cr)
            if 0<phase<1:
                x=edge+side*.85
                limit=30 if side>0 else -10
                ca.cairo_move_to(cr,x+4,0)
                ca.cairo_line_to(cr,limit,0)
                ca.cairo_line_to(cr,limit,20)
                ca.cairo_line_to(cr,x-4,20)
                ca.cairo_close_path(cr)
                ca.cairo_clip(cr)
            self.paint_layer(cr,mode,20,20,scale,None,0,0,alpha)
            ca.cairo_restore(cr)
        if 0<phase<1:
            opacity=alpha*smooth(0,.25,phase)*smooth(0,.25,1-phase)
            color(cr,.91,.96,1.,opacity*.86)
            ca.cairo_set_line_width(cr,1.)
            ca.cairo_move_to(cr,edge-4,20)
            ca.cairo_line_to(cr,edge+4,0)
            ca.cairo_stroke(cr)
        ca.cairo_restore(cr)

    def draw_media_region(self,cr,p,width,scale):
        # Both dirty regions are entirely inside the opaque black surface,
        # away from the artwork, rounded corners and all controls.
        if self.hud_motion.item or self.tab_in.value!=1 or not self.bars_visible():
            return False
        if p==0 and width==260 and not self.idle_blend.value:
            x,y,w,h,n=212,9,24,12,8
            bounds=(48,5,240,27)
        elif p==1 and self.tab in ('home','audio'):
            x,y,w,h,n=dash.MEDIA_X,94,dash.MEDIA_W,15,16
            bounds=(144,90,368,114)
        else:return False
        x1,y1,x2,y2=D(),D(),D(),D()
        ca.cairo_clip_extents(cr,C.byref(x1),C.byref(y1),C.byref(x2),C.byref(y2))
        if (x1.value<bounds[0] or y1.value<bounds[1] or
                x2.value>bounds[2] or y2.value>bounds[3]):return False
        color(cr,.008,.008,.010)
        ca.cairo_paint(cr)
        if p==0 and x1.value<208:self.paint_compact(cr,scale,0,1.)
        if x2.value>x:self.spectrum(cr,x,y,w,h,n)
        self.last_painted_bands=self.motion.values[:]
        return True

    def draw(self,widget,cr,_):
        try:
            w=gtk.gtk_widget_get_allocated_width(widget)
            scale=max(1,gtk.gtk_widget_get_scale_factor(widget)); state=self.paint_state()
            p,b,bw,bh=self.geometry
            if w<1: return 1
            x=(w/self.zoom-bw)/2
            ca.cairo_save(cr)
            ca.cairo_set_operator(cr,0); ca.cairo_paint(cr); ca.cairo_set_operator(cr,2)
            if self.hidden:
                ca.cairo_restore(cr)
                self.last_painted_state=state
                self.last_geometry=self.geometry
                return 1
            ca.cairo_scale(cr,self.zoom,self.zoom)
            if self.zoom>1:scale+=1
            ca.cairo_translate(cr,x,0)
            if self.geometry==self.last_geometry and state==self.last_painted_state and self.draw_media_region(cr,p,bw,scale):
                ca.cairo_restore(cr)
                return 1
            shape(cr,bw,bh,self.radius); ca.cairo_clip(cr); color(cr,.008,.008,.010); ca.cairo_paint(cr)
            strip=self.transition.strip.value
            if self.hud_width and not self.notice:b=0.
            panel=1-smooth(.08,.55,p)
            strip_mix=smooth(.02,.35,strip)
            compact_alpha=panel*(1-strip_mix)
            expanded_alpha=smooth(.32,.90,p)
            if panel*strip_mix>.005:
                self.paint_layer(cr,'strip',round(bw),NotchMotion.COMPACT_H,scale,
                                 self.layer_state('strip'),0,0,panel*strip_mix)
            # Exchange content at a fixed width. Stagger the text so even
            # long titles never obscure a still-readable clock.
            idle=self.idle_blend.value
            music=1-idle
            logo_alpha=compact_alpha*idle*(1-b if self.notice else 1.)
            if logo_alpha>.005:
                ca.cairo_save(cr)
                ca.cairo_translate(cr,(bw-260)/2,0)
                self.paint_logo(cr,scale,logo_alpha,music)
                ca.cairo_restore(cr)
            incoming=smooth(.34,1,music)
            if incoming>.005:
                self.paint_compact(cr,scale,5*(1-incoming),compact_alpha*(1-b)*incoming)
            banner_alpha=compact_alpha*b*(1. if self.notice else incoming)
            if banner_alpha>.005:
                self.paint_layer(cr,'banner',352,30,scale,self.layer_state('banner'),0,0,banner_alpha)
            # Reveal the new panel without moving its click targets or redrawing the cached layer.
            if self.tab_in.value<1:
                ca.cairo_save(cr)
                ca.cairo_translate(cr,0,5*(1-self.tab_in.value))
                ca.cairo_push_group(cr)
            if expanded_alpha>.005:
                self.paint_layer(cr,'expanded',dash.WIDTH,dash.HEIGHT,scale,self.layer_state('expanded'),0,-7*(1-p),expanded_alpha)
                if self.tab=='home' and self.settings['lyrics_open'] and self.lyrics.sheet:
                    self.paint_lyrics(cr,scale,-7*(1-p),expanded_alpha)
            if self.logo_preview and self.settings['idle_style']!='Classic':
                ca.cairo_save(cr)
                ca.cairo_translate(cr,310,105)
                self.paint_logo(cr,scale,expanded_alpha)
                ca.cairo_restore(cr)
            if expanded_alpha>.005 and self.tab in ('home','audio'):
                # Cache Pango shaping separately so scrolling never rebuilds the dashboard.
                ca.cairo_save(cr)
                ty=51-7*(1-p)+4*(1-self.song_in.value)
                ca.cairo_rectangle(cr,dash.MEDIA_X,ty,dash.MEDIA_W,22)
                ca.cairo_clip(cr)
                tw=2048 if self.settings['scroll_titles'] and not self.transition.reduced else dash.MEDIA_W
                self.paint_layer(cr,'title',tw,22,scale,self.track.get('title'),
                                 dash.MEDIA_X-self.scroll_x,ty,expanded_alpha*(.15+.85*self.song_in.value))
                self.fade_edges(cr,scale,dash.MEDIA_X,ty,dash.MEDIA_W,self.scroll_x,self.title_width,expanded_alpha)
                ca.cairo_restore(cr)
                self.painted_scroll=self.scroll_x
                gx,gy,gw,gh=dash.PROGRESS; frac=self.progress()
                self.painted_progress=round(frac*gw,1)
                if frac>0: fill_round(cr,gx,gy-7*(1-p),gw*frac,gh,2,(*self.accent,expanded_alpha))
            # Artwork and measured spectrum travel with the surface through both phases.
            music_tab=self.tab in ('home','audio')
            media_alpha=(1-compact_alpha*idle)*(1. if music_tab else panel)
            if media_alpha>.005:
                if media_alpha<1:ca.cairo_push_group(cr)
                u=p if music_tab else 0.
                self.cover(cr,mix(22,dash.ART[0],u),mix(5,dash.ART[1],u),mix(20,dash.ART[2],u))
                sw=mix(24,dash.MEDIA_W,u)
                sx=mix(bw-48,dash.MEDIA_X,u)
                sy=mix(9,94,u)
                sh=mix(12,15,u)
                blend=smooth(.30,.77,u)
                if blend<1: self.spectrum(cr,sx,sy,sw,sh,8,1-blend)
                if blend>0: self.spectrum(cr,sx,sy,sw,sh,16,blend)
                if media_alpha<1:
                    ca.cairo_pop_group_to_source(cr)
                    ca.cairo_paint_with_alpha(cr,media_alpha)
            if self.tab_in.value<1:
                ca.cairo_pop_group_to_source(cr)
                ca.cairo_paint_with_alpha(cr,.55+.45*self.tab_in.value)
                ca.cairo_restore(cr)
            if self.notice and compact_alpha*b>.005:
                alpha=compact_alpha*b
                ca.cairo_push_group(cr)
                charging=self.notice.title=='Power connected'; power_event=self.notice.title.startswith('Power ') or self.notice.title=='Low battery'
                c=(.42,.88,.59) if charging else ((.98,.65,.34) if power_event else (.53,.75,1.))
                fill_round(cr,22,5,20,20,5,(.07,.10,.09))
                if self.notice.app:self.notice_icon(cr,self.notice,32,15,c)
                elif charging:
                    pulse=4*self.bolt.value*(1-self.bolt.value)
                    fill_round(cr,22,5,20,20,5,(*c,.45*pulse))
                    polygon(cr,[(34,6),(27,16),(32,16),(30,24),(38,13),(33,13)],c)
                else: icon(cr,'speaker' if self.notice.title=='Audio output changed' else 'bell',32,15,13,c)
                ca.cairo_pop_group_to_source(cr);ca.cairo_paint_with_alpha(cr,alpha)
            if self.notice and self.notice.app and p==1 and self.tab!='notices' and not self.hud:
                fill_round(cr,272,3,273,29,10,(.065,.07,.085))
                self.notice_icon(cr,self.notice,287,17,self.accent)
                text(cr,302,3,self.notice.title,11,234,self.accent,True)
                text(cr,302,17,self.notice.detail,10,234,(.92,.92,.95))
            if self.hud_motion.item and (p==0 or p==1):
                label,value=self.hud_motion.item
                opacity=self.hud_motion.alpha.value
                if opacity<1:ca.cairo_push_group(cr)
                if p==1:
                    pos=270
                    length=273
                else:
                    pos=14
                    length=bw-28
                fill_round(cr,pos,1,length,28,10,(.035,.038,.045))
                label,status=caption(label,value,self.settings['language']=='Indonesia')
                text(cr,pos+10,7,label,11,114,(1,1,1),True)
                if status:
                    fill_round(cr,pos+length-86,5,78,20,9,(*self.accent,.15))
                    text(cr,pos+length-86,8,status,10,78,self.accent,True,1)
                else:
                    text(cr,pos+length-48,7,str(value)+'%',11,40,self.accent,True,2)
                    offset=116 if len(label)>11 else 87
                    bar=length-offset-52
                    fill_round(cr,pos+offset,13,bar,4,2,(.22,.22,.24))
                    level=self.hud_motion.level.value
                    if level>0:fill_round(cr,pos+offset,13,bar*min(1,level),4,2,self.accent)
                if opacity<1:
                    ca.cairo_pop_group_to_source(cr)
                    ca.cairo_paint_with_alpha(cr,opacity)
            ca.cairo_restore(cr)
            self.painted_phase=self.logo.phase
            self.last_painted_bands=self.motion.values[:]; self.last_painted_state=state; self.last_geometry=self.geometry
            return 1
        except Exception as exc:
            self.failed=True; trace('DRAW_ERROR',repr(exc)); return 0
    def destroy(self,*_):
        if self.closed: return
        self.lyrics.close()
        self.drop_old_art()
        self.inbox.close()
        for pix in self.notice_icons.values():
            if pix:go.g_object_unref(pix)
        self.bluetooth.close()
        self.activity.close()
        if self.observer:self.observer.close()
        self.closed=True; self.client.close(); self.system_client.close(); self.dnd.close();self.tasks.close(); self.release_cache()
        if self.pix: go.g_object_unref(self.pix); self.pix=None
        trace('DESTROY'); gtk.gtk_main_quit()


def main():
    p=argparse.ArgumentParser(); p.add_argument('--windowed',action='store_true',help='ordinary test window, no layer surface'); p.add_argument('--edge',action='store_true',help='allow covering existing panel'); p.add_argument('--margin',type=int,default=0); p.add_argument('--no-hover',action='store_true'); p.add_argument('--smoke',type=float,default=0); p.add_argument('--check',action='store_true'); p.add_argument('--always-title',action='store_true',help='keep compact track title visible')
    p.add_argument('--version',action='version',version=f'Boring Notch Linux {DISPLAY_VERSION}' )
    p.add_argument('--desktop-notifications',action='store_true',help='also send own event notifications to the desktop')
    args=p.parse_args()
    if args.margin<0 or args.smoke<0: p.error('negative margin or smoke timeout')
    if not args.windowed: os.environ['GDK_BACKEND']='wayland'
    try:
        load(args.windowed)
        if not gtk.gtk_init_check(None,None): raise RuntimeError('GTK could not connect to display')
        if not args.windowed and not ls.gtk_layer_is_supported(): raise RuntimeError('Layer Shell not supported on this display')
        if args.check: trace('PREFLIGHT_OK'); return 0
        lock_fd=None
        if not args.windowed:
            runtime=os.environ.get('XDG_RUNTIME_DIR')
            if not runtime: raise RuntimeError('XDG_RUNTIME_DIR is missing')
            lock_fd=os.open(os.path.join(runtime,'boring-notch-standalone.lock'),os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            try:fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:os.close(lock_fd);trace('ALREADY_RUNNING');return 1
        app=Notch(args)
        # Signals are handled from the GTK main-loop timer to keep teardown on GUI thread.
        stopping=[False]
        def handle(*_): stopping[0]=True
        for s in (signal.SIGINT,signal.SIGTERM): signal.signal(s,handle)
        def check_stop(_):
            if app.closed: return 0
            if stopping[0]: gtk.gtk_widget_destroy(app.w); return 0
            return 1
        cb=C.CFUNCTYPE(I,P)(check_stop); app.callbacks.append(cb); gl.g_timeout_add(100,C.cast(cb,P),None)
        gtk.gtk_main(); app.client.close(); code=int(app.failed); trace('PROCESS_EXIT',code)
        if lock_fd is not None:os.close(lock_fd)
        return code
    except (OSError,RuntimeError,AttributeError) as exc:
        trace('START_ERROR',str(exc)); return 1
if __name__=='__main__': sys.exit(main())
