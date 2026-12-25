import math
import unittest
from unittest.mock import patch

from motion import NotchMotion, SpectrumMotion, input_rectangles, input_rows


class FrameRate(unittest.TestCase):
    def test_display_rate_independent(self):
        from motion import CompactFrames
        for hz in (30,40,59.93,60,75,90,120,144,165,240):
            scheduler=CompactFrames()
            count=sum(scheduler.ready(100+i/hz,True) for i in range(round(10*hz)))
            self.assertLessEqual(abs(count-300),1,(hz,count))

    def test_interaction_immediately_resumes_native_rate(self):
        from motion import CompactFrames
        throttle=CompactFrames()
        self.assertTrue(throttle.ready(1,True))
        self.assertFalse(throttle.ready(1.005,True))
        self.assertTrue(throttle.ready(1.008,False))
        self.assertTrue(throttle.ready(1.010,False))
        self.assertTrue(throttle.ready(1.011,True))
        self.assertTrue(throttle.ready(15,True))
        self.assertFalse(throttle.ready(15.01,True))


class InputRegions(unittest.TestCase):
    def test_same_click_targets_at_each_scale(self):
        for zoom in (.85, .9, 1., 1.10, 1.25):
            for radius in (7, 13, 20):
                for width, height in ((260, 0), (260, 30), (352, 30), (600, 30),
                                      (374, 67), (563, 145), (600, 190)):
                    args = round(600*zoom), round(width*zoom), round(height*zoom), zoom, radius
                    rects = list(input_rectangles(*args))
                    rows = [(x, j, w, 1) for x, y, w, h in rects for j in range(y, y+h)]
                    self.assertEqual(rows, list(input_rows(*args)), args)
                    self.assertLessEqual(len(rects), 1 + math.ceil(radius*zoom))


class StripEasing(unittest.TestCase):
    def test_easing_survives_close_and_interrupted_fold(self):
        for cubic, natural in ((True, False), (False, False), (True, True)):
            m = NotchMotion()
            m.strip.cubic, m.strip.natural = cubic, natural
            m.observe(dict(status='Playing', title='Test'), 0)
            m.set_open(True, 0.)
            for start in (1., 4.):
                m.set_open(False, start)
                time = m.fold_at + .38*.25
                before = m.frame(time)
                # Progress at .25 for cubic, quintic and natural curves.
                fraction = .21953125 if natural else (.15625 if cubic else .103515625)
                self.assertAlmostEqual(before[2], 600 - 340*fraction)
                m.set_open(True, time)
                self.assertEqual(m.frame(time), before)
                self.assertEqual(m.frame(time+.6), (1., 0., 600., 190.))
                self.assertEqual((m.strip.cubic, m.strip.natural), (cubic, natural))


class SpectrumGain(unittest.TestCase):
    def test_one_exponential_per_direction(self):
        s = SpectrumMotion()
        with patch('motion.math.expm1', wraps=math.expm1) as expm1:
            s.advance([0.]*16, .01)
            self.assertEqual(expm1.call_count, 0)
            s.advance([.5]*16, .01)
            self.assertEqual(expm1.call_count, 1)
            expm1.reset_mock()
            s.advance([1., 0.]*8, .01)
            self.assertEqual(expm1.call_count, 2)

    def test_same_values_as_per_band_calculation(self):
        s = SpectrumMotion(count=6)
        expected = [0.]*6
        for dt in (1/120, 1/60, 0., -1., .35):
            for targets in ([1.5, .1, .2, .8, 0., -.5], [.2, .7, 0.], [0.]*6):
                for i, target in enumerate(targets):
                    target = max(0., min(1., target))
                    old = expected[i]
                    tau = s.attack if target > old else s.release
                    value = old + (target-old)*-math.expm1(-max(0., min(.25, dt))/tau)
                    expected[i] = target if abs(value-target) < .001 else value
                self.assertEqual(s.advance(iter(targets), dt), expected)
            s.attack, s.release = .014, .048

class HudTests(unittest.TestCase):
    def test_hold_changes_level_without_restarting_fade(self):
        from motion import HudMotion
        h=HudMotion()
        h.update(('Volume',20,2),0,1,False)
        h.update(('Volume',20,2),.15,1,False)
        self.assertEqual(h.alpha.value,1.)
        h.update(('Volume',80,3),.2,1,False)
        h.update(('Volume',80,3),.25,1,False)
        self.assertTrue(.2<h.level.value<.8)
        mid=h.level.value
        h.update(('Volume',35,3),.25,1,False)
        self.assertEqual(mid,h.level.value)
        h.update(('Volume',35,3),.65,1,False)
        self.assertFalse(h.moving)
        self.assertEqual(h.level.value,.35)
        h.update(None,3,1,False)
        h.update(None,3.1,1,False)
        self.assertTrue(0<h.alpha.value<1)
        self.assertEqual(h.item,('Volume',35))
        h.update(None,3.3,1,False)
        self.assertIsNone(h.item)
        self.assertFalse(h.moving)

    def test_reduced_motion_and_device_switch(self):
        from motion import HudMotion
        h=HudMotion()
        h.update(('Brightness',40,2),0,1,False)
        h.update(('Volume',10,2),.1,1,False)
        self.assertEqual(h.level.value,.1)
        h.update(('Volume',50,2),.2,1,True)
        self.assertEqual(h.alpha.value,1.)
        self.assertEqual(h.level.value,.5)
        self.assertFalse(h.moving)
        h.update(None,.21,1,True)
        self.assertFalse(h.moving)
        self.assertIsNone(h.item)
