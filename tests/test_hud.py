import unittest,tempfile
from pathlib import Path
from hardware import Hardware,plasma_event,led,airplane,caption
from settings import DEFAULTS
class HudTests(unittest.TestCase):
    def test_plasma(self):
        for icon,pct,expected in [('microphone-sensitivity-high',88,('Microphone',88)),
            ('audio-volume-muted',None,('Muted',0)),('microphone-sensitivity-muted',None,('Mic muted',0)),
            ('input-keyboard-brightness',0,('Keyboard',0)),('network-flightmode-off',None,('Airplane',False)),
            ('network-flightmode-on',None,('Airplane',True)),('input-touchpad-on',None,None)]:
            self.assertEqual(plasma_event(icon,pct),expected)
    def test_input(self):
        h=Hardware()
        h.mic_changed(('input',42,True))
        self.assertIsNone(h.next_event(DEFAULTS))
        h.mic_changed(('input',42,False))
        self.assertEqual(h.next_event(DEFAULTS),('Microphone',42))
        h.mic_changed(('input',55,False))
        self.assertIsNone(h.next_event(dict(DEFAULTS,mic_hud=False)))
        h.mic_changed(('input',55,True))
        self.assertEqual(h.next_event(DEFAULTS),('Mic muted',0))
    def test_lights_and_airplane(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            h=Hardware()
            h.radio=None
            h.network=p/'plasma-nm'
            h.keyboard=p
            (p/'max_brightness').write_text('3')
            (p/'brightness').write_text('1')
            h.sample()
            self.assertIsNone(h.next_event(DEFAULTS))
            (p/'brightness').write_text('2')
            h.sample()
            self.assertEqual(h.next_event(DEFAULTS),('Keyboard',67))
            h.network.write_text('[General]\nAirplaneModeEnabled=true\n')
            h.next_check=0
            h.sample()
            self.assertEqual(h.next_event(DEFAULTS),('Airplane',True))
            h.network.unlink()
            h.next_check=0
            h.sample()
            self.assertEqual(h.next_event(DEFAULTS),('Airplane',False))
    def test_status(self):
        self.assertEqual(caption('Airplane',False,True),('Mode pesawat','Nonaktif'))
        self.assertEqual(caption('Mic muted',0,False),('Microphone','Muted'))
