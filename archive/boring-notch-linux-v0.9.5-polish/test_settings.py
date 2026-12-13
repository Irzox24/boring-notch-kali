import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from settings import Settings,DEFAULTS,SENSITIVITY,clean
from motion import NotchMotion
from dashboard import hit

class SettingsTests(unittest.TestCase):
    def test_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'settings.json';s=Settings(path)
            self.assertTrue(s.toggle('hover'));self.assertFalse(Settings(path)['hover'])
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertTrue(s.reset());self.assertEqual(Settings(path).values,DEFAULTS)
    def test_invalid(self):
        self.assertEqual(clean({'hover':1,'sensitivity':'Huge','desktop_notifications':None,'unknown':1}),DEFAULTS)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'settings.json';path.write_text('{')
            s=Settings(path);self.assertEqual(s.values,DEFAULTS);self.assertTrue(s.error)
    def test_cycle(self):
        s=Settings(ephemeral=True)
        for name in ('High','Low','Normal'):
            self.assertTrue(s.toggle('sensitivity'));self.assertEqual(s['sensitivity'],name)
            self.assertGreater(SENSITIVITY[name],0)
    def test_failed_write_keeps_previous(self):
        with tempfile.TemporaryDirectory() as tmp,patch('settings.atomic_write',side_effect=OSError('fixture')):
            s=Settings(Path(tmp)/'prefs.json');self.assertFalse(s.toggle('hover'));self.assertTrue(s['hover']);self.assertTrue(s.error)
    def test_settings_hit(self):
        self.assertEqual(hit(206,18),('tab','settings'))
        for i,key in enumerate(('hover','always_title','reduced_motion','sensitivity','desktop_notifications','autostart')):
            self.assertEqual(hit(45+i//3*278,75+i%3*32,'settings'),('setting',key))
        self.assertEqual(hit(520,167,'settings'),('setting','reset'))
        self.assertEqual(hit(299,140,'settings'),('noop',None))
    def test_reduced_motion(self):
        m=NotchMotion();m.reduced=True;m.set_open(True,1);self.assertEqual(m.frame(1.11)[0],1)
        m.set_open(False,2);self.assertEqual(m.frame(2.11)[0],0)
