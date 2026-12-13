import unittest
from motion import NotchMotion, Tween, input_rows

class NotchTests(unittest.TestCase):
    def test_expand_collapse(self):
        m=NotchMotion(); self.assertEqual(m.frame(1),(0,0,260,30))
        m.set_open(True,1)
        v=m.frame(1.18); self.assertAlmostEqual(v[0],.5); self.assertAlmostEqual(v[2],430); self.assertAlmostEqual(v[3],110)
        self.assertEqual(m.frame(1.37),(1,0,600,190))
        m.set_open(False,2); self.assertEqual(m.frame(2.30),(0,0,260,30))
    def test_reverse_continuity(self):
        m=NotchMotion(); m.set_open(True,1); a=m.frame(1.14)
        m.set_open(False,1.14); self.assertEqual(m.frame(1.14),a)
        self.assertLess(m.frame(1.2)[0],a[0]); self.assertEqual(m.frame(1.5)[0],0)
    def test_track_banner(self):
        m=NotchMotion(); m.observe({'title':'A'},1); self.assertEqual(m.frame(1.5)[2],260)
        m.observe({'title':'B'},2); m.frame(2); self.assertEqual(m.frame(2.33)[2],352)
        m.frame(4.7); self.assertEqual(m.frame(5)[2],260)
    def test_reconnect_and_artwork_do_not_retrigger(self):
        m=NotchMotion(); m.observe({'title':'A'},1); m.observe({},2); m.observe({'title':'A','art':'url'},3)
        self.assertEqual(m.banner_until,0)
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
