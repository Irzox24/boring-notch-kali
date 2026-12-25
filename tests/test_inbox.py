import unittest
from gi.repository import GLib
from settings import Settings
from notices import History
from inbox import Inbox,parse

def payload(app='ChatGPT',ident=12,summary='Reply',body='<b>One</b> &amp; two'):
    return GLib.Variant('(ususssasa{sv}i)',(ident,app,0,'dialog-information',summary,body,['default','Open'],{},3000))

class TestInbox(unittest.TestCase):
    def setUp(self):
        self.history=History()
        self.prefs=Settings(ephemeral=True)
        self.box=Inbox(self.prefs,self.history)

    def test_content(self):
        n=parse(payload())
        self.assertEqual(n.title,'ChatGPT • Reply')
        self.assertEqual(n.detail,'One & two')
        self.assertTrue(n.action)
        self.assertIsNone(parse(payload('Boring Notch')))

    def test_private(self):
        n=parse(payload(),True)
        self.assertEqual(n.title,'ChatGPT')
        self.assertNotIn('Reply',str(n))
        self.assertNotIn('One',str(n))

    def test_replace(self):
        self.box.accept(parse(payload()))
        self.box.accept(parse(payload(body='Updated')))
        self.assertEqual(len(self.history.entries),1)
        self.assertEqual(len(self.box.pending),1)
        self.assertEqual(self.box.pending[0].detail,'Updated')

    def test_mute_and_limit(self):
        self.prefs.save(dict(self.prefs.values,muted_apps=['ChatGPT']))
        self.box.accept(parse(payload()))
        self.assertFalse(self.history.entries)
        for i in range(50):self.box.accept(parse(payload('Test',i)))
        self.assertEqual(len(self.box.pending),30)
        self.assertEqual(len(self.history.entries),30)

    def test_sender_and_dnd(self):
        class Reply:
            def return_value(self,_):pass
        self.box.owner=':1.10'
        def send(sender):self.box.receive(None,sender,None,None,'Notify',payload(),Reply())
        send(':1.11')
        self.assertFalse(self.history.entries)
        self.box.inhibited=True
        send(':1.10')
        self.assertFalse(self.history.entries)
        self.prefs.toggle('respect_dnd')
        send(':1.10')
        self.assertEqual(len(self.history.entries),1)
