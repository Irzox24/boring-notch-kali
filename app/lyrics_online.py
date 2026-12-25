"""Resolve text for a Spotify track using LRCLIB. Called only on the lyrics worker."""
from collections import OrderedDict
from http.client import HTTPSConnection, HTTPException
import json
import os
import lyrics_http
import random
import re
import threading
import time
import unicodedata
from urllib.parse import urlencode

import lyrics_text

_USER_AGENT = 'Boring Notch Linux v1.0.0 (https://github.com/Irzox24/boring-notch-kali)'
_MAX_RESPONSE = 2 * 1024 * 1024
_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_CURL = os.access('/usr/bin/curl', os.X_OK)
_cache = OrderedDict()
_next_request = 0.
_retry_after = 0.


def signature(track, key):
    """Only send song metadata for desktop Spotify, never arbitrary window titles."""
    player = str(track.get('service', '')).lower()
    if not key or not key[1] or player.split('.')[:4] != ['org', 'mpris', 'mediaplayer2', 'spotify']:
        return None
    if any(len(value) > 300 or not value.isprintable() for value in key):
        return None
    length = track.get('length')
    if type(length) not in (int, float) or not 500000 <= length <= 3600000000:
        return None
    return (*key, max(1, round(length / 1_000_000)))


def _get(path, params, stop):
    """One bounded HTTPS request, no redirects, cookies, media URLs or credentials."""
    global _next_request, _retry_after
    now = time.monotonic()
    if now < _retry_after or stop.wait(max(0, _next_request - now)):
        raise OSError('Deferred lookup')
    url = '/api/' + path + ('?' + urlencode(params) if params else '')
    try:
        if _CURL:
            body, retry = lyrics_http.request(url, _USER_AGENT, _MAX_RESPONSE, stop)
        else:
            body, retry = _native(url)
        if retry is not None:
            try:
                seconds = max(1, int(retry))
            except ValueError:
                seconds = 30
            _retry_after = time.monotonic() + seconds * random.uniform(1.01, 1.2)
            raise OSError('Temporary limit')
        return body
    finally:
        _next_request = time.monotonic() + .25


def _native(url):
    connection = HTTPSConnection('lrclib.net', timeout=4)
    try:
        connection.request('GET', url, headers={'User-Agent': _USER_AGENT, 'Accept': 'application/json'})
        with connection.getresponse() as resp:
            if resp.status == 404:
                return None, None
            if resp.status in (429, 503):
                return None, resp.getheader('Retry-After', '30')
            if resp.status != 200 or resp.headers.get_content_type() != 'application/json':
                raise OSError('Invalid response')
            raw = resp.read(_MAX_RESPONSE + 1)
            if len(raw) > _MAX_RESPONSE:
                raise ValueError('Response too large')
            return json.loads(raw.decode('utf-8')), None
    finally:
        connection.close()


def _normal(value):
    if not isinstance(value, str):
        return ''
    value = unicodedata.normalize('NFKD', value.casefold())
    return ''.join(c for c in value if c.isalnum())


def _title(value):
    # Ignore credit suffixes but keep versions such as live, acoustic and remix.
    return re.sub(r'[(\[]?\b(?:(?:feat|ft)\.\s*|(?:feat|ft|featuring)\s+).+$', '', value, flags=re.I).strip()


def _primary(value):
    return _normal(_title(value).split(', ')[0])


def _match(row, title, artist, seconds):
    if not isinstance(row, dict):
        return False
    duration = row.get('duration')
    if type(duration) not in (int, float) or not abs(duration - seconds) <= 2:
        return False
    name, credit = row.get('trackName'), row.get('artistName')
    if not all(isinstance(s, str) and len(s) <= 512 for s in (name, credit)):
        return False
    if not _normal(_title(title)) or _normal(_title(name)) != _normal(_title(title)):
        return False
    return bool(_primary(artist)) and _primary(credit) == _primary(artist)


def _sheet(row):
    if row.get('instrumental') is True:
        return None, 'instrumental'
    for field in ('syncedLyrics', 'plainLyrics'):
        value = row.get(field)
        if isinstance(value, str) and value.strip():
            try:
                sheet = lyrics_text.parse(value)
            except ValueError:
                continue
            return sheet, 'synced' if sheet.times else 'plain'
    return None, 'missing'


def _search(title, artist, seconds, stop, fallback):
    args = (title, artist, seconds)
    # Spotify often includes all featured artists. Search for metadata only,
    # verify duration and names, then request just the selected text record.
    rows = _get('v2/search', dict(track_name=_title(title), artist_name=_title(artist).split(', ')[0]), stop)
    if rows is not None and not isinstance(rows, list):
        raise ValueError('Invalid search response')
    candidates = [r for r in (rows or [])[:20] if _match(r, *args)
                  and type(r.get('id')) is int and r['id'] > 0]
    if not candidates:
        return fallback
    best = min(candidates, key=lambda r: (not r.get('hasSyncedLyrics'), abs(r['duration']-seconds),
                                          _normal(r.get('artistName')) != _normal(artist)))
    if fallback[0] and not best.get('hasSyncedLyrics'):
        return fallback
    if best.get('instrumental') is True:
        return None, 'instrumental'
    row = _get('get/' + str(best['id']), {}, stop)
    if _match(row, *args):
        result = _sheet(row)
        if result[0]:
            return result
    return fallback


def _resolve(title, artist, seconds, stop):
    row = _get('get', dict(track_name=title, artist_name=artist, duration=seconds), stop)
    result = _sheet(row) if _match(row, title, artist, seconds) else (None, 'missing')
    if result[1] in ('synced','instrumental'):
        return result
    try:
        return _search(title, artist, seconds, stop, result)
    except (OSError, HTTPException, ValueError, OverflowError, RecursionError):
        if result[0]:
            return result
        raise


def retry_after():
    return _retry_after


def cached(key):
    """A memory hit must never wait for an in-flight HTTPS request."""
    with _CACHE_LOCK:
        entry = _cache.get(key)
        if entry and entry[0] > time.monotonic():
            _cache.move_to_end(key)
            return entry[1]
        if entry:
            del _cache[key]
    return None


def lookup(title, artist, duration_seconds, stop=None):
    """Only one request at a time. An obsolete lookup is cancelled on song change."""
    stop = stop or threading.Event()
    key = (title, artist, duration_seconds)
    with _LOCK:
        hit = cached(key)
        if hit:
            return hit
        try:
            result = _resolve(*key, stop)
        except (OSError, HTTPException, ValueError, OverflowError, RecursionError):
            return None, 'offline'
        if not stop.is_set():
            ttl = 300 if result[1] == 'missing' else 7200
            with _CACHE_LOCK:
                _cache[key] = (time.monotonic() + ttl, result)
                if len(_cache) > 32:
                    _cache.popitem(last=False)
        return result
