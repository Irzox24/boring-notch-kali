"""X11 test only: exercises GTK/Cairo and mouse lifecycle, not layer shell/KWin."""
import ctypes as C, os, re, subprocess, time, sys
P=C.c_void_p; I=C.c_int
x=C.CDLL('libX11.so.6'); t=C.CDLL('libXtst.so.6')
x.XOpenDisplay.restype=P;x.XOpenDisplay.argtypes=[C.c_char_p]
x.XFlush.argtypes=[P]; x.XCloseDisplay.argtypes=[P]
t.XTestFakeMotionEvent.argtypes=[P,I,I,I,C.c_ulong]; t.XTestFakeButtonEvent.argtypes=[P,C.c_uint,I,C.c_ulong]
d=x.XOpenDisplay(None); assert d
p=subprocess.Popen([sys.executable,'-u','notch.py','--windowed','--smoke','12'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def geometry():
    output=subprocess.check_output(['xwininfo','-name','Boring Notch Linux - Standalone'],stderr=subprocess.DEVNULL,text=True)
    def get(key): return int(re.search(re.escape(key)+r'\s*(-?\d+)',output).group(1))
    return tuple(get(k) for k in ['Absolute upper-left X:','Absolute upper-left Y:','Width:','Height:'])
def move(a,b): t.XTestFakeMotionEvent(d,0,a,b,0);x.XFlush(d)
def click(button):
    t.XTestFakeButtonEvent(d,button,1,0);t.XTestFakeButtonEvent(d,button,0,0);x.XFlush(d)
try:
    for i in range(40):
        try: geo=geometry();break
        except subprocess.CalledProcessError: time.sleep(.1)
    else: raise RuntimeError('window not created')
    print('compact geometry',geo,flush=True); assert geo[2:]==(260,36),geo
    move(700,500);time.sleep(.2);move(geo[0]+100,geo[1]+15);time.sleep(.65)
    geo=geometry();print('expanded geometry',geo,flush=True);assert geo[2:]==(440,196),geo
    move(700,500);time.sleep(.8);geo=geometry();print('collapsed geometry',geo,flush=True);assert geo[2:]==(260,36),geo
    move(geo[0]+100,geo[1]+15);time.sleep(.07);click(1);time.sleep(.4)
    geo=geometry();assert geo[2:]==(440,196),geo
    move(700,500);time.sleep(.8);assert geometry()[2:]==(440,196)
    move(geo[0]+100,geo[1]+15);time.sleep(.1);click(3)
    log=p.communicate(timeout=5)[0]; print(log,flush=True)
    assert p.returncode==0 and 'PROCESS_EXIT 0' in log and 'DRAW_ERROR' not in log and 'TICK_ERROR' not in log
    assert 'EXPANDED' in log and 'COLLAPSED' in log and 'PIN True' in log
finally:
    if p.poll() is None: p.terminate();p.wait(timeout=4)
    x.XCloseDisplay(d)
