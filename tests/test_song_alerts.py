import unittest
from unittest.mock import patch
from gi.repository import GLib
from settings import Settings
from notices import History
from inbox import Inbox
from motion import NotchMotion
from song_alerts import spotify_tracks

class Reply:
    def return_value(self,_):pass

class TrackAlerts(unittest.TestCase):
    def setUp(self):
        self.box=Inbox(Settings(ephemeral=True),History())
        self.box.owner=':1.2'
        self.tracks=spotify_tracks([dict(service='org.mpris.MediaPlayer2.spotify',title='One & Two',artist='Artist',status='Playing')])

    def send(self,app='Spotify',summary='One &amp; Two',body='Artist',**hints):
        data={k:GLib.Variant('s',v) for k,v in hints.items()}
        msg=GLib.Variant('(ususssasa{sv}i)',(14,app,0,'',summary,body,[],data,2500))
        with patch('inbox.time.monotonic',return_value=10):
            self.box.receive(None,':1.2',None,None,'Notify',msg,Reply())

    def update(self,now=11,tracks=None):
        self.box.songs.update(self.tracks if tracks is None else tracks,now,self.box.accept)

    def check_filtered(self):
        self.assertFalse(self.box.pending)
        self.assertFalse(self.box.history.entries)
        self.assertFalse(self.box.songs.waiting)
        self.assertEqual(self.box.songs.filtered,1)

    def test_flatpak(self):
        self.update(9)
        self.send('Application',**{'desktop-entry':'com.spotify.Client.desktop'})
        self.check_filtered()

    def test_late_metadata(self):
        self.send()
        self.assertFalse(self.box.pending)
        self.update()
        self.check_filtered()

    def test_delayed_notification(self):
        self.update(8)
        self.update(9,())
        self.send('com.spotify.Client','Artist — ONE & TWO','')
        self.check_filtered()

    def test_category(self):
        self.send(category='music')
        self.check_filtered()

    def test_nonmusic_spotify(self):
        self.send(summary='Your account',body='Settings changed')
        self.update(12)
        self.assertEqual(self.box.pending[0].detail,'Settings changed')

    def test_other_apps(self):
        self.update(9)
        self.send('ChatGPT')
        self.assertEqual(self.box.pending[0].app,'ChatGPT')

    def test_private(self):
        self.box.prefs.toggle('private_notices')
        self.send()
        self.update()
        self.check_filtered()

    def test_music_banner(self):
        motion=NotchMotion()
        motion.observe({'title':'Previous','status':'Playing'},9)
        motion.observe({'title':'One & Two','artist':'Artist','status':'Playing'},10)
        self.send()
        self.update()
        self.check_filtered()
        self.assertGreater(motion.song_until,10)
