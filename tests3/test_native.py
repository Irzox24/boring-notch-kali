import math,random,struct,time,unittest
import audio_bridge as bridge
from spectrum_native import GstFFT
from mpris_watch import track
from media import choose

class Optimization(unittest.TestCase):
    def test_native_parity(self):
        rng=random.Random(20261214)
        frames=[rng.randbytes(4096) for _ in range(12)] + [bytes(4096)]
        for f in (50,70,100,440,1000,4000,8000,12000,13900):
            frames.append(struct.pack('<2048h',*(int(3200*math.sin(i*math.tau*f/48000)) for i in range(2048))))
        fft=GstFFT(bridge.HANN,bridge.EDGES)
        try:
            for data in frames:
                self.assertEqual(bridge.spectrum(data),fft(data))
            with self.assertRaises(ValueError): fft(b"")
        finally:
            fft.close()

    def test_distinct_players(self):
        p=dict(Metadata={'xesam:title':'Example','xesam:artist':['Test']},CanControl=True,Shuffle=False,LoopStatus='Playlist',PlaybackStatus='Playing')
        a,b=track('a',p),track('b',p)
        self.assertEqual(choose([a,b],b)['service'],'b')
        self.assertIs(b['shuffle'],False)
        self.assertEqual(b['repeat'],'Playlist')
        p.update(CanControl=False)
        self.assertIsNone(track('a',p)['repeat'])

    def test_revisions(self):
        state=bridge.State()
        a=state.get(True)
        state.set_audio('live','fixture.monitor',[.2]*16)
        self.assertNotEqual(state.get(True)['rev'],a['rev'])
        meta=state.get(False)
        state.set_audio('live','fixture.monitor',[.3]*16)
        self.assertEqual(state.get(False)['rev'],meta['rev'])
        state.publish([{'title':'Test'}])
        self.assertNotEqual(state.get(False)['rev'],meta['rev'])
