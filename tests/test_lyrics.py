"""Playback and worker lifecycle, with a simulated text-only provider."""
import threading
import unittest
from unittest.mock import patch
import dashboard
import lyrics_text
import lyrics


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.panel=lyrics.LyricsPanel()
        self.addCleanup(self.panel.close)
        self.track=dict(title='Fixture',artist='Demo',position=1_500_000,status='Playing',
                        length=180_000_000,service='org.mpris.MediaPlayer2.spotify')
        self.result=lyrics_text.parse('[00:01]One\n[00:02]Two\n[00:03]\n[00:04]Four')
        lookup=patch('lyrics_online.lookup',return_value=(self.result,'synced'))
        self.lookup=lookup.start()
        self.addCleanup(lookup.stop)

    def update(self,now,visible=True,reduced=False):
        p=self.panel
        p.update(self.track,visible,now,reduced)
        if p.remote:
            p.remote.result(timeout=2)
            p.update(self.track,visible,now,reduced)

    def test_only_when_open_and_no_duplicate_requests(self):
        self.update(0,False)
        self.assertIsNone(self.panel.pool)
        self.update(1)
        self.assertEqual(self.lookup.call_count,1)
        self.update(1.1)
        self.assertTrue(self.panel.synced)
        self.update(2,False)
        self.update(3)
        self.assertEqual(self.lookup.call_count,1)
        self.assertEqual(self.lookup.call_args.args[:3],('Fixture','Demo',180))

    def test_pause_seek_offset_reduced_motion_and_change(self):
        p=self.panel
        self.update(0)
        self.update(1)
        self.assertEqual(p.line(0),'One')
        self.track.update(status='Paused')
        self.update(10)
        self.assertEqual(p.line(0),'One')
        self.assertFalse(p.animation.duration)
        p.adjust(1,11,False,1.)
        self.update(11)
        self.assertEqual(p.line(0),'Two')
        self.track.update(position=3500000)
        self.update(12)
        self.assertEqual(p.line(0),'Four')
        p.adjust(0,13,False,1.)
        self.update(13)
        self.assertEqual(p.line(0),'')
        self.track.update(position=100000)
        self.update(14,reduced=True)
        self.assertEqual((p.index,p.line(1)),(-1,'One'))
        self.assertFalse(p.animation.duration)
        self.track.update(artist='Other')
        p.update(self.track,True,15)
        self.assertIsNone(p.sheet)
        self.assertFalse(p.synced)
        self.assertEqual(p.shift,0)
        self.update(16)
        self.assertEqual(self.lookup.call_count,2)

    def test_cancel_during_track_change(self):
        started,release=threading.Event(),threading.Event()
        def delayed(title,artist,seconds,stop):
            if title=='Fixture':
                started.set()
                release.wait(2)
            return lyrics_text.parse('[00:00]'+title),'synced'
        self.lookup.side_effect=delayed
        p=self.panel
        p.update(self.track,True,1)
        self.assertTrue(started.wait(1))
        old=p.stop
        self.track['title']='Next'
        p.update(self.track,True,1.1)
        self.assertTrue(old.is_set())
        release.set()
        self.update(1.5)
        self.assertEqual(p.line(0),'Next')

    def test_hidden_cancels_pending_lookup_and_disallows_other_players(self):
        p=self.panel
        p.update(self.track,True,1)
        old=p.stop
        self.update(2,False)
        self.assertTrue(old.is_set())
        self.track['service']='org.mpris.MediaPlayer2.firefox'
        self.update(3)
        self.update(4)
        self.assertIsNone(p.query)
        self.assertIsNone(p.sheet)
        self.assertLessEqual(self.lookup.call_count,1)

    def test_retry_transient_failure(self):
        self.lookup.side_effect=[(None,'offline'),(self.result,'synced')]
        self.update(0)
        self.update(1)
        self.assertEqual(self.panel.source,'offline')
        self.update(3)
        self.assertEqual(self.lookup.call_count,1)
        self.update(4.2)
        self.assertTrue(self.panel.synced)

    def test_plain_text_and_unknown_position_never_fake_timing(self):
        p=self.panel
        self.lookup.return_value=(lyrics_text.parse('Alpha\nBeta'),'plain')
        self.update(0)
        self.update(1)
        self.assertFalse(p.synced)
        p.adjust(1,2,True,1.)
        self.update(10)
        self.assertEqual(p.line(0),'Beta')
        self.lookup.return_value=(self.result,'synced')
        self.track.update(title='Next',position=None)
        self.update(11)
        self.update(12)
        self.assertFalse(p.synced)
        self.track['position']=4500000
        self.update(13)
        self.assertTrue(p.synced)
        self.assertEqual(p.line(0),'Four')

    def test_hit_regions(self):
        self.assertEqual(dashboard.hit(76,170),('lyrics','toggle'))
        self.assertEqual(dashboard.hit(76,170,'audio'),('pin',None))
        for x,y in [(540,52),(431,52),(470,75)]:
            self.assertEqual(dashboard.hit(x,y,lyrics=True),('noop',None))
        self.assertEqual(dashboard.hit(470,75)[0],'day')
        self.assertEqual(dashboard.hit(256,158,lyrics=True),('media','PlayPause'))
        for x,val in [(405,-1),(480,0),(550,1)]:
            self.assertEqual(dashboard.hit(x,167,lyrics=True,lyric_controls=True),('lyrics',val))

    def test_compact_prefetch_reveals_current_position_immediately(self):
        p=self.panel
        p.update(self.track,False,0,prefetch=True)
        self.assertIsNotNone(p.remote)
        p.remote.result(timeout=1)
        self.track['position']=4_250_000
        p.update(self.track,False,1,prefetch=True)
        self.assertFalse(p.active)
        self.assertFalse(p.animation.duration)
        p.update(self.track,True,1.1)
        self.assertEqual(p.line(0),'Four')
        self.assertFalse(p.animation.duration)
        self.assertEqual(self.lookup.call_count,1)
        self.track.update(title='New',position=0)
        p.update(self.track,False,1.2,prefetch=True)
        p.remote.result(timeout=1)
        p.update(self.track,True,1.3)
        self.assertEqual(self.lookup.call_count,2)
        self.assertEqual(p.index,-1)
        self.assertEqual(p.upcoming(),('One',1000))

    def test_no_prefetch_for_paused_or_non_spotify(self):
        self.track['status']='Paused'
        self.panel.update(self.track,False,0,prefetch=True)
        self.track.update(status='Playing',service='org.mpris.MediaPlayer2.firefox')
        self.panel.update(self.track,False,1,prefetch=True)
        self.assertIsNone(self.panel.pool)

    def test_interpolate_only_elapsed_since_snapshot_and_pause(self):
        self.track.update(position=1_950_000,position_time=2.,rate=1.)
        self.update(2.06)
        self.assertEqual(self.panel.line(0),'Two')
        self.track.update(status='Paused')
        self.update(3)
        self.assertEqual(self.panel.line(0),'One')
        self.track.update(status='Playing',position=0,position_time=3.)
        self.update(3.1)
        self.assertEqual(self.panel.index,-1)
        self.assertEqual(self.panel.upcoming(),('One',1000))

    def test_cache_hit_same_frame_without_worker(self):
        with patch('lyrics_online.cached',return_value=(self.result,'synced')):
            self.panel.update(self.track,True,0)
            self.assertIsNone(self.panel.pool)
            self.assertEqual(self.panel.line(0),'One')
            self.assertFalse(self.panel.animation.duration)

    def test_intro_skips_empty_cues_until_first_line(self):
        self.lookup.return_value=(lyrics_text.parse('[00:00]\n[00:02]\n[00:10]First'),'synced')
        self.update(0)
        self.assertEqual(self.panel.line(0),'')
        self.assertEqual(self.panel.upcoming(),('First',10000))
        self.track['position']=10_000_000
        self.update(10)
        self.assertEqual(self.panel.line(0),'First')
        self.assertEqual(self.panel.animation.value,1.)

class ScrollTests(unittest.TestCase):
    def test_centered_on_cue_and_continuous(self):
        p=lyrics.LyricsPanel()
        self.addCleanup(p.close)
        track=dict(title='Fixture',artist='Test',length=10_000_000,status='Playing',
                   service='org.mpris.MediaPlayer2.spotify')
        sheet=lyrics_text.parse('[00:00]One\n[00:02]Two\n[00:04]Three')
        positions=[]
        with patch('lyrics_online.cached',return_value=(sheet,'synced')):
            for ms in [1750,1850,1900,1950,1999,2000,2010,2100,2200]:
                track['position']=ms*1000
                p.update(track,True,ms/1000)
                self.assertEqual(p.index,int(ms>=2000))
                positions.append(1-p.index+p.slide)
            self.assertAlmostEqual(positions[5],.5)
            self.assertEqual(positions,sorted(positions,reverse=True))
            self.assertEqual(positions[-1],0.)
            self.assertLess(positions[4]-positions[5],.01)
            track['position']=3_980_000
            p.update(track,True,3.98)
            self.assertEqual(p.slide,0.)
            p.update(track,True,3.99,reduced=True)
            self.assertEqual(p.slide,0.)
            track.update(status='Paused',position=4_010_000)
            p.update(track,True,4.01)
            self.assertEqual(p.slide,0.)
            self.assertEqual(p.index,2)

    def test_long_cue_pages_follow_position_or_click(self):
        p=lyrics.LyricsPanel()
        self.addCleanup(p.close)
        track=dict(title='Fixture',artist='Test',length=10_000_000,status='Playing',
                   service='org.mpris.MediaPlayer2.spotify',position=0)
        sheet=lyrics_text.parse('[00:00]First\n[00:08]Second')
        with patch('lyrics_online.cached',return_value=(sheet,'synced')):
            p.update(track,True,0)
            p.pages=3
            track['position']=6_000_000
            p.update(track,True,6)
            self.assertEqual(p.page,2)
            p.page_override=True
            p.page=1
            p.update(track,True,7)
            self.assertEqual(p.page,1)
            track['position']=8_000_000
            p.update(track,True,8)
            self.assertEqual((p.page,p.pages,p.page_override),(0,1,False))

    def test_wrap_uses_whole_lines(self):
        import lyrics_layout as layout
        ends=[16,32,48,65,81,97,113,129,145,161,177,193,209,225]
        for h in (68,86,96,114):
            pages=layout.paginate(ends,h)
            self.assertEqual(pages[0][0],0)
            self.assertEqual(pages[-1][1],225)
            for i,(first,last) in enumerate(pages):
                self.assertLessEqual(last-first,h)
                self.assertIn(last,ends)
                if i:self.assertEqual(pages[i-1][1],first)

    def test_active_and_visible_neighbors_fit(self):
        import lyrics_layout as layout
        from itertools import product
        for viewport in (86,114):
            for triple in product((15,32,45,75,viewport),repeat=3):
                heights=dict(zip((-1,0,1),triple))
                rows=layout.frame(heights,0,viewport)
                bottom=0
                self.assertEqual(rows[0][2],1.)
                for i in sorted(rows):
                    y,scale,opacity,_=rows[i]
                    if not opacity:continue
                    self.assertGreaterEqual(y+.001,bottom)
                    bottom=y+scale*heights[i]
                    self.assertLessEqual(bottom,viewport+.001)
