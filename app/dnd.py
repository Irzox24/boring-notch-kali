"""GTK3 C ABI drag-and-drop for text/uri-list (copy only)."""
import ctypes as C
from shelf import uri_for

P,I,S,U=C.c_void_p,C.c_int,C.c_char_p,C.c_uint
COPY=2
class Target(C.Structure):
    _fields_=[('target',S),('flags',U),('info',U)]

def bind_api(n):
    gtk,gdk,gl=n.gtk,n.gdk,n.gl
    for spec in [
        (gtk,'gtk_drag_dest_set',None,P,I,C.POINTER(Target),I,I),
        (gtk,'gtk_drag_dest_find_target',P,P,P,P),
        (gtk,'gtk_drag_get_source_widget',P,P),
        (gtk,'gtk_drag_get_data',None,P,P,P,U),
        (gtk,'gtk_drag_finish',None,P,I,I,U),
        (gtk,'gtk_selection_data_get_length',I,P),
        (gtk,'gtk_selection_data_get_uris',C.POINTER(S),P),
        (gtk,'gtk_selection_data_set_uris',I,P,C.POINTER(S)),
        (gl,'g_strfreev',None,C.POINTER(S)),
        (gdk,'gdk_drag_context_get_actions',I,P),
        (gdk,'gdk_drag_status',None,P,I,U),
        (gdk,'gdk_event_get_state',I,P,C.POINTER(U)),
        (gtk,'gtk_drag_check_threshold',I,P,I,I,I,I),
        (gtk,'gtk_target_list_new',P,C.POINTER(Target),U),
        (gtk,'gtk_target_list_unref',None,P),
        (gtk,'gtk_drag_begin_with_coordinates',P,P,P,I,I,P,I,I),
        (gtk,'gtk_drag_set_icon_default',None,P),
    ]:n.bind(*spec)

class FileDrag:
    def __init__(self,app,n):
        self.app=app;self.n=n;self.gtk=n.gtk;self.gdk=n.gdk;self.gl=n.gl
        self.hover=False;self.pending=False;self.origin=None;self.source=None;self.dragging=False
        self.targets=(Target*1)(Target(b'text/uri-list',0,0))
        self.gtk.gtk_drag_dest_set(app.w,0,self.targets,1,COPY)
        self.target_list=self.gtk.gtk_target_list_new(self.targets,1)
        if not self.target_list:raise RuntimeError('Could not create file drag targets')
        for name,typ,cb in [
            ('drag-motion',C.CFUNCTYPE(I,P,P,I,I,U,P),self.motion_in),
            ('drag-leave',C.CFUNCTYPE(None,P,P,U,P),self.leave),
            ('drag-drop',C.CFUNCTYPE(I,P,P,I,I,U,P),self.drop),
            ('drag-data-received',C.CFUNCTYPE(None,P,P,I,I,P,U,U,P),self.received),
            ('motion-notify-event',C.CFUNCTYPE(I,P,P,P),self.motion_out),
            ('button-release-event',C.CFUNCTYPE(I,P,P,P),self.release),
            ('drag-data-get',C.CFUNCTYPE(None,P,P,P,U,U,P),self.data_get),
            ('drag-end',C.CFUNCTYPE(None,P,P,P),self.end),
        ]:app.connect(name,typ,cb)
        # GDK_POINTER_MOTION_MASK | GDK_BUTTON_RELEASE_MASK
        self.gtk.gtk_widget_add_events(app.w,(1<<2)|(1<<9))
    def target(self,widget,ctx):
        if self.gtk.gtk_drag_get_source_widget(ctx)==widget:return None
        if not self.gdk.gdk_drag_context_get_actions(ctx)&COPY:return None
        return self.gtk.gtk_drag_dest_find_target(widget,ctx,None)
    def motion_in(self,widget,ctx,x,y,stamp,_):
        target=self.target(widget,ctx)
        if not target:
            self.gdk.gdk_drag_status(ctx,0,stamp);return 0
        if not self.hover:
            self.hover=True;self.app.drag_enter()
        self.gdk.gdk_drag_status(ctx,COPY,stamp);return 1
    def leave(self,widget,ctx,stamp,_):
        self.hover=False;self.app.drag_leave()
    def drop(self,widget,ctx,x,y,stamp,_):
        target=self.target(widget,ctx)
        if not target:return 0
        self.pending=True
        self.gtk.gtk_drag_get_data(widget,ctx,target,stamp);return 1
    def received(self,widget,ctx,x,y,data,info,stamp,_):
        success=False;uris=None
        try:
            if 0<=self.gtk.gtk_selection_data_get_length(data)<=1024*1024:
                uris=self.gtk.gtk_selection_data_get_uris(data)
            values=[]
            if uris:
                for i in range(256):
                    if not uris[i]:break
                    if len(uris[i])<=16384:values.append(uris[i].decode('utf-8','strict'))
            success=self.app.receive_files(values,x,y)
        except Exception as exc:self.n.trace('SHELF_DROP_ERROR',repr(exc))
        finally:
            if uris:self.gl.g_strfreev(uris)
            self.pending=False;self.hover=False;self.app.drag_leave()
            self.gtk.gtk_drag_finish(ctx,int(success),0,stamp)
    def arm(self,path,x,y):self.origin=(path,int(x),int(y))
    def release(self,*_):self.origin=None;return 0
    def motion_out(self,widget,event,_):
        if not self.origin or self.dragging:return 0
        state=U();self.gdk.gdk_event_get_state(event,C.byref(state))
        if not state.value&(1<<8):self.origin=None;return 0
        x=C.c_double();y=C.c_double();self.gdk.gdk_event_get_coords(event,C.byref(x),C.byref(y))
        path,ox,oy=self.origin
        if not self.gtk.gtk_drag_check_threshold(widget,ox,oy,int(x.value),int(y.value)):return 0
        self.origin=None;self.source=path;self.dragging=True
        ctx=self.gtk.gtk_drag_begin_with_coordinates(widget,self.target_list,COPY,1,event,-1,-1)
        if ctx:self.gtk.gtk_drag_set_icon_default(ctx);self.n.trace('SHELF_DRAG_START')
        else:self.dragging=False;self.source=None
        return 1
    def data_get(self,widget,ctx,data,info,stamp,_):
        if self.source:
            try:
                value=uri_for(self.source).encode('ascii');values=(S*2)(value,None)
                self.gtk.gtk_selection_data_set_uris(data,values)
            except (ValueError,UnicodeError) as exc:self.n.trace('SHELF_EXPORT_ERROR',repr(exc))
    def end(self,*_):
        self.dragging=False;self.source=None;self.origin=None;self.app.drag_leave();self.n.trace('SHELF_DRAG_END')
    def close(self):
        if self.target_list:self.gtk.gtk_target_list_unref(self.target_list);self.target_list=None
