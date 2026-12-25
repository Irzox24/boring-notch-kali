import os,subprocess
from pathlib import Path
fixture=Path(__file__).with_name('test_ui_system.py').read_text()
exec(fixture.split("error=[]")[0])
errors=[]
def preview(name):
    if os.getenv('BN_PREVIEWS'):
        subprocess.run(['import','-window','Boring Notch Linux - Standalone',str(Path(os.environ['BN_PREVIEWS'])/(name+'.png'))],check=True)
def steps():
    click(206,18)
    click(400,75)
    click(450,45)
    yield
    assert app.page=='Features'
    preview('features')
    click(55,139)
    assert app.focus.enabled
    click(150,45)
    for z in (1.1,1.25,.85,.9,1.):
        click(50*app.zoom,105*app.zoom)
        yield
        assert app.zoom==z
        assert gtk.gtk_widget_get_allocated_width(app.w)==round(z*600)
        if z==1.25:preview('scale')
    click(300,18)
    app.activity.stats=(23,54,177,79)
    yield
    assert app.tab=='monitor'
    preview('monitor')
    app.observer=SimpleNamespace(hidden=True,close=lambda:None,status='Ready')
    yield
    assert app.hidden and app.region_key[2]==0
    app.observer=None
    yield
    assert not app.hidden and app.region_key[2]==190
    app.change(False)
    yield
    app.hud=('Brightness',72,time.monotonic()+1.5)
    yield
    preview('hud')
    print('PASS: settings language, five GTK sizes, monitor, fullscreen input, HUD')
it=steps()
def advance(_):
    try:
        next(it)
        return 1
    except StopIteration:pass
    except Exception as e:errors.append(e)
    gtk.gtk_widget_destroy(app.w)
    return 0
cb=C.CFUNCTYPE(I,P)(advance)
app.callbacks.append(cb)
notch.gl.g_timeout_add(530,C.cast(cb,P),None)
gtk.gtk_main()
if errors:raise errors[0]
assert not app.failed
