import os, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import installer

class MigratedBaselineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name) / 'app'
        self.target.mkdir()
        self.m = installer.load_manifest()
        self.src = Path(os.environ['BN_BASELINE_DIR'])
        for n in self.m['baseline_required']:
            shutil.copy2(self.src / n, self.target / n)
    def snap(self):
        return {p.name: (p.read_bytes(), p.stat().st_mode & 0o777) for p in self.target.iterdir() if p.is_file() and not p.is_symlink()}
    def test_runtime_only(self):
        before = self.snap()
        installer.install_code(self.target,self.m)
        self.assertTrue(installer.verify_installed(self.target,installer.read_install_mark(self.target)))
        installer.rollback_code(self.target)
        self.assertEqual(self.snap(), before)
    def test_stale_and_missing_helpers(self):
        optional = set(self.m['baseline'])-set(self.m['baseline_required'])
        for n in optional - {'README-v0.9.md'}:
            (self.target/n).write_text('earlier version: '+n)
        (self.target/'user-notes.txt').write_text('preserve')
        (self.target/'installer.py').write_text('previous local helper')
        before = self.snap()
        installer.install_code(self.target,self.m)
        mark=installer.read_install_mark(self.target)
        self.assertEqual((self.target/mark['backup']/'hashes.json').read_bytes(),before['hashes.json'][0])
        self.assertFalse((self.target/'patch_install.py').exists())
        installer.rollback_code(self.target)
        self.assertEqual(self.snap(), before)
    def test_core_modified_refused(self):
        (self.target/'motion.py').write_text('changed')
        before=self.snap()
        with self.assertRaisesRegex(ValueError,'motion.py'):
            installer.install_code(self.target,self.m)
        self.assertEqual(self.snap(),before)
        self.assertFalse((self.target/installer.INSTALL_MARK).exists())
    def test_core_missing_refused(self):
        (self.target/'palette.py').unlink()
        before=self.snap()
        with self.assertRaisesRegex(ValueError,'palette.py'):
            installer.install_code(self.target,self.m)
        self.assertEqual(self.snap(),before)
    def test_symlink_helper_refused(self):
        (self.target/'README.md').symlink_to(self.src/'README.md')
        with self.assertRaisesRegex(ValueError,'non-regular file'):
            installer.install_code(self.target,self.m)
        self.assertTrue((self.target/'README.md').is_symlink())
    def test_mid_copy_failure_restores_actual_files(self):
        (self.target/'README.md').write_text('stale docs')
        before=self.snap()
        copy=installer.atomic_copy
        def fail_once(src,dst,*a,**kw):
            if Path(src).parent==installer.HERE and Path(dst).name=='doctor.sh':
                raise OSError('injected copy failure')
            return copy(src,dst,*a,**kw)
        with patch.object(installer,'atomic_copy',side_effect=fail_once):
            with self.assertRaisesRegex(OSError,'injected'):
                installer.install_code(self.target,self.m)
        self.assertEqual(self.snap(),before)
    def test_uninstall_preserves_stale_backup(self):
        (self.target/'README.md').write_text('user docs')
        installer.install_code(self.target,self.m)
        mark=installer.read_install_mark(self.target)
        with patch.object(installer,'service_marker_path',return_value=self.target/'none'),patch.object(installer,'service_paths',return_value={k:self.target/('none-'+k) for k in ('ui','menu','desktop','audio')}):
            installer.uninstall(self.target)
        self.assertEqual((self.target/mark['backup']/'README.md').read_text(),'user docs')

if __name__=='__main__':unittest.main()
