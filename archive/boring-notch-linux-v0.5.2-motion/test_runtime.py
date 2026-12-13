import ctypes as C, re, subprocess, time, sys
P=C.c_void_p; I=C.c_int
x=C.CDLL('libX11.so.6'); t=C.CDLL('libXtst.so.6'); sh=C.CDLL('libXext.so.6')
class Rect(C.Structure): _fields_=[('x',C.c_short),('y',C.c_short),('w',C.c_ushort),('h',C.c_ushort)]
x.XOpenDisplay.restype=P; x.XOpenDisplay.argtypes=[C.c_char_p]
x.XFlush.argtypes=[P]; x.XCloseDisplay.argtypes=[P]; x.XFree.argtypes=[P]
t.XTestFakeMotionEvent.argtypes=[P,I,I,I,C.c_ulong]; t.XTestFakeButtonEvent.argtypes=[P,C.c_uint,I,C.c_ulong]
sh.XShapeGetRectangles.argtypes=[P,C.c_ulong,I,C.POINTER(I),C.POINTER(I)]; sh.XShapeGetRectangles.restype=C.POINTER(Rect)
d=x.XOpenDisplay(None); assert d
p=subprocess.Popen([sys.executable,'-u','notch.py','--windowed','--smoke','12'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def geometry():
    out=subprocess.check_output(['xwininfo','-name','Boring Notch Linux - Standalone'],stderr=subprocess.DEVNULL,text=True)
    def get(key): return int(re.search(re.escape(key)+r'\s*(-?\d+)',out).group(1))
    wid=int(re.search(r'Window id: (0x[0-9a-f]+)',out).group(1),16)
    return wid,tuple(get(k) for k in ['Absolute upper-left X:','Absolute upper-left Y:','Width:','Height:'])
def bounds(wid):
    n=I(); order=I(); rs=sh.XShapeGetRectangles(d,wid,2,C.byref(n),C.byref(order))
    try:
        assert n.value>0
        return min(r.x for r in rs[:n.value]),max(r.x+r.w for r in rs[:n.value]),max(r.y+r.h for r in rs[:n.value])
    finally: x.XFree(rs)
def move(a,b): t.XTestFakeMotionEvent(d,0,a,b,0); x.XFlush(d)
def click(button): t.XTestFakeButtonEvent(d,button,1,0); t.XTestFakeButtonEvent(d,button,0,0); x.XFlush(d)
try:
    move(700,500)
    for _ in range(40):
        try: wid,geo=geometry();break
        except subprocess.CalledProcessError: time.sleep(.1)
    else: raise RuntimeError('window not created')
    time.sleep(.15); initial=bounds(wid); print('compact input bounds',initial,flush=True); assert initial==(104,336,30),initial
    assert geo[2:]==(440,196),geo
    # Transparent envelope below compact notch must not trigger hover.
    move(geo[0]+220,geo[1]+100); time.sleep(.65); assert bounds(wid)==initial
    move(geo[0]+220,geo[1]+15); time.sleep(.34); mid=bounds(wid); print('intermediate input bounds',mid,flush=True); assert 30<mid[2]<196,mid
    time.sleep(.4); full=bounds(wid); print('expanded input bounds',full,flush=True); assert full==(14,426,196),full
    assert geometry()[1][2:]==(440,196)
    move(700,500); time.sleep(.94); assert bounds(wid)==initial
    move(geo[0]+220,geo[1]+15); time.sleep(.07);click(1);time.sleep(.55); assert bounds(wid)==full
    move(700,500);time.sleep(.8);assert bounds(wid)==full
    move(geo[0]+220,geo[1]+15);time.sleep(.1);click(3)
    log=p.communicate(timeout=5)[0]; print(log,flush=True)
    assert p.returncode==0 and 'PROCESS_EXIT 0' in log and 'DRAW_ERROR' not in log and 'TICK_ERROR' not in log
    assert 'MORPH_END True' in log and 'MORPH_END False' in log and 'PIN True' in log
    print('PASS: actual GTK morph, input region, transparent click-through, pin and normal exit')
finally:
    if p.poll() is None:p.terminate();p.wait(timeout=4)
    x.XCloseDisplay(d)
