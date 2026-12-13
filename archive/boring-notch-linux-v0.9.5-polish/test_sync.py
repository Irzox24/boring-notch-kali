import threading, time, unittest
from unittest.mock import patch
import media
import system_state as s

TRACK={'title':'Song','artist':'Artist','status':'Playing'}

def until(fn,seconds=2):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if fn(): return True
        time.sleep(.01)
    return bool(fn())

class SyncTests(unittest.TestCase):
    def test_refresh_during_slow_system_read(self):
        client=s.SystemClient(); started=threading.Event(); release=threading.Event()
        state=[False,'None']
        def slow():
            started.set(); release.wait(3); return (), '', False
        with patch.object(s,'read_audio',side_effect=slow),patch.object(s,'media_flags',side_effect=lambda _:tuple(state)):
            client.start()
            try:
                self.assertTrue(started.wait(1))
                client.read(TRACK)
                self.assertTrue(until(lambda:client.read(TRACK).shuffle is False))
                state[:]=[True,'Track']; client.refresh_media()
                self.assertTrue(until(lambda:client.read(TRACK).repeat=='Track' and client.read(TRACK).shuffle is True,.8))
                release.set(); self.assertTrue(until(lambda:client.read(TRACK).shuffle is True))
            finally:
                release.set(); client.close(); client.thread.join(3); client.media_thread.join(3)
    def test_external_change_without_click(self):
        client=s.SystemClient(); state=[False,'None']
        with patch.object(s,'media_flags',side_effect=lambda _:tuple(state)):
            client.media_thread.start()
            try:
                client.read(TRACK); self.assertTrue(until(lambda:client.read(TRACK).shuffle is False))
                state[:]=[True,'Playlist']
                self.assertTrue(until(lambda:client.read(TRACK).repeat=='Playlist'))
                # No active track: don't retain previous state.
                client.read({}); self.assertTrue(until(lambda:client.read({}).shuffle is None))
            finally: client.close(); client.media_thread.join(3)
    def test_success_triggers_readback_not_optimism(self):
        client=media.Client(); event=threading.Event(); client.on_control=event.set
        with patch.object(media,'control',return_value=True):
            worker=threading.Thread(target=client.commands);worker.start()
            try:
                client.send(TRACK,'ShuffleToggle');self.assertTrue(event.wait(1))
            finally:client.close();worker.join(2)
    def test_failed_command_does_not_signal_success(self):
        client=media.Client(); event=threading.Event(); called=threading.Event();client.on_control=event.set
        def fail(*_): called.set();return False
        with patch.object(media,'control',side_effect=fail):
            worker=threading.Thread(target=client.commands);worker.start()
            try:
                client.send(TRACK,'RepeatCycle');self.assertTrue(called.wait(1));self.assertFalse(event.wait(.15))
            finally:client.close();worker.join(2)
    def test_discard_old_track_result(self):
        client=s.SystemClient(); started=threading.Event(); release=threading.Event()
        other={'title':'Different','artist':'Artist','status':'Playing'}
        def flags(track):
            if track==TRACK: started.set(); release.wait(2);return True,'Track'
            return False,'None'
        with patch.object(s,'media_flags',side_effect=flags):
            client.read(TRACK);client.media_thread.start()
            try:
                self.assertTrue(started.wait(1));client.read(other);release.set()
                self.assertTrue(until(lambda:client.read(other).track_key==s.key(other)))
                self.assertIs(client.read(other).shuffle,False)
            finally:release.set();client.close();client.media_thread.join(3)

if __name__=='__main__':unittest.main(verbosity=2)
