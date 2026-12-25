"""Artwork only. Keep the MPRIS URL as the cache key even for a thumbnail."""
from http.client import HTTPException
import os
import re
import subprocess
from urllib.parse import urlsplit, unquote
from urllib.request import Request, urlopen

LIMIT = 2 * 1024 * 1024
SPOTIFY = re.compile(r'https://i\.scdn\.co/image/[0-9a-f]{40}')
LARGE = 'https://i.scdn.co/image/ab67616d0000b273'
MEDIUM = 'https://i.scdn.co/image/ab67616d00001e02'
AGENT = 'BoringNotchLinux/1.0'


def candidate(url, attempt):
    # A 300 px image covers the 102 px album slot even with HiDPI scaling.
    # Other identifiers, signed URLs and non-Spotify hosts are never rewritten.
    if attempt % 2 == 0 and url.startswith(LARGE) and SPOTIFY.fullmatch(url):
        return MEDIUM + url[len(LARGE):]
    return url


def _spotify(url):
    # curl races IPv6 and IPv4 when the first network path stalls. Only a
    # validated, fixed-format CDN URL goes through stdin, never shell arguments.
    result = subprocess.run(
        ['/usr/bin/curl', '--disable', '--silent', '--fail', '--proto', '=https',
         '--user-agent', AGENT, '--connect-timeout', '1.8', '--max-time', '4',
         '--happy-eyeballs-timeout-ms', '80', '--max-filesize', str(LIMIT),
         '--config', '-'],
        input=f'url = "{url}"\n'.encode('ascii'), stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=5, check=False)
    return result.stdout if result.returncode == 0 else b''


def fetch_art(url):
    if not isinstance(url, str) or not url:
        return b''
    try:
        parts = urlsplit(url)
        if SPOTIFY.fullmatch(url) and os.access('/usr/bin/curl', os.X_OK):
            data = _spotify(url)
        elif parts.scheme == 'file' and parts.netloc in ('', 'localhost'):
            path = unquote(parts.path)
            if not os.path.isfile(path):
                return b''
            with open(path, 'rb') as f:
                data = f.read(LIMIT+1)
        elif parts.scheme == 'https':
            with urlopen(Request(url, headers={'User-Agent': AGENT}), timeout=3) as f:
                if urlsplit(f.geturl()).scheme != 'https':
                    return b''
                size = f.headers.get('Content-Length')
                if size is not None and not 0 < int(size) <= LIMIT:
                    return b''
                data = f.read(LIMIT+1)
                if size and len(data) != int(size):
                    return b''
        else:
            return b''
        return data if len(data) <= LIMIT else b''
    except (OSError, ValueError, HTTPException, subprocess.SubprocessError):
        return b''
