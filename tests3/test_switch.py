"""Test packaging, switching and failed activation with temporary homes and mock services."""
from pathlib import Path
import tempfile,shutil,os,json,unittest
from unittest.mock import patch
import switch_release as sw
import service_manager as sm

class SwitchTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home=Path(tmp.name)
        rc1,rc2,backup=home/'baseline',home/'candidate',home/'backup'
        shutil.copytree(sw.HERE.parent/'rc2a',rc1)
        backup.mkdir()
        paths={k:home/'managed'/p.name for k,p in sm.paths().items()}
        marker=home/'managed'/'service-install.json'
        marker.parent.mkdir()
        patches=[patch.multiple(sw,RC2A=rc1,RC3=rc2,BACKUP=backup),patch.object(sw,'start_and_check'),patch.object(sm,'paths',return_value=paths),patch.object(sm,'marker',return_value=marker),patch.object(sm,'ctl'),patch.object(sw.subprocess,'run')]
        for context in patches:
            context.start()
            self.addCleanup(context.stop)
        new=sm.files(rc1)
        for k,p in paths.items():
            (backup/p.name).write_bytes(new[k])
        info=dict(root=str(rc1),old={'fixture':True},installed={k:sm.digest(v) for k,v in new.items()})
        (backup/marker.name).write_text(json.dumps(info))
        sw.apply(sw.integration(rc1))

    def assert_release(self,root):
        expected=sw.integration(root)
        for k,p in {**sm.paths(),'marker':sm.marker()}.items():
            self.assertEqual(expected[k],p.read_bytes())
        self.assertEqual(sm.read_mark(root)['old'],{'fixture':True})

    def test_round_trip(self):
        sw.switch(sw.RC3,True)
        self.assertFalse(sw.RC3.exists())
        self.assert_release(sw.RC2A)
        sw.switch(sw.RC3,False)
        self.assert_release(sw.RC3)
        sw.switch(sw.RC2A,False)
        self.assert_release(sw.RC2A)

    def test_failed_start(self):
        sw.start_and_check.side_effect=[RuntimeError('injected'),None]
        with self.assertRaisesRegex(RuntimeError,'injected'):
            sw.switch(sw.RC3,False)
        self.assert_release(sw.RC2A)

    def test_changed_files(self):
        sm.paths()['ui'].write_text('edited')
        with self.assertRaisesRegex(ValueError,'Integration changed'):
            sw.switch(sw.RC3,False)
        sm.ctl.assert_not_called()
        self.assertEqual(sm.paths()['ui'].read_text(),'edited')
