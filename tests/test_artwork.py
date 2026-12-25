"""Simulate partial downloads and fast track changes, without network or playback."""
from http.client import IncompleteRead
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import artwork
import media

A = artwork.LARGE + 'a'*24
B = artwork.LARGE + 'b'*24
C = artwork.LARGE + 'c'*24
THUMB = artwork.MEDIUM + 'a'*24


class TransportTests(unittest.TestCase):
    def test_thumbnail_only_for_exact_spotify_identifiers(self):
        self.assertEqual(artwork.candidate(A,0),THUMB)
        self.assertEqual(artwork.candidate(A,1),A)
        for url in (A+'?k=1', A+'\n', A[:-1], THUMB, A.replace('i.scdn.co','example.test')):
            self.assertEqual(artwork.candidate(url,0),url)

    def test_transport_uses_https_and_ignores_curl_config(self):
        with patch.object(artwork.os,'access',return_value=True), patch.object(artwork.subprocess,'run') as run:
            run.return_value=SimpleNamespace(stdout=b'fixture',returncode=0)
            self.assertEqual(artwork.fetch_art(THUMB),b'fixture')
            args=run.call_args.args[0]
            self.assertEqual(args[:2],['/usr/bin/curl','--disable'])
            self.assertIn('=https',args)
            self.assertIn('--happy-eyeballs-timeout-ms',args)
            self.assertNotIn(THUMB,args)
            self.assertIn(THUMB.encode(),run.call_args.kwargs['input'])
            run.return_value.returncode=18
            self.assertEqual(artwork.fetch_art(THUMB),b'')
            run.return_value=SimpleNamespace(stdout=b'x'*(artwork.LIMIT+1),returncode=0)
            self.assertEqual(artwork.fetch_art(THUMB),b'')

    def test_fallback_and_malformed_response(self):
        with patch.object(artwork.os,'access',return_value=False),patch.object(artwork,'urlopen') as open_url:
            response=open_url.return_value.__enter__.return_value
            response.geturl.return_value=A
            response.headers={'Content-Length':'3'}
            response.read.return_value=b'abc'
            self.assertEqual(artwork.fetch_art(A),b'abc')
            response.read.return_value=b'ab'
            self.assertEqual(artwork.fetch_art(A),b'')
            response.read.side_effect=IncompleteRead(b'')
            self.assertEqual(artwork.fetch_art(A),b'')
            self.assertEqual(artwork.fetch_art('https://[oops'),b'')


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        fetch=patch.object(media,'fetch_art',return_value=b'fixture')
        self.fetch=fetch.start()
        self.addCleanup(fetch.stop)
        delay=patch.object(media,'ART_RETRY',(.01,.02))
        delay.start()
        self.addCleanup(delay.stop)
        self.client=media.Client()
        self.workers=[threading.Thread(target=self.client.artwork,daemon=True) for _ in range(2)]
        for worker in self.workers:worker.start()
        self.addCleanup(self.close)

    def close(self):
        self.client.close()
        for worker in self.workers:
            worker.join(1)
            self.assertFalse(worker.is_alive())

    def select(self,url,title='one'):
        track=dict(art=url,service='org.mpris.MediaPlayer2.spotify',title=title,artist='demo')
        with self.client.lock:self.client._select_art(track)
        return track

    def wait(self,predicate):
        c=self.client
        with c.art_changed:
            self.assertTrue(c.art_changed.wait_for(predicate,timeout=1.5))

    def test_failed_thumbnail_and_incomplete_response_recover(self):
        self.fetch.side_effect=[IncompleteRead(b'!'),b'',b'complete']
        self.select(A)
        self.wait(lambda:self.client.art==(A,b'complete'))
        self.assertEqual([c.args[0] for c in self.fetch.call_args_list],[THUMB,A,THUMB])
        self.select(A)
        self.assertIsNone(self.client.art_due)

    def test_corrupt_body_is_evicted_and_original_requested(self):
        c=self.client
        self.fetch.side_effect=[b'corrupt',b'good']
        self.select(A)
        self.wait(lambda:c.art==(A,b'corrupt'))
        old=c.art[1]
        c.reject_art(A,old)
        self.wait(lambda:c.art==(A,b'good'))
        c.reject_art(A,old)
        self.assertEqual(c.art_cache[A],b'good')
        self.assertEqual(c.cache_bytes,4)
        self.assertEqual(self.fetch.call_args.args[0],A)

    def test_slow_track_cannot_block_or_overwrite_new_art(self):
        c=self.client
        started,release=threading.Event(),threading.Event()
        self.addCleanup(release.set)
        def respond(url):
            if url==THUMB:
                started.set()
                release.wait(2)
                return b'old'
            return b'new'
        self.fetch.side_effect=respond
        self.select(A)
        self.assertTrue(started.wait(1))
        self.select(B,'two')
        self.wait(lambda:c.art==(B,b'new'))
        release.set()
        self.wait(lambda:not c.art_pending)
        self.assertEqual(c.art,(B,b'new'))
        self.assertEqual(self.fetch.call_count,2)

    def test_bound_retries_then_reset_for_next_song(self):
        c=self.client
        self.fetch.return_value=b''
        self.select(A)
        self.wait(lambda:c.art==(A,b'') and c.art_due is None and not c.art_pending)
        self.assertEqual(self.fetch.call_count,3)
        for _ in range(20):self.select(A)
        self.assertIsNone(c.art_due)
        self.fetch.return_value=b'restored'
        self.select(A,'two')
        self.wait(lambda:c.art==(A,b'restored'))

    def test_album_reuse_and_lru_memory_cap(self):
        c=self.client
        with patch.object(media,'ART_CACHE_BYTES',14):
            for url in (A,B,A,C):
                self.select(url)
                self.wait(lambda:c.art==(url,b'fixture'))
            self.assertEqual(self.fetch.call_count,3)
            self.assertEqual(list(c.art_cache),[A,C])
            self.assertEqual(c.cache_bytes,14)
            self.select(C,'two')
            self.assertEqual(c.art,(C,b'fixture'))
            self.assertEqual(self.fetch.call_count,3)

    def test_artwork_disabled_and_metadata_gap(self):
        c=self.client
        self.select(A)
        self.wait(lambda:c.art==(A,b'fixture'))
        self.assertEqual(self.select('')['art'],A)
        self.assertEqual(self.select('','two')['art'],'')
        self.assertEqual(c.art,('',b''))
        c.art_enabled=False
        self.select(B,'two')
        self.assertFalse(c.wanted_art)
        self.assertIsNone(c.art_due)
        self.assertEqual(self.fetch.call_count,1)

    def test_missing_metadata_two_prompt_refreshes_only(self):
        c=self.client
        self.select('')
        c.missing_since-=2
        for expected in (True,True,False):
            c.refresh.clear()
            self.select('')
            self.assertEqual(c.refresh.is_set(),expected)
        self.fetch.assert_not_called()

    def test_disable_discards_late_response(self):
        started,release=threading.Event(),threading.Event()
        self.addCleanup(release.set)
        def blocked(url):
            started.set()
            release.wait(2)
            return b'late'
        self.fetch.side_effect=blocked
        c=self.client
        self.select(A)
        self.assertTrue(started.wait(1))
        c.art_enabled=False
        self.select(A)
        release.set()
        self.wait(lambda:not c.art_pending)
        self.assertEqual(c.art,('',b''))
        self.assertEqual(c.cache_bytes,0)
