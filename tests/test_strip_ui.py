"""Exercise the full close and reopen with a real GTK frame clock on Xvfb."""
from pathlib import Path
import subprocess,os
fixture=Path(__file__).with_name('test_ui_system.py').read_text()
exec(fixture.split("# Send actual synthesized")[0])
track.update(title="A moment in the sun",artist="Test artist")
app.transition.speed=1.35
app.settings.toggle('always_title')
original_cover,original_bars=app.cover,app.spectrum
def cover(cr,x,y,size):
    if app.geometry[0]==0:assert (x,y,size)==(22,5,20)
    return original_cover(cr,x,y,size)
def bars(cr,x,y,w,h,n,alpha=1):
    if app.geometry[0]==0:assert (x,y,w,h,n)==(app.geometry[2]-48,9,24,12,8)
    return original_bars(cr,x,y,w,h,n,alpha)
app.cover,app.spectrum=cover,bars
error=[]
def steps():
    assert app.geometry[2:]==(600,190)
    app.change(False)
    yield
    assert app.geometry[2:]==(600,30),app.geometry
    assert 'strip' in app.layer_cache
    if os.getenv("BN_PREVIEWS"):
        subprocess.run(['import','-window','Boring Notch Linux - Standalone',os.environ['BN_PREVIEWS']+'/music-strip.png'],check=True)
    yield
    assert app.geometry[2:]==(600,30)
    yield
    yield
    assert app.geometry[2:]==(260,30),app.geometry
    app.change(True)
    yield
    assert app.geometry[2:]==(600,190)
    app.change(False)
    yield
    app.change(True)
    yield
    assert app.geometry[2:]==(600,190)
    print('PASS: full-width music strip, compact fold and interrupted reopen')
steps=steps()
def run(_):
    try:
        next(steps)
        return 1
    except StopIteration:pass
    except Exception as exc:error.append(exc)
    notch.gtk.gtk_widget_destroy(app.w)
    return 0
cb=C.CFUNCTYPE(notch.I,notch.P)(run)
app.callbacks.append(cb)
notch.gl.g_timeout_add(620,C.cast(cb,notch.P),None)
notch.gtk.gtk_main()
if error:raise error[0]
assert not app.failed
