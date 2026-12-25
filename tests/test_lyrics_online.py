"""Offline fixtures for the LRCLIB text API. Never play or request music."""
from collections import OrderedDict
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
import lyrics_online as api


class OnlineTests(unittest.TestCase):
    def setUp(self):
        state=patch.multiple(api,_CURL=False,_cache=OrderedDict(),_next_request=0.,_retry_after=0.)
        state.start()
        self.addCleanup(state.stop)
        self.row=dict(id=9,artistName='Demo',trackName='Fixture',duration=180,
                      syncedLyrics='[00:00]A\n[00:04]B',plainLyrics='A\nB',hasSyncedLyrics=True)
        self.key=('Fixture','Demo',180)

    def test_only_spotify_with_metadata(self):
        data=dict(length=179_991_000, service='org.mpris.MediaPlayer2.spotify')
        self.assertEqual(api.signature(data,self.key[:2]),self.key)
        for change in (dict(length=None),dict(length=0),dict(length=4e9),
                       dict(service='org.mpris.MediaPlayer2.spotifyFake'),dict(service='')):
            self.assertIsNone(api.signature({**data,**change},self.key[:2]))
        for pair in [('Song',''),('Title\n','Test'),None,('a'*301,'B')]:
            self.assertIsNone(api.signature(data,pair))

    def test_request_privacy_and_size_bound(self):
        with patch.object(api,'HTTPSConnection') as conn:
            response=conn.return_value.getresponse.return_value.__enter__.return_value
            response.status=200
            response.headers.get_content_type.return_value='application/json'
            response.read.return_value=b'{}'
            params=dict(track_name='A & B ♡',artist_name='D #2',duration=180)
            self.assertEqual(api._get('get',params,threading.Event()),{})
            conn.assert_called_once_with('lrclib.net',timeout=4)
            call=conn.return_value.request.call_args
            self.assertEqual(call.args[0],'GET')
            url=urlsplit(call.args[1])
            self.assertEqual(url.path,'/api/get')
            self.assertEqual(parse_qs(url.query),{k:[str(v)] for k,v in params.items()})
            self.assertEqual(set(call.kwargs['headers']),{'User-Agent','Accept'})
            response.read.assert_called_with(api._MAX_RESPONSE+1)

    def test_no_redirects_and_rate_limit(self):
        with patch.object(api,'HTTPSConnection') as conn:
            response=conn.return_value.getresponse.return_value.__enter__.return_value
            response.status=429
            response.getheader.return_value='60'
            start=time.monotonic()
            self.assertEqual(api.lookup(*self.key),(None,'offline'))
            self.assertGreaterEqual(api._retry_after,start+60)
            self.assertEqual(api.lookup(*self.key),(None,'offline'))
            self.assertEqual(conn.call_count,1)
            api._retry_after=api._next_request=0
            response.status=302
            self.assertEqual(api.lookup(*self.key),(None,'offline'))
            self.assertEqual(conn.call_count,2)
            response.read.assert_not_called()

    def test_match_versions_and_artist(self):
        for change in (dict(duration=183),dict(duration=True),dict(artistName='Other'),
                       dict(trackName='Fixture (Live)'),dict(trackName='Fixture - Remix')):
            self.assertFalse(api._match({**self.row,**change},*self.key))
        self.assertTrue(api._match(dict(self.row,duration=182),'Fixture (feat. B)','Demo, B',180))
        self.assertEqual(api._title('Left Alone'),'Left Alone')
        self.assertEqual(api._title('Daft Punk'),'Daft Punk')

    def test_synced_and_cache_hit(self):
        with patch.object(api,'_get',return_value=self.row) as get:
            result=api.lookup(*self.key)
            self.assertEqual(result[1],'synced')
            self.assertEqual(result[0].times,(0,4000))
            self.assertEqual(api.lookup(*self.key),result)
            self.assertEqual(get.call_count,1)

    def test_search_prefers_verified_sync_over_plain(self):
        plain=dict(self.row,id=2,syncedLyrics=None,hasSyncedLyrics=False)
        wrong=dict(self.row,id=1,artistName='Other')
        with patch.object(api,'_get',side_effect=[plain,[plain,wrong,self.row],self.row]) as get:
            self.assertEqual(api.lookup(*self.key)[1],'synced')
            self.assertEqual([c.args[0] for c in get.call_args_list],['get','v2/search','get/9'])

    def test_plain_fallback_if_search_temporarily_unavailable(self):
        with patch.object(api,'_get',side_effect=[dict(self.row,syncedLyrics=None),TimeoutError()]):
            self.assertEqual(api.lookup(*self.key)[1],'plain')

    def test_search_rechecks_final_response(self):
        with patch.object(api,'_get',side_effect=[None,[self.row],dict(self.row,duration=84)]):
            self.assertEqual(api.lookup(*self.key),(None,'missing'))

    def test_instrumental_and_malformed_sheets(self):
        self.assertEqual(api._sheet(dict(self.row,instrumental=True)),(None,'instrumental'))
        self.assertEqual(api._sheet({'syncedLyrics':'[00:99]x','plainLyrics':'x'})[1],'plain')
        self.assertEqual(api._sheet({'syncedLyrics':'\0'}),(None,'missing'))

    def test_cancel_before_network(self):
        stop=threading.Event()
        stop.set()
        with patch.object(api,'HTTPSConnection') as conn:
            self.assertEqual(api.lookup(*self.key,stop),(None,'offline'))
            conn.assert_not_called()
            self.assertFalse(api._cache)

    def test_compact_credit_without_space(self):
        self.assertEqual(api._title('Fixture ft.Demo'),'Fixture')
        self.assertEqual(api._title('Fixture (feat.Demo)'),'Fixture')
        self.assertEqual(api._title('Daft Punk'),'Daft Punk')

    def test_curl_json_and_privacy(self):
        with patch.object(api,'_CURL',True),patch('lyrics_http.subprocess.Popen') as launch:
            proc=launch.return_value.__enter__.return_value
            proc.communicate.return_value=(b'{"id":3}\n200\napplication/json; charset=utf-8\n',None)
            proc.returncode=0
            proc.poll.return_value=0
            result=api._get('get',dict(track_name='Demo & song',artist_name='Artist'),threading.Event())
            self.assertEqual(result,{'id':3})
            self.assertNotIn('Demo',repr(launch.call_args))
            self.assertIn(b'Demo+%26+song',proc.communicate.call_args.args[0])

    def test_curl_limit_and_abort(self):
        import subprocess
        with patch.object(api,'_CURL',True),patch('lyrics_http.subprocess.Popen') as launch:
            proc=launch.return_value.__enter__.return_value
            proc.communicate.return_value=(b'{}\n429\napplication/json\n45',None)
            proc.returncode=0
            proc.poll.return_value=0
            start=time.monotonic()
            self.assertEqual(api.lookup(*self.key),(None,'offline'))
            self.assertGreaterEqual(api._retry_after,start+45)
            api._retry_after=api._next_request=0
            stop=threading.Event()
            proc.poll.return_value=None
            def slow(*args,**kwargs):
                if stop.is_set():return b'',None
                stop.set()
                raise subprocess.TimeoutExpired('curl',.05)
            proc.communicate.side_effect=slow
            self.assertEqual(api.lookup(*self.key,stop),(None,'offline'))
            proc.kill.assert_called_once()
            self.assertFalse(api._cache)
