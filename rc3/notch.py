#!/usr/bin/env python3
"""Standalone GTK3 layer surface. Stable C ABI via ctypes; no build/typelibs needed."""
import argparse, ctypes as C, ctypes.util, fcntl, os, queue, signal, sys, time
import json
from pathlib import Path
from datetime import datetime, date
import dashboard as dash
from palette import DEFAULT as DEFAULT_ACCENT, artwork_accent
from shelf import Shelf, PAGE_SIZE
from notices import History, SystemNotices, DesktopTasks
import dnd
from settings import Settings, SENSITIVITY, managed, ACCENTS, CHOICES, seconds
from motion import Tween
from focus import Focus, PRESETS
from palette import transition_color
from media import Client, stamp, number
from system_state import SystemClient, SystemState, key as track_key
from motion import SpectrumMotion, NotchMotion, mix, smooth, input_rows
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

def load(windowed):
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
    (gtk,'gtk_widget_input_shape_combine_region',None,P,P),
    (ca,'cairo_region_create_rectangles',P,C.POINTER(RegionRect),I),
    (ca,'cairo_region_status',I,P),(ca,'cairo_region_destroy',None,P),
    (ca,'cairo_paint_with_alpha',None,P,D),
    (gtk,'gtk_widget_add_tick_callback',C.c_uint,P,P,P,P),
    (gtk,'gtk_widget_destroy',None,P),(gtk,'gtk_main',None),(gtk,'gtk_main_quit',None),
    (gdk,'gdk_screen_get_rgba_visual',P,P),(gdk,'gdk_event_get_coords',I,P,C.POINTER(D),C.POINTER(D)),
    (gdk,'gdk_event_get_button',I,P,C.POINTER(C.c_uint)),(gdk,'gdk_cairo_set_source_pixbuf',None,P,P,D,D),
    (go,'g_signal_connect_data',C.c_ulong,P,S,P,P,P,I),(go,'g_object_ref',P,P),(go,'g_object_unref',None,P),
    (gl,'g_timeout_add',C.c_uint,C.c_uint,P,P),
    (ca,'cairo_image_surface_create',P,I,I,I),(ca,'cairo_surface_status',I,P),
    (ca,'cairo_surface_set_device_scale',None,P,D,D),(ca,'cairo_surface_destroy',None,P),
    (ca,'cairo_create',P,P),(ca,'cairo_destroy',None,P),
    (ca,'cairo_set_source_surface',None,P,P,D,D),(ca,'cairo_status',I,P),
    (px,'gdk_pixbuf_loader_new',P),(px,'gdk_pixbuf_loader_write',I,P,P,C.c_size_t,P),
    (px,'gdk_pixbuf_loader_close',I,P,P),(px,'gdk_pixbuf_loader_get_pixbuf',P,P),
    (px,'gdk_pixbuf_get_width',I,P),(px,'gdk_pixbuf_get_height',I,P),(px,'gdk_pixbuf_scale_simple',P,P,I,I,I),
    (px,'gdk_pixbuf_get_pixels',P,P),(px,'gdk_pixbuf_get_rowstride',I,P),(px,'gdk_pixbuf_get_n_channels',I,P),
    (pc,'pango_cairo_create_layout',P,P),(pc,'pango_cairo_show_layout',None,P,P),
    (pa,'pango_layout_get_pixel_size',None,P,C.POINTER(I),C.POINTER(I)),
    (pa,'pango_layout_set_alignment',None,P,I),(pa,'pango_layout_set_text',None,P,S,I),(pa,'pango_layout_set_width',None,P,I),
    (pa,'pango_layout_set_single_paragraph_mode',None,P,I),(pa,'pango_layout_set_ellipsize',None,P,I),
    (pa,'pango_layout_set_font_description',None,P,P),(pa,'pango_font_description_from_string',P,S),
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
def shape(cr,w,h):
    wing=min(14,w/10); r=min(20,h*.43)
    ca.cairo_new_path(cr); ca.cairo_move_to(cr,0,0); ca.cairo_line_to(cr,w,0)
    ca.cairo_curve_to(cr,w-wing*.7,0,w-wing,4,w-wing,12)
    ca.cairo_line_to(cr,w-wing,h-r); ca.cairo_curve_to(cr,w-wing,h-2,w-wing-r*.45,h,w-wing-r,h)
    ca.cairo_line_to(cr,wing+r,h); ca.cairo_curve_to(cr,wing+r*.45,h,wing,h-2,wing,h-r)
    ca.cairo_line_to(cr,wing,12); ca.cairo_curve_to(cr,wing,4,wing*.7,0,0,0); ca.cairo_close_path(cr)
def text(cr,x,y,value,size,width,c=(1,1,1),bold=False,align=0,measure=False):
    if width<=0: return
    layout=pc.pango_cairo_create_layout(cr)
    font=pa.pango_font_description_from_string(b'Sans Bold' if bold else b'Sans')
    pa.pango_font_description_set_absolute_size(font,size*1024)
    pa.pango_layout_set_font_description(layout,font); pa.pango_font_description_free(font)
    pa.pango_layout_set_alignment(layout,align); pa.pango_layout_set_single_paragraph_mode(layout,1); pa.pango_layout_set_width(layout,int(width*1024)); pa.pango_layout_set_ellipsize(layout,3)
    raw=str(value or '').encode('utf-8','replace'); pa.pango_layout_set_text(layout,raw,len(raw))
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
    elif name=='calendar':
        fill_round(cr,x-u,y-u*.8,size,size*.86,3,c)
        fill_round(cr,x-u+1.5,y-u*.8+4,size-3,size*.86-5,1,(.008,.008,.010))
        for i in range(3):
            for j in range(2): rect(cr,x-u+4+i*5,y-u*.8+7+j*4,2,2,c)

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
        self.suppress=False; self.entered=0; self.left=0; self.closed=False; self.failed=False; self.pix=None; self.art_key=None
        self.battery=dash.Battery(); self.today=date.today(); self.next_system=0.
        self.system_client=SystemClient(); self.system=SystemState(); self.tab="home"; self.selected_day=None
        self.client.on_control=getattr(self.system_client,"refresh_media",None)
        self.shelf=Shelf();self.history=History();self.system_notices=SystemNotices()
        self.tasks=DesktopTasks(getattr(args,"desktop_notifications",False) or self.settings["desktop_notifications"]);self.shelf_page=0;self.notice_page=0;self.shelf_message=""
        self.notice=None;self.notice_until=0.;self.art_accent=DEFAULT_ACCENT
        self.track={}; self.bands=[0]*16; self.audio='offline'; self.online=False
        self.motion=SpectrumMotion(); self.transition=NotchMotion(); self.transition.reduced=self.settings["reduced_motion"]; self.geometry=self.transition.frame(time.monotonic()); self.last_frame=time.monotonic()
        self.page='General'
        self.focus=Focus()
        self.tab_in=Tween(1.)
        self.switches={k:Tween(float(v)) for k,v in self.settings.values.items() if isinstance(v,bool)}
        self.configure_motion()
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
        self.connect('draw',C.CFUNCTYPE(I,P,P,P),self.draw)
        self.connect('enter-notify-event',C.CFUNCTYPE(I,P,P,P),self.enter)
        self.connect('leave-notify-event',C.CFUNCTYPE(I,P,P,P),self.leave)
        self.connect('button-press-event',C.CFUNCTYPE(I,P,P,P),self.click)
        self.connect('destroy',C.CFUNCTYPE(None,P,P),self.destroy)
        gtk.gtk_widget_add_events(self.w,(1<<8)|(1<<12)|(1<<13))
        gtk.gtk_widget_set_size_request(self.w,NotchMotion.EXPANDED_W,NotchMotion.EXPANDED_H)
        gtk.gtk_window_set_default_size(self.w,NotchMotion.EXPANDED_W,NotchMotion.EXPANDED_H)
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
    def configure_motion(self):
        prefs=self.settings
        self.transition.reduced=prefs['reduced_motion']
        self.transition.speed={'Smooth':1.,'Quick':.68,'Relaxed':1.35}[prefs['speed']]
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
        return self.settings['visualizer'] and (self.geometry[0]<.98 or self.tab in ('home','audio'))
    def needs_frame(self):
        pending_hover=(not self.args.no_hover and self.settings['hover'] and self.inside and not self.expanded and not self.suppress)
        pending_close=(not self.args.no_hover and not self.inside and self.expanded and not self.pinned and not (self.dnd.hover or self.dnd.pending or self.dnd.dragging))
        return bool(self.tab_in.duration or any(t.duration for t in self.switches.values()) or pending_hover or pending_close or self.transition.moving or self.transition.banner.duration or
                    (self.spectrum_visible() and (max(self.motion.values,default=0)>.002 or
                    (self.audio=='live' and self.track.get('status')=='Playing' and max(self.bands,default=0)>.002))))
    def frame_tick(self,*args):
        keep=self.tick(*args)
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
        canvas=max(NotchMotion.EXPANDED_W,gtk.gtk_widget_get_allocated_width(self.w))
        key=(canvas,round(width),round(height))
        if key==self.region_key: return
        rows=list(input_rows(*key))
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
        self.inside=False; self.left=time.monotonic(); self.suppress=False; self.wake(); trace('LEAVE'); return 0
    def click(self,widget,event,_):
        b=C.c_uint(); x=D(); y=D(); gdk.gdk_event_get_button(event,C.byref(b)); gdk.gdk_event_get_coords(event,C.byref(x),C.byref(y))
        if b.value==3: gtk.gtk_widget_destroy(self.w); return 1
        if b.value!=1: return 0
        self.dnd.origin=None
        w=gtk.gtk_widget_get_allocated_width(self.w)
        if self.geometry[0]>=.98:
            kind,value=dash.hit(x.value-(w-dash.WIDTH)/2,y.value,self.tab,self.page)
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
                self.wake()
                self.tasks.enabled=getattr(self.args,'desktop_notifications',False) or self.settings['desktop_notifications']
                trace('SETTING',value,'OK' if ok else 'NOT_SAVED');gtk.gtk_widget_queue_draw(self.w);return 1
            if kind=='shelf_page': self.shelf_page=max(0,min(self.shelf.pages()-1,self.shelf_page+value));return 1
            if kind=='notice_page': self.notice_page=max(0,min(max(0,(len(self.history.entries)-1)//3),self.notice_page+value));return 1
            if kind=='notice_clear': self.history.clear();self.notice_page=0;return 1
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
    def receive_files(self,uris):
        n,message,ok=self.shelf.add(uris);self.shelf_message=message
        self.tab='shelf';self.change(True)
        if n:
            self.shelf_page=self.shelf.pages()-1;self.add_notice('Shelf updated',message)
        trace('SHELF_DROP',n,ok)
        return ok
    def decode(self,key,data):
        if key==self.art_key: return
        self.art_key=key
        if self.pix: go.g_object_unref(self.pix); self.pix=None
        self.art_accent=DEFAULT_ACCENT
        if not data: return
        loader=px.gdk_pixbuf_loader_new()
        if not loader: return
        buf=C.create_string_buffer(data)
        ok=px.gdk_pixbuf_loader_write(loader,C.cast(buf,P),len(data),None)
        closed=px.gdk_pixbuf_loader_close(loader,None)
        if ok and closed:
            pix=px.gdk_pixbuf_loader_get_pixbuf(loader)
            if pix:
                pw,ph=px.gdk_pixbuf_get_width(pix),px.gdk_pixbuf_get_height(pix)
                if pw>0 and ph>0:
                    ratio=min(1, max(204,102*gtk.gtk_widget_get_scale_factor(self.w))/max(pw,ph))
                    self.pix=px.gdk_pixbuf_scale_simple(pix,max(1,round(pw*ratio)),max(1,round(ph*ratio)),2) if ratio<1 else go.g_object_ref(pix)
                    if self.pix:
                        aw,ah=px.gdk_pixbuf_get_width(self.pix),px.gdk_pixbuf_get_height(self.pix)
                        stride=px.gdk_pixbuf_get_rowstride(self.pix); channels=px.gdk_pixbuf_get_n_channels(self.pix)
                        ptr=px.gdk_pixbuf_get_pixels(self.pix)
                        if ptr and aw>0 and ah>0 and stride>=aw*channels and channels in (3,4):
                            # Last pixbuf row is not guaranteed to include its padding.
                            raw=C.string_at(ptr,(ah-1)*stride+aw*channels)
                            self.art_accent=artwork_accent(raw,aw,ah,stride,channels)
                    trace("ARTWORK_READY",pw,ph)
        go.g_object_unref(loader)
    def tick(self,*_):
        if self.closed: return 0
        try:
            now=time.monotonic()
            if self.focus.tick(now):
                self.add_notice('Timer complete',f'{self.focus.minutes} min session finished')
            self.tab_in.sample(now)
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
            (self.track,self.bands,self.audio,self.online),(url,data)=self.client.read()
            self.system=self.system_client.read(self.track); self.battery=self.system.battery
            for title,detail in self.system_notices.observe(self.system):self.add_notice(title,detail)
            try:
                message=self.tasks.results.get_nowait();self.history.add('Desktop task',message);self.shelf_message=message
            except queue.Empty:pass
            if self.notice and now>=self.notice_until and (self.expanded or self.transition.banner.value<=.005):self.notice=None
            if old_online!=self.online: trace("BRIDGE_ONLINE",self.online)
            if old_audio!=self.audio: trace("AUDIO_STATE",self.audio)
            wanted=self.track.get('art') or ''
            self.decode((wanted,url if url==wanted else None),data if url==wanted else b'')
            dt=now-self.last_frame; self.last_frame=now
            live=self.audio=='live' and self.track.get('status')=='Playing'
            self.motion.advance([min(1.,v*SENSITIVITY[self.settings['sensitivity']]) for v in self.bands] if live else [0.0]*16,dt)
            self.transition.observe(self.track,now)
            self.geometry=self.transition.frame(now)
            self.update_input_region()
            if self.last_transition and not self.transition.moving and self.transition.fold_at is None:
                self.last_transition=False
                if not self.expanded: self.tab='home'
                trace('MORPH_END',self.expanded)
            if self.geometry!=self.last_geometry or self.paint_state()!=self.last_painted_state:
                gtk.gtk_widget_queue_draw(self.w)
            elif self.spectrum_visible() and max(abs(a-b) for a,b in zip(self.motion.values,self.last_painted_bands))>=.003:
                # During steady playback only the bars need fresh pixels.
                p,_,width,_ = self.geometry
                left = int((gtk.gtk_widget_get_allocated_width(self.w)-width)/2)
                if p == 0:
                    gtk.gtk_widget_queue_draw_area(self.w,left+int(width)-50,7,28,16)
                elif p == 1:
                    gtk.gtk_widget_queue_draw_area(self.w,left+dash.MEDIA_X-2,92,dash.MEDIA_W+4,19)
                else:
                    gtk.gtk_widget_queue_draw(self.w)
            return 1
        except Exception as exc:
            self.failed=True; trace('TICK_ERROR',repr(exc)); gtk.gtk_widget_destroy(self.w); return 0
    def cover(self,cr,x,y,size):
        # Avoid converting large album pixbufs during spectrum-only redraws.
        x1,y1,x2,y2 = D(),D(),D(),D()
        ca.cairo_clip_extents(cr,C.byref(x1),C.byref(y1),C.byref(x2),C.byref(y2))
        if x1.value>=x+size or x2.value<=x or y1.value>=y+size or y2.value<=y:
            return
        fill_round(cr,x,y,size,size,min(10,size/4),(.14,.15,.17))
        if not self.pix:
            text(cr,x+size*.31,y+size*.17,'\u266b',size*.53,size*.7,(.7,.73,.76)); return
        pw=px.gdk_pixbuf_get_width(self.pix); ph=px.gdk_pixbuf_get_height(self.pix)
        if pw<=0 or ph<=0: return
        scale=max(size/pw,size/ph)
        ca.cairo_save(cr); rounded(cr,x,y,size,size,min(10,size/4)); ca.cairo_clip(cr)
        ca.cairo_translate(cr,x+(size-pw*scale)/2,y+(size-ph*scale)/2); ca.cairo_scale(cr,scale,scale)
        gdk.gdk_cairo_set_source_pixbuf(cr,self.pix,0,0); ca.cairo_paint(cr); ca.cairo_restore(cr)
    @property
    def accent(self):
        return ACCENTS.get(self.settings['accent'],ACCENTS['Mint'] if self.art_accent==DEFAULT_ACCENT else self.art_accent)
    def compact_label(self):
        if self.settings['compact_timer'] and self.focus.badge:
            return ('Ⅱ  ' if self.focus.state=='Paused' else '◷  ')+self.focus.badge
        if self.settings['compact_clock']:
            return datetime.now().strftime('%H:%M')
        if self.settings['always_title'] or getattr(self.args,'always_title',False):
            return self.track.get('title') or datetime.now().strftime('%H:%M')
        return ''
    def spectrum(self,cr,x,y,w,h,n,alpha=1):
        if not self.settings['visualizer']:return
        live=self.audio=='live' and self.track.get('status')=='Playing'
        c=self.accent if live else (.32,.35,.36)
        step=w/n
        for j in range(n):
            lo=j*16//n; hi=(j+1)*16//n
            v=max(self.motion.values[lo:hi]); bh=max(2,h*v)
            bar=max(1.,min(5.,step*{'Fine':.27,'Classic':.48,'Bold':.73}[self.settings['bars']]))
            fill_round(cr,x+j*step+(step-bar)/2,y+(h-bh)/2,bar,bh,min(bar/2,bh/2),(*c,alpha))
    def progress(self):
        pos=number(self.track.get('position'));length=number(self.track.get('length'))
        return max(0.,min(1.,pos/length)) if pos is not None and length and length>0 else 0.
    def layer_state(self,mode):
        title=self.track.get('title'); artist=self.track.get('artist');status=self.track.get('status')
        if mode=='compact':
            return (self.compact_label(),self.focus.badge)
        if mode=='strip': return (title,artist)
        if mode=='banner': return (self.notice,title,artist)
        header=(self.tab,self.battery,self.pinned,bool(self.history.entries),self.audio,status)
        header+=(self.focus.badge,self.accent)
        if self.tab=='focus':return header+(self.focus.minutes,self.focus.label,self.focus.state)
        if self.tab=='settings': return header+(self.page,self.settings.signature(),tuple(t.value for t in self.switches.values()))
        if self.tab=='shelf': return header+(self.shelf.items,self.shelf_page,self.shelf_message,self.shelf.error)
        if self.tab=='notices': return header+(tuple(self.history.entries),self.notice_page)
        return header+(title,artist,(number(self.track.get('position')) or 0)//1000000,self.track.get('length'),self.online,
                       self.system,self.today,self.selected_day)
    def paint_state(self):
        p,b,*_=self.geometry
        return (self.layer_state('strip') if self.transition.strip.value else None,
                self.layer_state('compact') if p<.5 and b<1 else None,
                self.layer_state('banner') if p<.5 and b>0 else None,
                self.layer_state('expanded') if p>.3 else None,
                self.tab_in.value,self.art_key,self.accent,self.audio,self.track.get('status'),
                round(self.progress()*dash.MEDIA_W,1) if p>.3 and self.tab in ('home','audio') else None)
    def render_static(self,cr,w,h,mode):
        # Text and buttons in fixed coordinate spaces, separately cached from the morph.
        ca.cairo_set_operator(cr,0); ca.cairo_paint(cr); ca.cairo_set_operator(cr,2)
        title=self.track.get('title') or 'Boring Notch'; artist=self.track.get('artist') or ('Ready' if self.online else 'Audio bridge offline')
        if mode=='compact':
            badge=self.settings['compact_timer'] and self.focus.badge
            text(cr,51,7,self.compact_label(),12,w-103,self.accent if badge else (1,1,1),True,1 if badge or self.settings['compact_clock'] else 0)
        elif mode=='strip':
            # One compact row. Reserve room for the artist until the sides close in.
            extra=max(0,w-260)
            available=w-103
            used=text(cr,51,7,title,12,available-int(extra*.48),bold=True,measure=True)
            if extra>24 and self.track.get('artist'):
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
            if self.tab==tab:fill_round(cr,center-17,7,34,23,11,(*self.accent,.19))
            icon(cr,glyph,center,18,13,self.accent if self.tab==tab else muted)
        if self.history.entries:fill_round(cr,174,8,4,4,2,green)
        if self.pinned: text(cr,274,10,'Pinned',10,72,muted)
        live=self.audio=='live' and self.track.get('status')=='Playing'
        if self.focus.badge:text(cr,344,10,self.focus.badge,11,74,self.accent,True)
        elif live and self.spectrum_visible(): text(cr,344,11,'LIVE FFT',9,74,green,True)
        power=self.battery
        text(cr,427,10,('--' if power.percent is None else str(power.percent)+'%'),12,64,white,False,2)
        battery_icon(cr,498,10,power)
        text(cr,553,5,'\u00d7',19,28,muted,False,1)
        if self.tab=='focus': self.render_focus(cr,white,muted);return
        if self.tab=='shelf': self.render_shelf(cr,white,muted,green);return
        if self.tab=='notices': self.render_notices(cr,white,muted,green);return
        if self.tab=='settings': self.render_settings(cr,white,muted,green);return
        text(cr,dash.MEDIA_X,51,title,16,dash.MEDIA_W,white,True)
        text(cr,dash.MEDIA_X,72,artist,12,dash.MEDIA_W,muted)
        pos=number(self.track.get('position')); length=number(self.track.get('length'))
        x,y,w,h=dash.PROGRESS
        fill_round(cr,x,y,w,h,2,(.19,.19,.21))
        text(cr,x,126,stamp(pos),10,75,muted)
        remaining='-'+stamp(max(0,length-pos)) if length and pos is not None else '--:--'
        text(cr,x+w-75,126,remaining,10,75,muted,False,2)
        for center,action in zip(dash.CONTROLS,('previous','pause' if self.track.get('status')=='Playing' else 'play','next')):
            icon(cr,action,center,158,19 if action in ('play','pause') else 16,white if self.track else muted)
        flags=self.system.track_key==track_key(self.track) and bool(self.track)
        shuffle=self.system.shuffle if flags else None; repeat=self.system.repeat if flags else None
        dim=(.28,.28,.30)
        icon(cr,'shuffle',165,158,15,green if shuffle is True else white if shuffle is False else dim)
        icon(cr,'repeat',350,158,15,green if repeat in ('Playlist','Track') else white if repeat=='None' else dim)
        if repeat=='Track': text(cr,355,145,'1',8,8,green,True)
        if self.tab=='audio': self.render_audio(cr,white,muted,green); return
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
    def render_notices(self,cr,white,muted,green):
        text(cr,26,39,'Activity',15,110,white,True)
        text(cr,143,42,'Boring Notch events  |  This session',10,425,muted)
        items=tuple(self.history.entries)[self.notice_page*3:self.notice_page*3+3]
        for i,event in enumerate(items):
            y=65+i*28;fill_round(cr,26,y,550,26,6,(.075,.075,.08))
            icon(cr,'bell',40,y+13,12,green)
            text(cr,54,y+5,event.title,11,188,white,True);text(cr,246,y+6,event.detail,10,266,muted)
            text(cr,523,y+6,event.when,10,45,muted,False,2)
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
        text(cr,32,54,'FOCUS  •  '+timer.state.upper(),10,213,accent,True,1)
        text(cr,32,73,timer.label,42,213,white,True,1)
        remaining=timer.left/(timer.minutes*60)
        fill_round(cr,49,144,179,4,2,(.18,.19,.21))
        if remaining:fill_round(cr,49,144,179*remaining,4,2,accent)
        text(cr,274,45,'Reset to change duration' if timer.badge else 'Session length',13,293,white,True)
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
        text(cr,26,36,'Settings',15,190,white,True)
        green=self.accent
        fill_round(cr,346,34,228,24,11,(.075,.075,.09))
        for i,name in enumerate(dash.PAGES):
            x=346+i*76
            if self.page==name:fill_round(cr,x+1,35,74,22,10,(*green,.20))
            text(cr,x,39,name,11,76,green if self.page==name else muted,True,1)
        for i,(key,label) in enumerate(dash.PAGES[self.page]):
            x=26+(i//3)*278;y=61+(i%3)*32
            fill_round(cr,x,y,272,28,7,(.085,.085,.09))
            text(cr,x+9,y+7,label,11,175,white)
            value=self.settings[key]
            if key in CHOICES:
                fill_round(cr,x+185,y+4,80,20,6,(.16,.16,.18));text(cr,x+185,y+7,value+'  ›',10,80,green,True,1)
            else:
                disabled=key=='autostart' and not self.args.windowed and not managed()
                fraction=0 if disabled else self.switches[key].value
                fill_round(cr,x+232,y+6,31,16,8,transition_color((.25,.25,.27),green,fraction))
                fill_round(cr,x+234+13*fraction,y+8,12,12,6,white if not disabled else muted)
        note=self.settings.error or ('Login setting needs managed service setup' if not self.args.windowed and not managed() else f'{DISPLAY_VERSION} | Local preferences')
        text(cr,26,164,note,10,435,muted)
        fill_round(cr,477,155,97,25,7,(.12,.12,.13));text(cr,477,161,'Reset defaults',10,97,white,False,1)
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
    def draw(self,widget,cr,_):
        try:
            w=gtk.gtk_widget_get_allocated_width(widget)
            scale=max(1,gtk.gtk_widget_get_scale_factor(widget)); state=self.paint_state()
            p,b,bw,bh=self.geometry
            if w<1: return 1
            x=(w-bw)/2
            ca.cairo_save(cr)
            ca.cairo_set_operator(cr,0); ca.cairo_paint(cr); ca.cairo_set_operator(cr,2)
            ca.cairo_translate(cr,x,0)
            shape(cr,bw,bh); ca.cairo_clip(cr); color(cr,.008,.008,.010); ca.cairo_paint(cr)
            strip=self.transition.strip.value
            panel=1-smooth(.08,.55,p)
            strip_mix=smooth(.02,.35,strip)
            compact_alpha=panel*(1-strip_mix)
            expanded_alpha=smooth(.32,.90,p)
            if panel*strip_mix>.005:
                self.paint_layer(cr,'strip',round(bw),NotchMotion.COMPACT_H,scale,
                                 self.layer_state('strip'),0,0,panel*strip_mix)
            self.paint_layer(cr,'compact',260,30,scale,self.layer_state('compact'),0,0,compact_alpha*(1-b))
            self.paint_layer(cr,'banner',352,30,scale,self.layer_state('banner'),0,0,compact_alpha*b)
            # Reveal the new panel without moving its click targets or redrawing the cached layer.
            if self.tab_in.value<1:
                ca.cairo_save(cr)
                ca.cairo_translate(cr,0,5*(1-self.tab_in.value))
                ca.cairo_push_group(cr)
            self.paint_layer(cr,'expanded',dash.WIDTH,dash.HEIGHT,scale,self.layer_state('expanded'),0,-7*(1-p),expanded_alpha)
            if expanded_alpha>.005 and self.tab in ('home','audio'):
                gx,gy,gw,gh=dash.PROGRESS; frac=self.progress()
                if frac>0: fill_round(cr,gx,gy-7*(1-p),gw*frac,gh,2,(*self.accent,expanded_alpha))
            # Artwork and measured spectrum travel with the surface through both phases.
            music_tab=self.tab in ('home','audio')
            if music_tab or panel>.005:
                if not music_tab:ca.cairo_push_group(cr)
                u=p if music_tab else 0.
                self.cover(cr,mix(22,dash.ART[0],u),mix(5,dash.ART[1],u),mix(20,dash.ART[2],u))
                sw=mix(24,dash.MEDIA_W,u)
                sx=mix(bw-48,dash.MEDIA_X,u)
                sy=mix(9,94,u)
                sh=mix(12,15,u)
                blend=smooth(.30,.77,u)
                if blend<1: self.spectrum(cr,sx,sy,sw,sh,8,1-blend)
                if blend>0: self.spectrum(cr,sx,sy,sw,sh,16,blend)
                if not music_tab:
                    ca.cairo_pop_group_to_source(cr)
                    ca.cairo_paint_with_alpha(cr,panel)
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
                if charging:
                    polygon(cr,[(34,6),(27,16),(32,16),(30,24),(38,13),(33,13)],c)
                else: icon(cr,'speaker' if self.notice.title=='Audio output changed' else 'bell',32,15,13,c)
                ca.cairo_pop_group_to_source(cr);ca.cairo_paint_with_alpha(cr,alpha)
            ca.cairo_restore(cr)
            self.last_painted_bands=self.motion.values[:]; self.last_painted_state=state; self.last_geometry=self.geometry
            return 1
        except Exception as exc:
            self.failed=True; trace('DRAW_ERROR',repr(exc)); return 0
    def destroy(self,*_):
        if self.closed: return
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
