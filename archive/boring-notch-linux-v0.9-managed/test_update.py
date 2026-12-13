import json, shutil, tempfile, unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_install as p

class UpdateTests(unittest.TestCase):
    def base(self,root,zip_path):
        with zipfile.ZipFile(zip_path) as z:
            for n in p.FILES:
                match=[x for x in z.namelist() if x.rsplit('/',1)[-1]==n]
                if match:(root/n).write_bytes(z.read(match[0]))
    def test_real_archives(self):
        for version,name in [('v0.7','boring-notch-linux-v0.7-system.zip'),('v0.7.1','boring-notch-linux-v0.7.1-media-sync.zip'),('v0.8','boring-notch-linux-v0.8-shelf.zip')]:
            archive=Path(__import__('os').environ.get('BN_PREVIOUS_ZIPS',str(p.HERE.parent)))/name
            if not archive.is_file():self.skipTest('Set BN_PREVIOUS_ZIPS to directory containing previous release archives')
            with self.subTest(version=version),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);self.base(root,archive);self.assertTrue(p.matches(root,p.HASH['bases'][version]))
                (root/'unrelated').write_text('keep');p.apply(root);self.assertTrue(p.matches(root,p.HASH['new']));p.apply(root)
                p.apply(root,True);self.assertTrue(p.matches(root,p.HASH['bases'][version]));self.assertTrue(p.absent(root,set(p.FILES)-set(p.HASH['bases'][version])));self.assertEqual((root/'unrelated').read_text(),'keep')
    def test_reject_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'notch.py').write_text('custom')
            with self.assertRaises(ValueError):p.apply(root)
            self.assertEqual((root/'notch.py').read_text(),'custom');self.assertEqual(list(root.iterdir()),[root/'notch.py'])
    def test_refuse_active(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'active',return_value=True):
            with self.assertRaisesRegex(ValueError,'Close the running notch'):p.apply(Path(tmp))
