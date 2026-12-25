import unittest
from motion import SpectrumMotion

class MotionTests(unittest.TestCase):
    def test_intermediate_measured_values(self):
        m=SpectrumMotion()
        v=m.advance([1.0]*16,1/60)[0]
        self.assertGreater(v,0); self.assertLess(v,1)
        self.assertGreater(m.advance([1.0]*16,1/60)[0],v)
    def test_refresh_rate_independent(self):
        a,b=SpectrumMotion(),SpectrumMotion()
        for _ in range(6): a.advance([.75]*16,1/60)
        for _ in range(3): b.advance([.75]*16,1/30)
        self.assertAlmostEqual(a.values[0],b.values[0],places=8)
    def test_silence_and_no_random_motion(self):
        m=SpectrumMotion(); m.advance([.8]*16,.25)
        for _ in range(60): m.advance([0.0]*16,1/60)
        self.assertEqual(m.values,[0.0]*16)
        for _ in range(10): m.advance([0.0]*16,1/60)
        self.assertEqual(m.values,[0.0]*16)
    def test_constant_input_stabilizes(self):
        m=SpectrumMotion()
        for _ in range(60): m.advance([.35]*16,1/60)
        self.assertEqual(m.values,[.35]*16)
    def test_band_independence_and_clamp(self):
        m=SpectrumMotion(); m.advance([2,-1]+[0]*14,.25)
        self.assertEqual(m.values,[1.0]+[0.0]*15)
    def test_no_overshoot(self):
        m=SpectrumMotion()
        for target in [.9,.1,.5,0]:
            old=m.values[0]; new=m.advance([target]*16,1/60)[0]
            self.assertTrue(min(old,target)<=new<=max(old,target))
if __name__=='__main__': unittest.main(verbosity=2)

class ScrollTest(unittest.TestCase):
    def test_title_dwell_return_and_wrap(self):
        from motion import title_offset
        for width in (1,160):
            half=1.3+width/32+min(.25,width/32)
            self.assertEqual(title_offset(.8,width,32),(0,False))
            self.assertEqual(title_offset(half+.2,width,32),(width,False))
            self.assertEqual(title_offset(2*half,width,32),(0,False))
            for i in range(1,100):
                t=1.3+(half-1.3)*i/100
                x,moving=title_offset(t,width,32)
                self.assertTrue(0<x<width and moving)
                self.assertAlmostEqual(x+title_offset(t+half,width,32)[0],width)
