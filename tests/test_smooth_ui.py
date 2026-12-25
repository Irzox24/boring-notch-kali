"""Exercise partial repaints on real GTK/Cairo with deterministic playback."""
from pathlib import Path
from unittest.mock import patch
from notices import Notice
fixture=Path(__file__).with_name('test_ui_system.py').read_text()
exec(fixture.split('error=[]')[0].replace('app.pinned=True;app.change(True)',''))
ca=notch.ca
pixels=notch.bind(ca,'cairo_image_surface_get_data',P,P)
flush=notch.bind(ca,'cairo_surface_flush',None,P)
s=gtk.gtk_widget_get_scale_factor(app.w)
surface=ca.cairo_image_surface_create(0,600*s,190*s)
ca.cairo_surface_set_device_scale(surface,s,s)
cr=ca.cairo_create(surface)
track.update(title='Midnight City • Live from the Pacific Coast',length=190000000)
app.settings.values.update(always_title=True,scroll_titles=True)
app.configure_motion()
def render(clip=None):
    ca.cairo_save(cr)
    if clip:
        ca.cairo_rectangle(cr,*clip)
        ca.cairo_clip(cr)
    assert app.draw(app.w,cr,None)
    ca.cairo_restore(cr)
    assert not ca.cairo_status(cr)
    flush(surface)
    return C.string_at(pixels(surface),600*190*s*s*4)
def bars(clip):
    app.motion.values=[0.]*16
    render()
    app.motion.values=[.9,.7,.1,.01,.25,.32,.4,.23,.42,.52,.63,.86,.93,.92,.3,.1]
    with patch.object(app,'cover',side_effect=AssertionError('album redrawn')):
        partial=render(clip)
    full=render()
    assert partial==full, sum(a!=b for a,b in zip(partial,full))
with patch.object(notch,'time') as mock_clock:
    def frame(t):
        mock_clock.monotonic.return_value=app.start+t
        assert app.tick()
    frame(0)
    frame(1)
    first=render()
    assert app.compact_width>157 and app.geometry[2:]==(260,30)
    frame(1.1)
    frame(3.1)
    shifted=render()
    assert app.scrolling and 0<app.compact_scroll<app.compact_width-157
    changes=[(i//4//s%600,i//(4*600*s*s)) for i,(a,b) in enumerate(zip(first,shifted)) if a!=b]
    assert changes and all(221<=x<378 and 7<=y<25 for x,y in changes)
    bars((379,6,31,19))
    assert app.steady_playback()
    app.compact_scroll+=4
    app.motion.values=[.65]*16
    with patch.object(app,'cover',side_effect=AssertionError('unnecessary artwork redraw')):
        both=render((220,6,190,21))
    assert both==render()
    app.inside=True
    assert not app.steady_playback()
    app.inside=False
    app.settings.toggle('compact_refresh')
    assert not app.steady_playback()
    app.settings.toggle('compact_refresh')
    app.settings.toggle('compact_scroll')
    frame(3.15)
    render()
    assert app.compact_scroll==0 and not app.scrolling
    app.settings.toggle('compact_scroll')
    app.settings.toggle('reduced_motion')
    app.configure_motion()
    frame(3.2)
    render()
    assert app.compact_scroll==0 and not app.scrolling and app.compact_width<=157
    app.settings.toggle('reduced_motion')
    app.configure_motion()
    app.notice=Notice('Message','Hidden','12:30','Test',1)
    app.notice_until=app.start+5
    app.hud=('Volume',65,app.start+4.7)
    frame(3.3)
    frame(3.6)
    assert app.hud_motion.alpha.value==1 and not app.bars_visible()
    with patch.object(app,'open_notice',side_effect=AssertionError('clicked through HUD')):
        click(300,15)
        assert app.hud is None and app.notice
        frame(3.7)
        frame(3.8)
        assert 0<app.hud_motion.alpha.value<1
        click(300,15)
        assert not app.expanded
    frame(5.1)
    frame(5.8)
    frame(6.0)
    app.change(True)
    frame(6.8)
    render()
    assert app.geometry[0]==1
    bars((147,91,219,22))
    damage=[]
    app.redraw_area=lambda w,x,y,dx,dy:damage.append((x,y,dx,dy))
    app.scroll_x=5
    track.update(position=420000)
    app.motion.values=[1.]*16
    app.redraw_media()
    assert dash.PROGRESS in damage and len(damage)==3,damage
    assert all(w*h<5000 for x,y,w,h in damage)
    print('PASS: compact marquee bounds, reduced motion, no HUD click-through, matching partial/full spectrum, independent progress, scale',s)
ca.cairo_destroy(cr)
ca.cairo_surface_destroy(surface)
@C.CFUNCTYPE(I,P)
def finish(_):
    gtk.gtk_widget_destroy(app.w)
    return 0
notch.gl.g_timeout_add(1,C.cast(finish,P),None)
gtk.gtk_main()
assert not app.failed
