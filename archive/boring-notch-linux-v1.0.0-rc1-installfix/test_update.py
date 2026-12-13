import json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class ReleaseWrapperTests(unittest.TestCase):
    def test_update_wrapper_uses_transactional_installer(self):
        text = (ROOT / 'update.sh').read_text()
        self.assertIn('installer.py install', text)
        self.assertNotIn('patch_install.py', text)

    def test_rollback_wrapper_uses_transactional_installer(self):
        text = (ROOT / 'rollback.sh').read_text()
        self.assertIn('installer.py rollback', text)

    def test_uninstall_wrapper_is_available(self):
        text = (ROOT / 'uninstall.sh').read_text()
        self.assertIn('installer.py uninstall', text)

    def test_manifest_declares_supported_baseline(self):
        data = json.loads((ROOT / 'release-manifest.json').read_text())
        self.assertEqual(data['baseline_version'], '0.9.5')
        self.assertIn('notch.py', data['baseline'])
        self.assertIn('notch.py', data['files'])

    def test_version_metadata_and_cli_are_aligned(self):
        data = json.loads((ROOT / 'version.json').read_text())
        self.assertEqual(data['version'], '1.0.0-rc1')
        self.assertIn('v1.0.0 RC1', (ROOT / 'notch.py').read_text())


if __name__ == '__main__':
    unittest.main()
