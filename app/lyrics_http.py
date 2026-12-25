"""Bounded cancellable HTTPS requests to the LRCLIB text API."""
import json
import subprocess
import time


def request(path, user_agent, limit, stop):
    # Only the application's own API paths and URL-encoded query are accepted.
    if not path.startswith('/api/') or any(c in path for c in '"\\\r\n'):
        raise ValueError('Invalid lyrics API path')
    # The query is on stdin, outside the process list. Never follow redirects.
    cmd = ['/usr/bin/curl', '--disable', '--silent', '--proto', '=https',
           '--user-agent', user_agent, '--header', 'Accept: application/json',
           '--happy-eyeballs-timeout-ms', '80', '--connect-timeout', '2',
           '--max-time', '4', '--max-filesize', str(limit),
           '--write-out', '\\n%{http_code}\\n%{content_type}\\n%header{retry-after}',
           '--config', '-']
    config = ('url = "https://lrclib.net' + path + '"\n').encode('ascii')
    deadline = time.monotonic() + 5
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            while not stop.is_set() and time.monotonic() < deadline:
                try:
                    raw, _ = proc.communicate(config, timeout=.05)
                    break
                except subprocess.TimeoutExpired:
                    config = None
            else:
                raise OSError('Cancelled or timed out')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        if proc.returncode:
            raise OSError('Lyrics unavailable')
    body, code, mime, retry = raw.rsplit(b'\n', 3)
    if code == b'404':
        return None, None
    if code in (b'429', b'503'):
        return None, retry.decode('ascii', 'replace')
    if code != b'200' or mime.split(b';')[0].lower() != b'application/json' or len(body)>limit:
        raise ValueError('Invalid lyrics response')
    return json.loads(body.decode('utf-8')), None
