import os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import service_manager as sm


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'app'
        self.root.mkdir()
        (self.root / 'notch.py').write_text('')
        (self.root / 'audio_bridge.py').write_text('')
        self.mark = Path(self.tmp.name) / 'service-install.json'
        self.mark.write_text('{}')
        self.env = patch.dict(os.environ, {'WAYLAND_DISPLAY':'wayland-test', 'XDG_SESSION_TYPE':'wayland'})
        self.env.start(); self.addCleanup(self.env.stop)

    def run_doctor(self, ui=True, gtk_layer=True):
        active = lambda unit: True if unit == sm.AUDIO else ui
        with patch.object(sm, 'marker', return_value=self.mark), \
             patch.object(sm, 'read_mark', return_value={'root':str(self.root)}), \
             patch.object(sm, 'active', side_effect=active), \
             patch.object(sm, 'bridge_http', return_value=True), \
             patch.object(sm, 'process_running', return_value=ui), \
             patch.object(sm, 'ctl', return_value=SimpleNamespace(returncode=0)), \
             patch.object(sm.subprocess, 'run', return_value=SimpleNamespace(returncode=0)), \
             patch.object(sm, 'library_available', side_effect=lambda name, soname: False if name == 'gtk-layer-shell' and not gtk_layer else True), \
             patch.object(sm.shutil, 'which', return_value='/usr/bin/fixture'):
            out = StringIO()
            with redirect_stdout(out):
                code = sm.doctor(self.root)
            return code, out.getvalue()

    def test_doctor_passes_with_managed_wayland_runtime(self):
        code, output = self.run_doctor()
        self.assertEqual(code, 0)
        self.assertIn('[PASS] Managed integration', output)
        self.assertIn('[PASS] Audio bridge HTTP', output)
        self.assertIn('DOCTOR_RESULT: PASS', output)

    def test_doctor_warns_when_layer_shell_missing(self):
        code, output = self.run_doctor(gtk_layer=False)
        self.assertEqual(code, 1)
        self.assertIn('[WARN] GTK Layer Shell runtime', output)
        self.assertIn('DOCTOR_RESULT: NEEDS_ATTENTION', output)

    def test_stopped_ui_is_not_a_fatal_health_error(self):
        code, output = self.run_doctor(ui=False)
        self.assertEqual(code, 0)
        self.assertIn('DOCTOR_RESULT: PASS (UI is currently stopped)', output)


if __name__ == '__main__':
    unittest.main()
