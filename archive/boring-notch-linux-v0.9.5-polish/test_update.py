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
        for version,name in [('v0.7','boring-notch-linux-v0.7-system.zip'),('v0.7.1','boring-notch-linux-v0.7.1-media-sync.zip'),('v0.8','boring-notch-linux-v0.8-shelf.zip'),('v0.9','boring-notch-linux-v0.9-managed.zip')]:
            archive=Path(__import__('os').environ.get('BN_PREVIOUS_ZIPS',str(p.HERE.parent)))/name
            if not archive.is_file():self.skipTest('Set BN_PREVIOUS_ZIPS to directory containing previous release archives')
            with self.subTest(version=version),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);self.base(root,archive);self.assertTrue(p.matches(root,p.HASH['bases'][version]))
                (root/'unrelated').write_text('keep');p.apply(root);self.assertTrue(p.matches(root,p.HASH['new']));p.apply(root)
                p.apply(root,True);self.assertTrue(p.matches(root,p.HASH['bases'][version]));self.assertTrue(p.absent(root,set(p.FILES)-set(p.HASH['bases'][version])));self.assertEqual((root/'unrelated').read_text(),'keep')
    def test_v09_managed_rollback_preserves_service_marker(self):
        import os
        archive=Path(os.environ.get('BN_PREVIOUS_ZIPS',str(p.HERE.parent)))/'boring-notch-linux-v0.9-managed.zip'
        if not archive.is_file(): self.skipTest('v0.9 archive missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'installation';root.mkdir();self.base(root,archive)
            with patch.dict(os.environ,{'XDG_CONFIG_HOME':str(Path(tmp)/'config')}):
                mark=p.config_dir()/'service-install.json';mark.parent.mkdir(parents=True);data=json.dumps({'root':str(root),'fixture':'unchanged'});mark.write_text(data)
                p.apply(root);self.assertEqual(mark.read_text(),data)
                p.apply(root,True);self.assertTrue(p.matches(root,p.HASH['bases']['v0.9']));self.assertEqual(mark.read_text(),data)
    def test_reject_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'notch.py').write_text('custom')
            with self.assertRaises(ValueError):p.apply(root)
            self.assertEqual((root/'notch.py').read_text(),'custom');self.assertEqual(list(root.iterdir()),[root/'notch.py'])
    def test_refuse_active(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'active',return_value=True):
            with self.assertRaisesRegex(ValueError,'Close the running notch'):p.apply(Path(tmp))
