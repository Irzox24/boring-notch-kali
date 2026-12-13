import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import service_manager as m
from settings import Settings

class ServicesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'Test Project';self.root.mkdir()
        for name in ('run.sh','notch.py','audio_bridge.py','manage.sh'):(self.root/name).write_text('fixture')
        env=patch.dict(os.environ,{'XDG_CONFIG_HOME':str(Path(self.tmp.name)/'config'),'XDG_DATA_HOME':str(Path(self.tmp.name)/'data'),'WAYLAND_DISPLAY':'wayland-test','XDG_SESSION_TYPE':'wayland'});env.start();self.addCleanup(env.stop)
        self.units={m.AUDIO};self.calls=[]
        def ctl(*a,**kw):
            self.calls.append(a)
            if a[0]=='start':self.units.add(a[1])
            if a[0]=='stop':self.units.discard(a[1])
            return SimpleNamespace(returncode=0)
        for name,value in [('ctl',ctl),('active',lambda n:n in self.units),('bridge_ready',lambda:True),('ensure_stopped',lambda r:None)]:
            p=patch.object(m,name,value);p.start();self.addCleanup(p.stop)
        self.paths=m.paths()
        for p in self.paths.values():p.parent.mkdir(parents=True,exist_ok=True)
        self.legacy=b'[Service]\nExecStart=/usr/bin/python3 -u /home/test/.local/share/plasma/plasmoids/io.boringnotch.kde/contents/backend/audio_bridge.py\n'
        self.desktop=('[Desktop Entry]\nName=Boring Notch Linux\nExec=/bin/bash "'+str(self.root)+'/run.sh" --edge\n').encode()
        self.paths['audio'].write_bytes(self.legacy);self.paths['desktop'].write_bytes(self.desktop)
    def test_migrate_restore(self):
        m.install(self.root);self.assertTrue(m.marker().is_file());self.assertIn(str(self.root/'audio_bridge.py').encode(),self.paths['audio'].read_bytes());self.assertNotIn(b'plasmoids',self.paths['audio'].read_bytes());self.assertTrue(self.paths['ui'].exists());self.assertIn(b' login',self.paths['desktop'].read_bytes());self.assertIn(b' start',self.paths['menu'].read_bytes());m.install(self.root)
        m.restore(self.root);self.assertEqual(self.paths['audio'].read_bytes(),self.legacy);self.assertEqual(self.paths['desktop'].read_bytes(),self.desktop);self.assertFalse(self.paths['ui'].exists());self.assertFalse(self.paths['menu'].exists());self.assertFalse(m.marker().exists());self.assertIn(m.AUDIO,self.units)
    def test_failed_bridge_restores(self):
        with patch.object(m,'bridge_ready',return_value=False),self.assertRaises(RuntimeError):m.install(self.root)
        self.assertEqual(self.paths['audio'].read_bytes(),self.legacy);self.assertEqual(self.paths['desktop'].read_bytes(),self.desktop);self.assertFalse(m.marker().exists())
    def test_unknown_unit(self):
        self.paths['audio'].write_text('custom')
        with self.assertRaises(ValueError):m.install(self.root)
        self.assertEqual(self.paths['audio'].read_text(),'custom');self.assertFalse(m.marker().exists())
    def test_modified_file_refuses_restore(self):
        m.install(self.root);self.paths['desktop'].write_text('custom')
        with self.assertRaises(ValueError):m.restore(self.root)
        self.assertEqual(self.paths['desktop'].read_text(),'custom');self.assertTrue(m.marker().exists())
    def test_login_toggle(self):
        m.install(self.root);Settings().toggle('autostart');m.start(self.root,True);self.assertNotIn(m.UI,self.units)
        m.start(self.root);self.assertIn(m.UI,self.units);self.assertTrue(any(c[0]=='import-environment' for c in self.calls))
    def test_unknown_menu(self):
        self.paths['menu'].write_text('existing launcher')
        with self.assertRaises(ValueError):m.install(self.root)
        self.assertEqual(self.paths['menu'].read_text(),'existing launcher')
    def test_resume_partial_restore(self):
        m.install(self.root);self.paths['audio'].write_bytes(self.legacy);m.restore(self.root)
        self.assertEqual(self.paths['audio'].read_bytes(),self.legacy);self.assertFalse(m.marker().exists())
    def test_bad_path(self):
        with self.assertRaises(ValueError):m.files(Path('/tmp/bad%path'))
