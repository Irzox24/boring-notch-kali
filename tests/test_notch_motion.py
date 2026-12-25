import unittest
from motion import NotchMotion, Tween, input_rows

class NotchTests(unittest.TestCase):
    def test_expand_collapse(self):
        m=NotchMotion(); self.assertEqual(m.frame(1),(0,0,260,30))
        m.set_open(True,1)
        v=m.frame(1.20); self.assertAlmostEqual(v[0],.5); self.assertAlmostEqual(v[2],474.2); self.assertAlmostEqual(v[3],110)
        self.assertEqual(m.frame(1.41),(1,0,600,190))
        m.set_open(False,2); self.assertEqual(m.frame(2.35),(0,0,260,30))
    def test_reverse_continuity(self):
        m=NotchMotion(); m.set_open(True,1); a=m.frame(1.14)
        m.set_open(False,1.14); self.assertEqual(m.frame(1.14),a)
        self.assertLess(m.frame(1.2)[0],a[0]); self.assertEqual(m.frame(1.5)[0],0)
    def test_track_banner(self):
        m=NotchMotion(); m.observe({'title':'A','status':'Playing'},1); self.assertEqual(m.frame(1.5)[2],260)
        m.observe({'title':'B','status':'Playing'},2); m.frame(2); self.assertEqual(m.frame(2.33)[2],352)
        m.frame(4.7); self.assertEqual(m.frame(5)[2],260)
    def test_reconnect_and_artwork_do_not_retrigger(self):
        m=NotchMotion(); m.observe({'title':'A','status':'Playing'},1); m.observe({},2); m.observe({'title':'A','art':'url','status':'Playing'},3)
        self.assertEqual(m.song_until,0)
    def test_input_region_compact(self):
        rows=list(input_rows(600,260,30)); self.assertEqual(len(rows),30)
        self.assertTrue(all(x>=170 and x+w<=430 for x,y,w,h in rows))
        self.assertLess(rows[-1][2],rows[0][2]); self.assertTrue(all(y<30 for x,y,w,h in rows))
    def test_input_region_expanded(self):
        rows=list(input_rows(600,600,190)); self.assertEqual(len(rows),190)
        self.assertTrue(all(x>=0 and x+w<=600 for x,y,w,h in rows))
        self.assertLess(rows[-1][2],rows[0][2])
    def test_bounded_monotone(self):
        m=NotchMotion(); m.set_open(True,1); v=[m.frame(1+i/120)[0] for i in range(60)]
        self.assertEqual(v,sorted(v)); self.assertTrue(all(0<=x<=1 for x in v))
if __name__=='__main__': unittest.main(verbosity=2)

class MusicStripTests(unittest.TestCase):
    def opened(self):
        m=NotchMotion()
        m.observe({'title':'Music','artist':'Artist','status':'Playing'},0.)
        m.set_open(True,0.)
        self.assertEqual(m.frame(.6),(1,0,600,190))
        return m

    def test_staged_close(self):
        m=self.opened()
        m.set_open(False,1.)
        sizes=[m.frame(1+i/120)[2:] for i in range(260)]
        self.assertTrue(all(a[0]>=b[0] and a[1]>=b[1] for a,b in zip(sizes,sizes[1:])))
        self.assertEqual(sizes[21][0],600)
        self.assertEqual(sizes[44],(600,30))
        self.assertEqual(sizes[180],(600,30))
        self.assertTrue(all(height==30 for width,height in sizes[44:]))
        self.assertTrue(any(260<width<600 for width,height in sizes[180:]))
        self.assertEqual(sizes[-1],(260,30))
        self.assertFalse(m.moving)

    def test_reopen_each_phase(self):
        for t in (1.15,1.8,2.7):
            m=self.opened()
            m.set_open(False,1.)
            before=m.frame(t)
            m.set_open(True,t)
            self.assertEqual(m.frame(t),before)
            self.assertEqual(m.frame(t+.6),(1,0,600,190))
            self.assertIsNone(m.fold_at)

    def test_paused_or_reduced(self):
        for reduced in (True,False):
            m=self.opened()
            m.reduced=reduced
            if not reduced:m.observe({'title':'Music','artist':'Artist','status':'Paused'},.7)
            m.set_open(False,1)
            self.assertEqual(m.frame(1.5),(0,0,260,30))
