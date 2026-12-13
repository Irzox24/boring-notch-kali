import json, os, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import installer


class ReleaseInstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.target = self.root / 'opt' / 'boring-notch-linux'
        self.manifest = installer.load_manifest()
        self.patch_here = patch.object(installer, 'HERE', Path(__file__).resolve().parent)
        self.patch_here.start(); self.addCleanup(self.patch_here.stop)
        self.patch_manifest = patch.object(installer, 'MANIFEST', Path(__file__).resolve().parent / 'release-manifest.json')
        self.patch_manifest.start(); self.addCleanup(self.patch_manifest.stop)
        env = patch.dict(os.environ, {
            'XDG_CONFIG_HOME': str(self.root / 'config'),
            'XDG_DATA_HOME': str(self.root / 'data'),
            'XDG_STATE_HOME': str(self.root / 'state'),
        })
        env.start(); self.addCleanup(env.stop)

    def make_baseline(self):
        source = Path(os.environ.get('BN_BASELINE_DIR', str(Path(__file__).resolve().parent.parent / 'boring-notch-linux-v0.9.5-polish')))
        if not source.is_dir():
            self.skipTest('Set BN_BASELINE_DIR to an extracted v0.9.5 source directory')
        self.target.mkdir(parents=True)
        for name, expected in self.manifest['baseline'].items():
            src = source / name
            if not src.is_file() or installer.digest(src.read_bytes()) != expected:
                self.skipTest(f'v0.9.5 baseline file unavailable or mismatched: {name}')
            shutil.copy2(src, self.target / name)

    def test_fresh_install_and_rollback(self):
        self.assertTrue(installer.install_code(self.target, self.manifest))
        mark = installer.read_install_mark(self.target)
        self.assertEqual(mark['base_version'], 'fresh')
        self.assertTrue(installer.verify_installed(self.target, mark))
        self.assertTrue((self.target / 'notch.py').is_file())
        self.assertTrue((self.target / 'release-manifest.json').is_file())
        installer.rollback_code(self.target)
        self.assertFalse((self.target / installer.INSTALL_MARK).exists())
        self.assertEqual(list(self.target.iterdir()), [])

    def test_install_is_idempotent(self):
        installer.install_code(self.target, self.manifest)
        self.assertFalse(installer.install_code(self.target, self.manifest))

    def test_unknown_target_refused_without_changes(self):
        self.target.mkdir(parents=True)
        (self.target / 'notch.py').write_text('user-modified')
        with self.assertRaisesRegex(ValueError, 'not the verified v0.9.5 baseline'):
            installer.install_code(self.target, self.manifest)
        self.assertEqual((self.target / 'notch.py').read_text(), 'user-modified')
        self.assertFalse((self.target / installer.INSTALL_MARK).exists())

    def test_exact_v095_update_preserves_user_data_and_rolls_back(self):
        self.make_baseline()
        data = Path(os.environ['XDG_CONFIG_HOME']) / 'boring-notch' / 'settings.json'
        data.parent.mkdir(parents=True)
        data.write_text('{"hover": false}\n')
        (self.target / 'user-note.txt').write_text('keep')
        installer.install_code(self.target, self.manifest)
        mark = installer.read_install_mark(self.target)
        self.assertEqual(mark['base_version'], '0.9.5')
        self.assertTrue((self.target / mark['backup']).is_dir())
        self.assertEqual(data.read_text(), '{"hover": false}\n')
        self.assertEqual((self.target / 'user-note.txt').read_text(), 'keep')
        self.assertFalse((self.target / 'patch_install.py').exists())
        installer.rollback_code(self.target)
        for name, expected in self.manifest['baseline'].items():
            self.assertEqual(installer.digest((self.target / name).read_bytes()), expected)
        self.assertEqual(data.read_text(), '{"hover": false}\n')
        self.assertEqual((self.target / 'user-note.txt').read_text(), 'keep')

    def test_modified_release_file_refuses_rollback(self):
        installer.install_code(self.target, self.manifest)
        (self.target / 'notch.py').write_text('modified')
        with self.assertRaisesRegex(ValueError, 'Installed files changed'):
            installer.rollback_code(self.target)

    def test_running_process_refuses_install(self):
        with patch.object(installer, 'running', return_value=True):
            with self.assertRaisesRegex(ValueError, 'Close Boring Notch'):
                installer.install_code(self.target, self.manifest)

    def test_uninstall_removes_code_but_preserves_user_data(self):
        installer.install_code(self.target, self.manifest)
        config = Path(os.environ['XDG_CONFIG_HOME']) / 'boring-notch' / 'settings.json'
        state = Path(os.environ['XDG_STATE_HOME']) / 'boring-notch' / 'shelf.json'
        config.parent.mkdir(parents=True); config.write_text('{\"hover\": true}\n')
        state.parent.mkdir(parents=True); state.write_text('[]\n')
        cache = self.target / '__pycache__'; cache.mkdir(); (cache / 'notch.cpython-313.pyc').write_bytes(b'fixture')
        installer.uninstall(self.target)
        self.assertFalse(self.target.exists())
        self.assertTrue(config.is_file())
        self.assertTrue(state.is_file())

    def test_uninstall_cleans_known_old_artifacts_but_preserves_modified_files(self):
        self.make_baseline()
        source = Path(os.environ['BN_BASELINE_DIR'])
        shutil.copy2(source / 'test_dashboard.py', self.target / 'test_dashboard.py')
        (self.target / 'test_media.py').write_text('user modified fixture')
        installer.install_code(self.target, self.manifest)
        installer.uninstall(self.target)
        self.assertFalse((self.target / 'test_dashboard.py').exists())
        self.assertEqual((self.target / 'test_media.py').read_text(), 'user modified fixture')

    def test_purge_data_requires_explicit_confirmation_flag(self):
        installer.install_code(self.target, self.manifest)
        config = Path(os.environ['XDG_CONFIG_HOME']) / 'boring-notch' / 'settings.json'
        config.parent.mkdir(parents=True); config.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'Use --yes'):
            installer.uninstall(self.target, purge_data=True, yes=False)
        self.assertTrue(self.target.is_dir())
        self.assertTrue(config.is_file())

    def test_explicit_purge_removes_only_boring_notch_data(self):
        installer.install_code(self.target, self.manifest)
        config = Path(os.environ['XDG_CONFIG_HOME']) / 'boring-notch' / 'settings.json'
        other = Path(os.environ['XDG_CONFIG_HOME']) / 'other-app' / 'settings.json'
        config.parent.mkdir(parents=True); config.write_text('{}')
        other.parent.mkdir(parents=True); other.write_text('{}')
        installer.uninstall(self.target, purge_data=True, yes=True)
        self.assertFalse(config.parent.exists())
        self.assertTrue(other.is_file())

    def test_target_must_be_below_home(self):
        with self.assertRaises(ValueError):
            installer.safe_target('/')


if __name__ == '__main__':
    unittest.main()
