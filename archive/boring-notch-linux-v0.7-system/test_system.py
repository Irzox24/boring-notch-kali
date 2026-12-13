import json, os, tempfile, unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
import agenda, dashboard, media, system_state as s


def calendar(*events):
    return 'BEGIN:VCALENDAR\nVERSION:2.0\n'+'\n'.join('BEGIN:VEVENT\n'+e+'\nEND:VEVENT' for e in events)+'\nEND:VCALENDAR\n'

class AgendaTests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d: self.assertEqual(agenda.read_agenda(Path(d)/'missing.ics').status,'missing')
    def test_empty(self): self.assertEqual(agenda.parse(calendar()).status,'ready')
    def test_timed(self):
        a=agenda.parse(calendar('SUMMARY:Meeting\nDTSTART:20261210T140000\nDTEND:20261210T150000')); self.assertEqual(a.status,'ready'); self.assertEqual(a.on(date(2026,12,10))[0].label(date(2026,12,10)),'14:00'); self.assertFalse(a.on(date(2026,12,11)))
    def test_all_day_exclusive(self):
        a=agenda.parse(calendar('SUMMARY:Holiday\nDTSTART;VALUE=DATE:20261210\nDTEND;VALUE=DATE:20261212')); self.assertTrue(a.on(date(2026,12,11))); self.assertFalse(a.on(date(2026,12,12)))
    def test_midnight_end_and_instant(self):
        a=agenda.parse(calendar('SUMMARY:Overnight\nDTSTART:20261209T230000\nDTEND:20261210T000000','SUMMARY:Instant\nDTSTART:20261210T000000')); self.assertEqual([e.title for e in a.on(date(2026,12,10))],['Instant'])
    def test_timezone(self):
        a=agenda.parse(calendar('SUMMARY:UTC\nDTSTART:20261210T120000Z','SUMMARY:Jakarta\nDTSTART;TZID=Asia/Jakarta:20261210T190000')); self.assertEqual(a.status,'ready'); self.assertEqual(a.events[0].start,a.events[1].start)
    def test_partial_and_cancelled(self):
        a=agenda.parse(calendar('SUMMARY:Repeated\nDTSTART:20261210T120000\nRRULE:FREQ=DAILY','SUMMARY:Bad\nDTSTART:bad','SUMMARY:Cancelled\nSTATUS:CANCELLED\nDTSTART:20261210T120000','SUMMARY:Good\nDTSTART:20261210T120000')); self.assertEqual(a.status,'partial'); self.assertEqual(a.skipped,2); self.assertEqual([e.title for e in a.events],['Good'])
    def test_fold_alarm_and_escape(self):
        a=agenda.parse(calendar('SUMMARY:Team\\, sched\n ule\nDTSTART:20261210T120000\nBEGIN:VALARM\nSUMMARY:Not this\nEND:VALARM')); self.assertEqual(a.events[0].title,'Team, schedule')
    def test_invalid_and_size(self):
        self.assertEqual(agenda.parse('not a calendar').status,'invalid')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.ics'; p.write_bytes(b'x'*(agenda.MAX_BYTES+1)); self.assertEqual(agenda.read_agenda(p).status,'invalid')

class SystemTests(unittest.TestCase):
    def setUp(self):
        self.sinks=(s.Sink('bluez_output.1','Headphones',55,False,True),s.Sink('alsa_output.1','Speakers',30,False,False))
    def test_parse_sinks(self):
        raw=json.dumps([{'name':'bluez_output.1','description':'Headphones','mute':True,'volume':{'front-left':{'value_percent':'50%'},'front-right':{'value_percent':'60%'}}}]); a=s.parse_sinks(raw)[0]; self.assertEqual(a.volume,55);self.assertTrue(a.bluetooth and a.muted)
    def test_missing_audio(self):
        with patch.object(s,'call',return_value=None): self.assertEqual(s.read_audio(),((),'',False))
    def test_next_sink(self):
        a=s.SystemState(sinks=self.sinks,default=self.sinks[0].name,audio_ok=True);self.assertEqual(a.next_sink(),self.sinks[1]);self.assertEqual(a.current(),self.sinks[0])
    def test_volume(self):
        with patch.object(s,'read_audio',return_value=(self.sinks,self.sinks[0].name,True)),patch.object(s,'call',return_value='') as run:
            self.assertTrue(s.audio_action('volume_up',self.sinks[0].name));run.assert_called_with('pactl','set-sink-volume',self.sinks[0].name,'60%')
            self.assertFalse(s.audio_action('volume_down','stale')); self.assertEqual(run.call_count,1)
    def test_volume_cap(self):
        high=s.Sink('out','out',100,False,False)
        with patch.object(s,'read_audio',return_value=((high,),'out',True)),patch.object(s,'call') as run: self.assertFalse(s.audio_action('volume_up','out'));run.assert_not_called()
    def test_mute_and_switch(self):
        with patch.object(s,'read_audio',return_value=(self.sinks,self.sinks[0].name,True)),patch.object(s,'call',return_value='') as run:
            self.assertTrue(s.audio_action('mute',self.sinks[0].name));run.assert_called_with('pactl','set-sink-mute',self.sinks[0].name,'toggle')
            self.assertTrue(s.audio_action('output',self.sinks[1].name));run.assert_called_with('pactl','set-default-sink',self.sinks[1].name)
            self.assertFalse(s.audio_action('output','not-present'))
    def test_hit_tabs(self):
        self.assertEqual(dashboard.hit(83,18),('tab','audio'));self.assertEqual(dashboard.hit(470,74),('day',1));self.assertEqual(dashboard.hit(470,103,'audio'),('output',None));self.assertEqual(dashboard.hit(553,158,'audio'),('volume_up',None))
    def test_shuffle_and_repeat(self):
        track={'title':'Song','artist':'Artist'}
        with patch.object(media,'match_player',return_value='org.mpris.MediaPlayer2.spotify'),patch.object(media,'getprop',side_effect=lambda service,p:{'CanControl':True,'Shuffle':False,'LoopStatus':'Playlist'}[p]),patch.object(media.subprocess,'run') as run:
            self.assertEqual(s.media_flags(track),(False,'Playlist'))
            self.assertTrue(media.control(track,'ShuffleToggle'));self.assertEqual(run.call_args.args[0][-3:],['Shuffle','b','true'])
            self.assertTrue(media.control(track,'RepeatCycle'));self.assertEqual(run.call_args.args[0][-3:],['LoopStatus','s','Track'])
    def test_unavailable_flags(self):
        with patch.object(media,'match_player',return_value='org.mpris.MediaPlayer2.spotify'),patch.object(media,'getprop',return_value=None),patch.object(media.subprocess,'run') as run:
            self.assertFalse(media.control({'title':'Song'},'ShuffleToggle'));run.assert_not_called()

if __name__=='__main__':unittest.main(verbosity=2)
