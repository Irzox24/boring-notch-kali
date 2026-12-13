"""GTK fixture used by test_dnd_runtime.py; never used in production."""
import ctypes as C,sys
from pathlib import Path
import notch as n
import dnd
n.load(True);assert n.gtk.gtk_init_check(None,None)
gtk=n.gtk;gdk=n.gdk;P=n.P;I=n.I;S=n.S;U=C.c_uint
for spec in [(gtk,'gtk_window_move',None,P,I,I),(gtk,'gtk_drag_source_set',None,P,I,C.POINTER(dnd.Target),I,I)]:n.bind(*spec)
w=gtk.gtk_window_new(0);gtk.gtk_window_set_title(w,b'Boring Notch Drag Fixture');gtk.gtk_window_set_default_size(w,180,130);gtk.gtk_window_move(w,720,320)
targets=(dnd.Target*1)(dnd.Target(b'text/uri-list',0,0))
gtk.gtk_drag_source_set(w,1<<8,targets,1,dnd.COPY)
gtk.gtk_drag_dest_set(w,0,targets,1,dnd.COPY)
callbacks=[]
def connect(name,typ,f):
    cb=typ(f);callbacks.append(cb);n.go.g_signal_connect_data(w,name.encode(),C.cast(cb,P),None,None,0)
def get(widget,ctx,data,info,stamp,_):
    u=Path(sys.argv[1]).as_uri().encode();gtk.gtk_selection_data_set_uris(data,(S*2)(u,None))
def motion(widget,ctx,x,y,stamp,_):
    gdk.gdk_drag_status(ctx,dnd.COPY,stamp);return 1
def drop(widget,ctx,x,y,stamp,_):
    target=gtk.gtk_drag_dest_find_target(widget,ctx,None)
    if not target:return 0
    gtk.gtk_drag_get_data(widget,ctx,target,stamp);return 1
def received(widget,ctx,x,y,data,info,stamp,_):
    u=gtk.gtk_selection_data_get_uris(data)
    if u:
        Path(sys.argv[2]).write_bytes(u[0]);n.gl.g_strfreev(u)
    gtk.gtk_drag_finish(ctx,int(bool(u)),0,stamp)
connect('drag-data-get',C.CFUNCTYPE(None,P,P,P,U,U,P),get)
connect('drag-motion',C.CFUNCTYPE(I,P,P,I,I,U,P),motion)
connect('drag-drop',C.CFUNCTYPE(I,P,P,I,I,U,P),drop)
connect('drag-data-received',C.CFUNCTYPE(None,P,P,I,I,P,U,U,P),received)
gtk.gtk_widget_show_all(w);gtk.gtk_main()
