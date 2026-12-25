import unittest,tempfile
from pathlib import Path
from focus import Focus
from settings import Settings,CHOICES,seconds
from dashboard import hit,PAGES,EDGES

class RC3Tests(unittest.TestCase):
    def test_focus(self):
        f=Focus()
        f.reset(5)
        self.assertEqual(f.badge,'')
        f.toggle(20)
        f.tick(35)
        self.assertEqual(f.badge,'04:45')
        f.toggle(35)
        self.assertFalse(f.tick(420))
        f.toggle(420)
        self.assertFalse(f.tick(704))
        self.assertTrue(f.tick(705))
        self.assertFalse(f.tick(706))
        self.assertEqual(f.state,'Complete')
        f.toggle(800)
        self.assertEqual(f.badge,'05:00')
        f.reset()
        self.assertEqual(f.state,'Ready')

    def test_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'settings.json'
            path.write_text('{"sensitivity":"High","hover":false}')
            s=Settings(path)
            self.assertFalse(s['hover'])
            self.assertEqual(s['sensitivity'],'High')
            for n,(page,items) in enumerate(PAGES.items()):
                target=hit(400,165,'settings','Appearance') if page=='Idle' else hit(400,165,'settings','Features') if page=='HUD' else hit(400,165,'settings','Notifications') if page=='Apps' else hit(400,165,'settings','Media') if page=='Playback' else hit(EDGES[n]+15,45,'settings')
                self.assertEqual(target,('page',page))
                for i,(key,label) in enumerate(items):
                    self.assertEqual(hit(75+i//3*278,75+i%3*32,'settings',page),('setting',key))
                    old=s[key]
                    s.toggle(key)
                    self.assertNotEqual(Settings(path)[key],old)
            self.assertEqual(seconds('120 ms'),.12)
            self.assertEqual(seconds('1.2 s'),1.2)
