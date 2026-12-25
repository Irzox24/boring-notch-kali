"""Check the compact mode against startup and partial MPRIS updates."""
import unittest
from idle_logo import eligible
from motion import NotchMotion
from settings import DEFAULTS

class Playback(unittest.TestCase):
    def setUp(self):
        self.motion=NotchMotion()

    def test_start_and_resume_never_expand(self):
        updates=[{},dict(status='Stopped',title='A'),dict(status='Paused',title='A'),
                 dict(status='Paused',title='B'),dict(status='Playing',title='  '),
                 dict(status='Playing',title='B'),dict(status='Playing',title='B',artist='Late'),
                 dict(status='Playing',title='B',artist='Late',art='file:///local'),
                 dict(status='Paused',title='B'),dict(status='Playing',title='C')]
        for i,track in enumerate(updates):
            self.motion.observe(track,i)
            self.assertEqual(eligible(DEFAULTS,track,None),i not in (5,6,7,9))
            self.assertEqual(self.motion.frame(i+.5),(0,0,260,30))
            self.assertEqual(self.motion.song_until,0)

    def test_pause_while_song_banner_is_visible(self):
        m=self.motion
        m.observe(dict(status='Playing',title='A'),1)
        m.observe(dict(status='Playing',title='B'),2)
        m.frame(2)
        self.assertEqual(m.frame(2.5)[2],352)
        m.observe(dict(status='Paused',title='B'),3)
        m.frame(3)
        self.assertEqual(m.frame(3.5)[2],260)

    def test_notifications_have_independent_deadlines(self):
        m=self.motion
        m.observe(dict(status='Playing',title='A'),1)
        m.observe(dict(status='Playing',title='B'),1.5)
        m.banner_until=3.
        m.observe(dict(status='Playing',title='C'),2,blocked=True)
        self.assertEqual(m.song_until,0)
        m.frame(2)
        m.observe({},2.5)
        self.assertEqual(m.frame(2.6)[2],352)
        m.frame(3)
        self.assertEqual(m.frame(3.5)[2],260)

    def test_late_artist_does_not_restart_banner(self):
        m=self.motion
        m.observe(dict(status='Playing',title='A'),1)
        m.observe(dict(status='Playing',title='B'),2)
        deadline=m.song_until
        self.assertGreater(deadline,2)
        m.observe(dict(status='Playing',title='B',artist='Artist'),3)
        self.assertEqual(m.song_until,deadline)
