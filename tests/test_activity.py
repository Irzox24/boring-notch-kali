import unittest,tempfile
from pathlib import Path
from activity import Changes,brightness,metrics
from settings import DEFAULTS
from system_state import SystemState,Sink
from focus import Pomodoro
from media import choose,PREFIX
from motion import Tween,input_rows

class RC5(unittest.TestCase):
    def test_brightness(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            self.assertIsNone(brightness(root))
            dev=root/'panel';dev.mkdir()
            (dev/'brightness').write_text('110')
            (dev/'max_brightness').write_text('200')
            self.assertEqual(brightness(root),55)
            (dev/'max_brightness').write_text('0')
            self.assertIsNone(brightness(root))

    def test_events(self):
        c=Changes()
        def read(vol,light,bt=False,mute=False,**prefs):
            sinks=(Sink('speaker','Speaker',vol,mute,False),)
            if bt:sinks+=(Sink('bluez','Headphones',30,False,True),)
            return list(c.observe(SystemState(sinks=sinks,default='speaker',audio_ok=True),light,{**DEFAULTS,**prefs}))
        self.assertEqual(read(30,50),[])
        self.assertEqual(read(30,55),[('Brightness',55)])
        self.assertEqual(read(32,55),[('Volume',32)])
        self.assertEqual(read(32,55,True),[('Bluetooth connected','Headphones')])
        self.assertEqual(read(32,55,True,True),[('Muted',0)])
        self.assertEqual(read(34,65,bluetooth=False,volume_hud=False,brightness_hud=False),[])
        self.assertEqual(read(34,65),[])

    def test_monitor(self):
        self.assertEqual(metrics((0,10,3,100,50,0,0),(2,110,73,100,60,4096,2048)),(30,40,2,1))

    def test_intervals(self):
        f=Pomodoro();f.enabled=True;f.toggle(0)
        for n in range(1,5):
            self.assertTrue(f.tick(f.deadline))
            self.assertEqual(f.minutes,15 if n==4 else 5)
            self.assertEqual(f.rounds,n)
            self.assertTrue(f.tick(f.deadline))
            self.assertEqual((f.minutes,f.phase),(25,'Focus'))
        f.reset()
        self.assertEqual((f.rounds,f.state),(0,'Ready'))

    def test_player(self):
        a={'service':PREFIX+'spotify','status':'Playing'}
        b={'service':PREFIX+'firefox.instance134','status':'Paused'}
        self.assertIs(choose([a,b],a,'Firefox'),b)
        self.assertIs(choose([a,b],b,'VLC'),a)

    def test_easing_and_scale(self):
        t=Tween();t.natural=True;t.retarget(1,0,1)
        points=[t.sample(i/100) for i in range(101)]
        self.assertEqual(sorted(points),points)
        self.assertEqual(points[-1],1)
        for z in (.85,.9,1,1.1,1.25):
            w=round(600*z)
            for x,y,width,h in input_rows(w,w,round(190*z),z,20):
                self.assertTrue(0<=x<x+width<=w)

    def test_updates(self):
        from updates import compare
        tags=[{'tag_name':'v1.0.0-rc3'},{'tag_name':'v2.0.0','draft':True}]
        self.assertTrue(compare(tags,'1.0.0-rc5').startswith('No newer'))
        tags.append({'tag_name':'v1.0.0'})
        self.assertTrue(compare(tags,'1.0.0-rc5').startswith('Update available'))
