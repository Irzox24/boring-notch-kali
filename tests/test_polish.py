import unittest
from palette import artwork_accent, DEFAULT, transition_color
from motion import Tween, NotchMotion

class PolishTests(unittest.TestCase):
    def test_album_accent(self):
        red=artwork_accent(bytes([200,32,45])*64,8,8,24,3)
        blue=artwork_accent(bytes([32,45,200])*64,8,8,24,3)
        self.assertGreater(red[0],red[2]);self.assertGreater(blue[2],blue[0]);self.assertNotEqual(red,blue)
        self.assertTrue(all(.5<=v<=1 for v in red+blue))
    def test_neutral_and_invalid(self):
        self.assertEqual(artwork_accent(bytes([100]*12),2,2,6,3),DEFAULT)
        self.assertEqual(artwork_accent(b'',5,5,15,3),DEFAULT)
        self.assertEqual(artwork_accent(bytes([255,0,0,0])*16,4,4,16,4),DEFAULT)
    def test_stride(self):
        raw=bytes([0,160,20,255,0,160,20,255,99,99,99,99,0,160,20,255,0,160,20,255])
        c=artwork_accent(raw,2,2,12,4);self.assertGreater(c[1],c[0])
    def test_quintic_edges_and_reverse(self):
        m=Tween();m.retarget(1,0,.36);self.assertLess(m.sample(.01),.001);self.assertAlmostEqual(m.sample(.18),.5)
        before=m.sample(.24);m.retarget(0,.24,.29);self.assertEqual(m.sample(.24),before);self.assertEqual(m.sample(.54),0)
    def test_blend_bounded(self):
        self.assertEqual(transition_color((0,0,0),(1,1,1),.5),(.5,.5,.5))
        self.assertEqual(transition_color((0,0,0),(1,1,1),5),(1,1,1))
