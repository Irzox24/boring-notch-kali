import json, tempfile, time, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
import media

class MediaTests(unittest.TestCase):
    def test_normalize(self):
        d=media.normalize({'version':'0.2.0','bands':[float('nan'),-1,2]+[.25]*13,'media':[{}, {'title':'song'}],'audioState':'live'})
        self.assertEqual(d['bands'][:3],[0,0,1]); self.assertEqual(d['media'],[{'title':'song'}])
    def test_bad_version(self):
        with self.assertRaises(ValueError): media.normalize({'version':'x'})
    def test_invalid_bands(self):
        self.assertEqual(media.normalize({'version':'0.2.0','bands':[]})['bands'],[0]*16)
    def test_choose_playing(self):
        paused={'title':'a','status':'Paused'}; playing={'title':'b','status':'Playing'}
        self.assertEqual(media.choose([paused,playing],paused),playing)
    def test_choose_stable(self):
        a={'title':'a','status':'Playing'}; b={'title':'b','status':'Playing'}
        self.assertEqual(media.choose([a,b],b),b)
    def test_stamp(self):
        self.assertEqual(media.stamp(135_000_000),'2:15'); self.assertEqual(media.stamp(None),'--:--')
    def test_artist(self): self.assertEqual(media.artist_string(['A','B']),'A, B')
    def test_match(self):
        def prop(service,name):
            return {'xesam:title':'Song','xesam:artist':['Artist']} if name=='Metadata' else ('Playing' if service.endswith('spotify') else 'Paused')
        with patch.object(media,'run',return_value='org.mpris.MediaPlayer2.spotify x\norg.mpris.MediaPlayer2.other x'),patch.object(media,'getprop',side_effect=prop):
            self.assertEqual(media.match_player({'title':'Song','artist':'Artist','status':'Playing'}),'org.mpris.MediaPlayer2.spotify')
            self.assertIsNone(media.match_player({'title':'Song','artist':'Artist','status':'Stopped'}))
    def test_control_invalid(self): self.assertFalse(media.control({'title':'Song'},'Quit'))
    def test_art(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'cover.png'; p.write_bytes(b'abc'); self.assertEqual(media.fetch_art(p.as_uri()),b'abc')
        self.assertEqual(media.fetch_art('ftp://localhost/test'),b'')
    def test_poll_bridge(self):
        seen=[]
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path,self.headers.get('X-Boring-Notch')))
                data=json.dumps({'version':'0.2.0','bands':[.5]*16,'audioState':'live','media':[{'title':'song','artist':'A','status':'Playing'}]}).encode()
                self.send_response(200);self.end_headers();self.wfile.write(data)
            def log_message(self,*_): pass
        s=HTTPServer(('127.0.0.1',0),Handler); t=threading.Thread(target=s.serve_forever,daemon=True); t.start()
        client=None
        try:
            with patch.object(media,'URL',f'http://127.0.0.1:{s.server_port}/state?audio='):
                client=media.Client();client.start(); deadline=time.monotonic()+3
                while time.monotonic()<deadline and not any('audio=1' in p for p,h in seen): time.sleep(.04)
                (track,bands,audio,online),_=client.read()
                self.assertEqual(track['title'],'song'); self.assertEqual(bands,[.5]*16); self.assertTrue(online)
                self.assertIn(('/state?audio=0','0.2'),seen); self.assertIn(('/state?audio=1','0.2'),seen)
                client.close(); [x.join(2) for x in client.threads]
        finally:
            if client: client.close()
            s.shutdown(); s.server_close();t.join(2)
if __name__=='__main__': unittest.main(verbosity=2)
