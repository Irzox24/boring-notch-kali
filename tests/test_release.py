import hashlib
import json
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / 'app'


class TestRelease(unittest.TestCase):
    def test_manifest(self):
        files = json.loads((APP / 'manifest.json').read_text())['files']
        self.assertEqual(files, {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in APP.iterdir() if p.is_file() and p.name != 'manifest.json'})

    def test_metadata(self):
        meta = json.loads((APP / 'version.json').read_text())
        self.assertEqual(meta['version'], json.loads((APP / 'manifest.json').read_text())['version'])
        self.assertEqual(meta['display_version'], 'v' + meta['version'])
        self.assertEqual(meta['channel'], 'stable')

    def test_no_local_migration(self):
        for name in ('switch_release.py', 'install.sh', 'rollback.sh'):
            self.assertFalse((APP / name).exists())
