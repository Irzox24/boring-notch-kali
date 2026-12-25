import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from shelf import Shelf,local_path,uri_for,MAX_ITEMS
from notices import History,SystemNotices,DesktopTasks
from dashboard import Battery,hit
from system_state import SystemState,Sink

class ShelfTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.file=self.root/'state'/'shelf.json';self.s=Shelf(self.file)
    def tearDown(self):self.tmp.cleanup()
    def test_uri_roundtrip(self):
        for name in ('A B.txt','é%?#.pdf','folder/sub'):
            p=str(self.root/name);self.assertEqual(local_path(uri_for(p)),p)
    def test_reject_nonlocal(self):
        for uri in ('https://example.org/a','file://other/a','smb://host/share/a','file:relative','file:///','file:///tmp/a%00b','file:///tmp/a%0Ab','file:///tmp/a?q=1','file:///tmp/a#b','file:///tmp/'+('a'*4097)):
            self.assertIsNone(local_path(uri),uri)
        self.assertEqual(local_path('file://localhost/tmp/example'),'/tmp/example')
    def test_add_and_persist(self):
        p=self.root/'report file.txt';p.write_text('unchanged')
        self.assertEqual(self.s.add([p.as_uri(),p.as_uri(),'http://example.org'])[0],1)
        self.assertEqual(Shelf(self.file).items,(str(p),));self.assertEqual(self.file.stat().st_mode&0o777,0o600)
        self.assertTrue(self.s.remove(0));self.assertEqual(Shelf(self.file).items,());self.assertEqual(p.read_text(),'unchanged')
    def test_duplicates(self):
        uri=(self.root/'a').as_uri();self.s.add([uri]);self.assertEqual(self.s.add([uri]),(0,'Already on Shelf',True))
    def test_limit(self):
        self.s.add([(self.root/str(i)).as_uri() for i in range(100)]);self.assertEqual(len(self.s.items),MAX_ITEMS);self.assertEqual(self.s.pages(),22)
        self.assertEqual(len(self.s.visible(21)),1);self.assertFalse(self.s.add([(self.root/'extra').as_uri()])[2])
    def test_reject_invalid_no_file(self):
        self.assertFalse(self.s.add(['https://example.org'])[2]);self.assertFalse(self.file.exists())
    def test_failed_save_keeps_existing(self):
        uri=(self.root/'a').as_uri();self.s.add([uri]);before=self.s.items
        with patch('shelf.os.replace',side_effect=OSError):self.assertFalse(self.s.add([(self.root/'b').as_uri()])[2]);self.assertFalse(self.s.remove(0))
        self.assertEqual(self.s.items,before);self.assertEqual(Shelf(self.file).items,before)
    def test_invalid_store(self):
        self.file.parent.mkdir();self.file.write_text('bad');self.assertTrue(Shelf(self.file).error)
    def test_hit(self):
        self.assertEqual(hit(124,18),('tab','shelf'));self.assertEqual(hit(165,18),('tab','notices'))
        self.assertEqual(hit(100,98,'shelf'),('shelf_item',1));self.assertEqual(hit(490,128,'shelf'),('shelf_folder',2));self.assertEqual(hit(550,70,'shelf'),('shelf_remove',0));self.assertEqual(hit(550,170,'shelf'),('shelf_page',1));self.assertEqual(hit(540,170,'notices'),('notice_clear',None))
    def test_missing_reference(self):
        path=self.root/'missing';self.assertEqual(self.s.add([path.as_uri()])[0],1);self.assertFalse(path.exists());self.assertTrue(self.s.remove(0))

class NoticeTests(unittest.TestCase):
    def test_history_bound(self):
        h=History()
        for i in range(50):h.add(str(i),'detail')
        self.assertEqual(len(h.entries),30);self.assertEqual(h.entries[0].title,'49');h.clear();self.assertFalse(h.entries)
    def test_no_initial_alert(self):
        n=SystemNotices();self.assertFalse(n.observe(SystemState(battery=Battery(10,'Discharging',False))))
    def test_power_changes_and_low_hysteresis(self):
        n=SystemNotices();read=lambda v,p:n.observe(SystemState(battery=Battery(v,'Charging' if p else 'Discharging',p)))
        self.assertFalse(read(30,False));self.assertEqual(read(15,False)[0][0],'Low battery');self.assertFalse(read(14,False));self.assertFalse(read(17,False));self.assertFalse(read(14,False));self.assertEqual(read(14,True)[0][0],'Power connected');self.assertEqual([x[0] for x in read(14,False)],['Power disconnected','Low battery'])
    def test_audio_output_change(self):
        n=SystemNotices();s=(Sink('a','Speaker',50,False,False),Sink('b','Bluetooth',50,False,True));read=lambda d:n.observe(SystemState(sinks=s,default=d,audio_ok=True))
        self.assertFalse(read('a'));self.assertFalse(read('a'));self.assertEqual(read('b'),[('Audio output changed','Bluetooth audio')]);self.assertFalse(read('b'))
    def test_opt_in_and_folder_only(self):
        h=History();event=h.add('Test','Detail')
        with patch('notices.subprocess.run') as run,patch('notices.shutil.which',return_value='/usr/bin/notify-send'):
            run.return_value.returncode=0;t=DesktopTasks(False);t.notify(event);t.open_folder('/tmp/file.sh');t.close();t.thread.join(2)
            self.assertEqual(run.call_count,1);self.assertEqual(run.call_args.args[0],['xdg-open','/tmp'])
            t=DesktopTasks(True);t.notify(event);t.close();t.thread.join(2);self.assertEqual(run.call_args.args[0][-2:],['Test','Detail'])
    def test_busctl_fallback(self):
        with patch('notices.subprocess.run') as run,patch('notices.shutil.which',return_value=None):
            run.return_value.returncode=0;t=DesktopTasks(True);t.notify(History().add('Test','Detail'));t.close();t.thread.join(2)
            self.assertEqual(run.call_args.args[0][-8:],['Boring Notch','0','','Test','Detail','0','0','4000'])
