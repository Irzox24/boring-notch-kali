"""Real X11 GTK drag in/out with XTest pointer events and two separate processes."""
import ctypes as C, json, os,re,subprocess,sys,tempfile,time
from pathlib import Path
P=C.c_void_p;I=C.c_int
x=C.CDLL('libX11.so.6');t=C.CDLL('libXtst.so.6')
x.XOpenDisplay.restype=P;x.XOpenDisplay.argtypes=[C.c_char_p];x.XFlush.argtypes=[P];x.XCloseDisplay.argtypes=[P]
t.XTestFakeMotionEvent.argtypes=[P,I,I,I,C.c_ulong];t.XTestFakeButtonEvent.argtypes=[P,C.c_uint,I,C.c_ulong]
d=x.XOpenDisplay(None);assert d

def move(a,b):t.XTestFakeMotionEvent(d,0,a,b,0);x.XFlush(d);time.sleep(.09)
def button(on):t.XTestFakeButtonEvent(d,1,int(on),0);x.XFlush(d);time.sleep(.15)
def click(a,b):move(a,b);button(True);button(False)
def geometry(name):
    for _ in range(30):
        try:
            out=subprocess.check_output(['xwininfo','-name',name],stderr=subprocess.DEVNULL,text=True)
            return tuple(int(re.search(re.escape(k)+r'\s*(-?\d+)',out).group(1)) for k in ['Absolute upper-left X:','Absolute upper-left Y:','Width:','Height:'])
        except subprocess.CalledProcessError:time.sleep(.1)
    raise RuntimeError('window not found '+name)
def until(fn,seconds=4):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if fn():return True
        time.sleep(.05)
    return bool(fn())
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);file=root/'test report é.txt';file.write_text('original');receipt=root/'receipt';state=root/'boring-notch'/'shelf.json'
    env=dict(os.environ,XDG_STATE_HOME=tmp)
    p=subprocess.Popen([sys.executable,'-u','notch.py','--windowed','--smoke','30'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    peer=subprocess.Popen([sys.executable,'-u','test_drag_peer.py',str(file),str(receipt)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    try:
        nx,ny,nw,nh=geometry('Boring Notch Linux - Standalone');sx,sy,sw,sh=geometry('Boring Notch Drag Fixture');print('windows',nx,ny,nw,nh,sx,sy,sw,sh,flush=True)
        move(sx+70,sy+60);button(True);move(sx+92,sy+70);move(nx+300,ny+15);time.sleep(.7);move(nx+300,ny+100);time.sleep(.3);button(False)
        assert until(state.exists),'drop not stored'
        assert json.loads(state.read_text())==[file.as_uri()]
        # Re-enter Shelf if the drag finished after a collapse, then export first row.
        move(700,250);time.sleep(1);move(nx+300,ny+15);time.sleep(.75);click(nx+124,ny+18)
        move(nx+100,ny+77);button(True);move(nx+130,ny+77);move(sx+70,sy+60);time.sleep(.4);button(False)
        assert until(receipt.exists),'export not received'
        assert receipt.read_text()==file.as_uri(),receipt.read_text()
        assert file.read_text()=='original';assert json.loads(state.read_text())==[file.as_uri()]
        print('PASS: real GTK/X11 drag-in, persistent URI, drag-out COPY, original unchanged',flush=True)
        # Remove reference with real click; ensure original stays.
        move(700,250);time.sleep(1);move(nx+300,ny+15);time.sleep(.75);click(nx+124,ny+18);click(nx+558,ny+77)
        assert until(lambda:json.loads(state.read_text())==[]);assert file.read_text()=='original'
        click(nx+165,ny+18);click(nx+530,ny+166)
        print('PASS: remove reference and Activity clear click',flush=True)
    finally:
        p.terminate();log=p.communicate(timeout=5)[0];print(log,flush=True);peer.terminate();print(peer.communicate(timeout=5)[0],flush=True)
        assert p.returncode==0 and 'SHELF_DROP 1 True' in log and 'SHELF_DRAG_START' in log and 'SHELF_DRAG_END' in log and 'DRAW_ERROR' not in log and 'TICK_ERROR' not in log
x.XCloseDisplay(d)
