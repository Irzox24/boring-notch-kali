"""GTK automatic lyrics, calendar and Shelf with a simulated text provider."""
from pathlib import Path
import os
import tempfile
import threading
from unittest.mock import patch

import lyrics_text

tmp = tempfile.TemporaryDirectory()
os.environ['XDG_DATA_HOME'] = tmp.name
os.environ['XDG_STATE_HOME'] = tmp.name + '/state'
os.environ['XDG_CONFIG_HOME'] = tmp.name + '/config'
started = threading.Event()
release = threading.Event()
requests = []
errors = []


def lookup(title, artist, duration_seconds, stop=None):
    requests.append((title, artist, duration_seconds))
    assert threading.current_thread() is not threading.main_thread(), 'Lookup blocked GTK'
    if title == 'Second':
        started.set()
        assert release.wait(4), 'GTK could not progress during lookup'
    return lyrics_text.parse(f'[00:00]{title} A\n[00:05]{title} B'), 'synced'


def until(condition, explanation):
    deadline = time.monotonic() + 3
    while not condition():
        assert time.monotonic() < deadline, (explanation, requests)
        yield 30


def steps():
    global track
    panel = app.lyrics
    yield from until(lambda: app.geometry[0] == 1, 'Home panel did not open')
    assert not app.settings['lyrics_open']
    assert not requests, 'Calendar should not fetch lyrics'
    click(75, 171)
    yield from until(lambda: panel.line(0) == 'First A', 'No automatic lyrics')
    assert panel.synced and app.settings['lyrics_open']
    yield from until(lambda: ('lyric-mask',0) in app.layer_cache, 'Lyrics did not render')
    for x in (432, 475):
        assert app.target(x, 53) == ('noop', None)
        click(x, 53)
        assert app.settings['lyrics_open'] and panel.line(0) == 'First A'
    click(470, 75)
    assert app.selected_day is None
    click(256, 158)
    click(256, 117)
    assert media_actions == ['PlayPause', ('SeekFraction', .5)]
    track = dict(track, position=6200000)
    yield from until(lambda: panel.line(0) == 'First B', 'No seek synchronization')
    track = dict(track, position=4600000)
    yield from until(lambda: panel.line(0) == 'First A', 'No backward synchronization')
    assert app.target(551,165)==('noop',None)
    click(540,53)
    assert panel.tuning
    click(551, 165)
    yield from until(lambda: panel.line(0) == 'First B', 'Timing adjustment failed')
    assert panel.shift == 500
    click(480, 165)
    yield from until(lambda: panel.line(0) == 'First A', 'Timing reset failed')
    assert panel.shift == 0
    click(540,53)
    assert not panel.tuning
    assert requests == [('First', 'Demo', 180)], requests

    track = dict(track, title='Second', length=200000000, position=0)
    yield from until(started.is_set, 'No lookup after track change')
    assert panel.sheet is None and panel.line(0) == '', 'Stale text during lookup'
    release.set()
    yield from until(lambda: panel.line(0) == 'Second A', 'New lyrics did not appear')
    assert panel.synced and requests[-1] == ('Second', 'Demo', 200)

    click(75, 171)
    click(470, 75)
    assert not app.settings['lyrics_open'] and app.selected_day
    track = dict(track, title='Third', length=120000000)
    yield from until(lambda: app.track['title'] == 'Third', 'No track change in Calendar')
    yield 650
    assert len(requests) == 2, requests
    click(75, 171)
    assert app.settings['lyrics_open'] and app.selected_day is None
    yield from until(lambda: panel.line(0) == 'Third A', 'Lookup did not resume')
    assert requests[-1] == ('Third', 'Demo', 120) and len(requests) == 3, requests

    app.change(False)
    yield from until(lambda: app.geometry[0] == 0, 'Notch did not collapse')
    track = dict(track, title='Fourth', position=0, length=240000000)
    yield from until(lambda: panel.key==('Fourth','Demo') and panel.sheet is not None, 'No compact prefetch')
    assert not panel.active and not panel.animation.duration
    assert len(requests)==4
    track = dict(track, position=7000000)
    app.change(True)
    yield from until(lambda: app.geometry[0] == 1, 'Notch did not expand')
    assert panel.line(0)=='Fourth B' and panel.synced and len(requests)==4
    print('PASS: Spotify lyrics ready at current playback position after compact prefetch')

    panel.sheet=lyrics_text.parse('[00:00]'+('Wrapped text ' * 35)+'\n[00:30]End')
    panel.revision+=1
    panel.index=0
    panel._reset_pages()
    yield from until(lambda: panel.pages>1, 'Expected complete multiline pages')
    assert app.target(469,119)==('lyrics','more')
    current=panel.page
    click(469,119)
    assert panel.page==(current+1)%panel.pages and panel.page_override
    mask=app.layer_cache[('lyric-mask',0)][0]
    assert len(mask[1])>7 and mask[0][-1].endswith('Wrapped text')
    click(540,53)
    assert panel.tuning
    yield from until(lambda: panel.pages>1, 'Page count should adapt when timing opens')
    print('PASS: wrapped lyrics without ellipses, overflow pages, timing popover')
    note = Path(tmp.name) / 'note.txt'
    note.write_text('For the Shelf')
    app.drag_enter()
    app.drag_leave()
    assert app.receive_files([note.as_uri()], 470, 111)
    assert app.tab == 'shelf' and app.shelf.items == (str(note),)


def advance(_):
    try:
        ms = next(it)
        notch.gl.g_timeout_add(ms, C.cast(cb, P), None)
        return 0
    except StopIteration:
        pass
    except Exception as exc:
        errors.append(exc)
    release.set()
    gtk.gtk_widget_destroy(app.w)
    return 0


with tmp, patch('lyrics_online.lookup', lookup):
    fixture = Path(__file__).with_name('test_ui_system.py').read_text()
    exec(fixture.split('error=[]')[0])
    track.update(service='org.mpris.MediaPlayer2.spotify', title='First', artist='Demo',
                 position=1000000, length=180000000, status='Playing')
    it = steps()
    cb = C.CFUNCTYPE(I, P)(advance)
    app.callbacks.append(cb)
    advance(None)
    gtk.gtk_main()
    if errors:
        raise errors[0]
    assert app.closed and not app.failed
    print('PASS: GTK automatic lyrics, seeks, timing, controls, track changes, Calendar and Shelf')
