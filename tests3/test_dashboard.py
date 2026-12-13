import unittest,tempfile
from pathlib import Path
from datetime import date
from unittest.mock import patch
import dashboard as d
import media

class DashboardTests(unittest.TestCase):
    def test_week_cross_year(self):
        w=d.week(date(2027,1,1)); self.assertEqual(w[0][1],date(2026,12,28)); self.assertEqual(w[-1][1],date(2027,1,3)); self.assertEqual([i for i,x in enumerate(w) if x[2]],[4])
    def test_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def write(name,values):
                p=root/name;p.mkdir()
                for k,v in values.items(): (p/k).write_text(v)
            write('BAT0',{'type':'Battery','capacity':'82','status':'Charging','scope':'System'})
            write('mouse',{'type':'Battery','capacity':'12','scope':'Device'})
            write('AC0',{'type':'Mains','online':'1'})
            self.assertEqual(d.read_battery(root),d.Battery(82,'Charging',True))
    def test_no_battery(self):
        with tempfile.TemporaryDirectory() as tmp: self.assertEqual(d.read_battery(tmp),d.Battery())
    def test_invalid_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'BAT0';p.mkdir();(p/'type').write_text('Battery');(p/'capacity').write_text('200');self.assertIsNone(d.read_battery(tmp).percent)
    def test_hit_controls(self):
        for x,action in zip(d.CONTROLS,('Previous','PlayPause','Next')): self.assertEqual(d.hit(x,158),('media',action))
        self.assertEqual(d.hit(569,12),('close',None)); self.assertEqual(d.hit(475,125),('pin',None))
    def test_seek_hit(self):
        self.assertEqual(d.hit(150,119),('seek',0));self.assertEqual(d.hit(256,119),('seek',.5));self.assertEqual(d.hit(362,119),('seek',1))
    def test_seek_mpris(self):
        track={'title':'Song','artist':'Artist'}; meta={'xesam:title':'Song','xesam:artist':['Artist'],'mpris:trackid':'/track/id','mpris:length':120_000_000}
        with patch.object(media,'match_player',return_value='org.mpris.MediaPlayer2.spotify'),patch.object(media,'getprop',side_effect=lambda s,p: True if p=='CanSeek' else meta),patch.object(media.subprocess,'run') as run:
            self.assertTrue(media.control(track,('SeekFraction',.5)))
            self.assertEqual(run.call_args.args[0][-4:],['SetPosition','ox','/track/id','60000000'])
            self.assertFalse(media.control(track,('SeekFraction',1.1)))
            self.assertFalse(media.control({'title':'Other'},('SeekFraction',.5)))
            self.assertEqual(run.call_count,1)
    def test_seek_unsupported(self):
        with patch.object(media,'match_player',return_value='org.mpris.MediaPlayer2.spotify'),patch.object(media,'getprop',return_value=False),patch.object(media.subprocess,'run') as run:
            self.assertFalse(media.control({'title':'Song'},('SeekFraction',.5)));run.assert_not_called()
