import unittest
from settings import DEFAULTS
from idle_logo import LogoCycle, eligible

class TestLogo(unittest.TestCase):
    def setUp(self):
        self.cycle=LogoCycle()

    def sample(self,t,visible=True,style='ROG / Kali',speed=1.,reduced=False):
        self.cycle.update(t,visible,style,'2.6 s',speed,reduced)
        return self.cycle.phase

    def test_two_cuts_and_holds(self):
        self.assertEqual(self.sample(0),0)
        self.assertEqual(self.sample(2.55),0)
        self.assertFalse(self.cycle.moving)
        self.assertAlmostEqual(self.sample(2.92),.5)
        self.assertTrue(self.cycle.moving)
        self.assertEqual(self.sample(3.5),1)
        self.assertFalse(self.cycle.moving)
        self.assertAlmostEqual(self.sample(6.16),.5)
        self.assertEqual(self.sample(6.6),0)
        self.assertFalse(self.cycle.moving)

    def test_interrupt(self):
        self.sample(10)
        before=self.sample(12.85)
        self.assertGreater(before,0)
        self.assertEqual(self.sample(12.86,False),before)
        self.assertFalse(self.cycle.moving)
        self.assertEqual(self.sample(85),before)
        self.assertGreater(self.sample(85.1),before)

    def test_presets(self):
        for mode,val in [('ROG',0),('Kali',1),('Classic',0)]:
            self.assertEqual(self.sample(0,style=mode),val)
            self.assertEqual(self.sample(3,style=mode),val)
            self.assertFalse(self.cycle.moving)
        self.sample(4,reduced=True)
        self.assertEqual(self.sample(7,reduced=True),0)
        self.assertFalse(self.cycle.moving)

    def test_eligibility(self):
        self.assertTrue(eligible(DEFAULTS,{},False))
        self.assertFalse(eligible(DEFAULTS,{},'24:59'))
        self.assertFalse(eligible(dict(DEFAULTS,idle_style='Classic'),{},False))
        self.assertTrue(eligible(DEFAULTS,{'status':'Stopped','title':'Old song'},False))
        paused={'title':'Song','status':'Paused'}
        self.assertTrue(eligible(DEFAULTS,paused,False))
        self.assertFalse(eligible(dict(DEFAULTS,idle_paused=False),paused,False))
        self.assertTrue(eligible(DEFAULTS,{'status':'Playing'},False))
        self.assertFalse(eligible(DEFAULTS,{'status':'Playing','title':'Song'},False))
