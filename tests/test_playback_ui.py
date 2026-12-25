"""GTK frame clock with a paused Spotify fixture and no spectrum input."""
from pathlib import Path
fixture=Path(__file__).with_name('test_ui_system.py').read_text()
exec(fixture.split('app.pinned=True')[0])
track.update(service='org.mpris.MediaPlayer2.spotify',status='Paused')
art=('',b'')
app.client.read=lambda: ((track,[0.]*16,'idle',True),art)
app.settings.toggle('always_title')
app.transition.speed=1.35
frames=[]
errors=[]
original=app.update_logo

def observe(now):
    original(now)
    frames.append((app.idle_blend.value,app.geometry[2:]))
app.update_logo=observe

def check_motion(reverse=False):
    values=[v for v,_ in frames]
    assert all(size==(260,30) for _,size in frames),frames
    assert len({v for v in values if 0<v<1})>=5,values
    assert values==sorted(values,reverse=reverse),values
    assert abs(values[-1]-values[0])==1,values
    assert not app.tick_id
    frames.clear()

def steps():
    global art
    yield 250
    track.update(title='New metadata',artist='',art='art')
    yield 450
    assert app.logo_idle and all(v==1 and size==(260,30) for v,size in frames)
    assert not app.tick_id and 'compact' not in app.layer_cache
    frames.clear()
    track.update(status='Playing')
    yield 260
    assert 0<app.idle_blend.value<1 and not app.pix
    art=('art',b'P6\n2 2\n255\n'+bytes([127,210,230])*4)
    track.update(artist='Late artist')
    yield 590
    check_motion(reverse=True)
    assert app.pix and app.compact_label()=='New metadata'
    track.clear()
    yield 250
    assert app.pix and app.compact_label()=='New metadata'
    yield 500
    check_motion()
    assert app.logo_idle and not app.pix and not app.last_media
    track.update(title='Resume',status='Playing')
    yield 280
    assert 0<app.idle_blend.value<1
    before=app.idle_blend.value
    track.update(status='Paused')
    app.tick()
    assert abs(app.idle_blend.value-before)<.15 and app.idle_blend.target==1
    yield 650
    assert app.idle_blend.value==1 and not app.tick_id
    app.settings.toggle('reduced_motion')
    app.configure_motion()
    track.update(status='Playing')
    app.tick()
    assert app.idle_blend.value==0 and not app.idle_blend.duration
    print('PASS: GTK paused startup, late metadata, fixed width, artwork on exit, reversal and reduced motion')

iterator=steps()
def advance(_):
    try:
        delay=next(iterator)
        notch.gl.g_timeout_add(delay,C.cast(cb,notch.P),None)
        return 0
    except StopIteration:pass
    except Exception as exc:errors.append(exc)
    notch.gtk.gtk_widget_destroy(app.w)
    return 0
cb=C.CFUNCTYPE(notch.I,notch.P)(advance)
app.callbacks.append(cb)
advance(None)
notch.gtk.gtk_main()
if errors:raise errors[0]
assert not app.failed
