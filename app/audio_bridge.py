#!/usr/bin/env python3
"""Local-only MPRIS and playback spectrum bridge. Native GstFFT and Gio with Python fallbacks."""
import array
import cmath
import json
import math
import os
import select
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

RATE, N, BANDS, PORT = 48000, 2048, 16, int(os.getenv("BN_PORT", "18742"))
ZERO = [0.0] * BANDS
HANN = [0.5 - 0.5 * math.cos(2 * math.pi * i / (N - 1)) for i in range(N)]
BITS = N.bit_length() - 1
REVERSE = [int(f'{i:0{BITS}b}'[::-1], 2) for i in range(N)]
TWIDDLES = {m: [cmath.exp(-2j * math.pi * k / m) for k in range(m // 2)]
            for m in (2 ** j for j in range(1, BITS + 1))}
EDGES = [2]
for i in range(1, BANDS + 1):
    EDGES.append(max(EDGES[-1] + 1, round(2 * (14000 / (2 * RATE / N)) ** (i / BANDS))))


def spectrum(pcm):
    samples = array.array('h')
    samples.frombytes(pcm)
    if sys.byteorder != 'little':
        samples.byteswap()
    if len(samples) != N:
        raise ValueError('Expected exactly one PCM frame')
    a = [complex(samples[i] / 32768 * HANN[i]) for i in REVERSE]
    m = 2
    while m <= N:
        half = m // 2
        for start in range(0, N, m):
            for k, w in enumerate(TWIDDLES[m]):
                i, j = start + k, start + k + half
                u, v = a[i], a[j] * w
                a[i], a[j] = u + v, u - v
        m *= 2
    result = []
    for low, high in zip(EDGES, EDGES[1:]):
        peak = max(abs(a[k]) for k in range(low, high)) * 4 / N
        db = 20 * math.log10(max(peak, 1e-10))
        result.append(round(max(0.0, min(1.0, (db + 66) / 54)), 3))
    return result


def run(*args):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        if os.getenv("BN_DEBUG"): print(args, repr(exc), file=sys.stderr, flush=True)
        return ''


def monitor_source():
    sink = run('pactl', 'get-default-sink')
    if not sink:
        return ''
    expected = sink + '.monitor'
    for line in run('pactl', 'list', 'short', 'sources').splitlines():
        fields = line.split()
        if len(fields) > 1 and fields[1] == expected:
            return expected
    # Never fall back to a microphone or default source.
    return ''


def unwrap(value):
    return value.get('data') if isinstance(value, dict) and 'data' in value else value


def dict_variants(value):
    value = unwrap(value)
    if isinstance(value, list):
        merged = {}
        for entry in value:
            if isinstance(entry, dict):
                merged.update(entry)
        value = merged
    return {k: unwrap(v) for k, v in value.items()} if isinstance(value, dict) else {}


def prop(service, name):
    raw = run('busctl', '--user', '--json=short', 'get-property', service,
              '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player', name)
    try:
        return unwrap(json.loads(raw))
    except (ValueError, TypeError):
        return None


def integer(value):
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    try:
        return max(0, int(value))
    except (ValueError, TypeError):
        return None


def read_media():
    players = []
    listing = run('busctl', '--user', '--no-pager', '--no-legend', '--full', 'list')
    for line in listing.splitlines():
        fields = line.split()
        if fields and fields[0].startswith('org.mpris.MediaPlayer2.'):
            players.append(fields[0])
    output = []
    # Read each player, so the UI can match the title and artist selected by KDE.
    for service in players[:8]:
        metadata = dict_variants(prop(service, 'Metadata'))
        title = metadata.get('xesam:title')
        if not isinstance(title, str) or not title:
            continue
        artists = metadata.get('xesam:artist') or []
        if isinstance(artists, list):
            artists = ', '.join(str(x) for x in artists)
        art = metadata.get('mpris:artUrl') or ''
        # Only expose artwork URLs, not arbitrary file contents.
        if not isinstance(art, str) or not art.startswith(('https://', 'http://', 'file://')):
            art = ''
        output.append({'title': title, 'artist': str(artists), 'art': art,
                       'length': integer(metadata.get('mpris:length')),
                       'position': integer(prop(service, 'Position')),
                       'status': prop(service, 'PlaybackStatus') or ''})
    return output


class State:
    def __init__(self):
        self.lock = threading.Condition()
        self.audio_seq = self.media_seq = 0
        self.last_request = 0.0
        self.last_audio_request = 0.0
        self.bands = ZERO[:]
        self.monitor = ''
        self.audio_state = 'idle'
        self.media = []
        self.refresh = threading.Event()
        self.updated = 0.0

    def publish(self, tracks):
        with self.lock:
            self.media = tracks
            self.media_seq += 1
            self.lock.notify_all()

    def revision(self, audio):
        return f"{self.media_seq}-{self.audio_seq if audio else 0}"

    def get(self, audio, since=None):
        with self.lock:
            now = time.monotonic()
            self.last_request = now
            if audio:
                self.last_audio_request = now
                if self.audio_state == 'idle':
                    self.lock.notify_all()
            # Wake at the next actual FFT frame or metadata update, with a
            # heartbeat for disconnects, pause and visibility changes.
            if since == self.revision(audio):
                self.lock.wait_for(lambda: since != self.revision(audio) or STOP.is_set(), .4)
                now = time.monotonic()
            fresh = now - self.updated < 1.0
            return {'version': '0.2.0', 'bands': self.bands if audio and fresh else ZERO,
                    'audioState': self.audio_state if fresh or self.audio_state != 'live' else 'waiting',
                    'monitor': self.monitor, 'media': self.media, 'rev': self.revision(audio)}

    def requested(self, audio=False):
        with self.lock:
            stamp = self.last_audio_request if audio else self.last_request
        return stamp > 0 and time.monotonic() - stamp < (1.1 if audio else 3.0)

    def wait_for_audio(self):
        # Recheck under the same condition used by get(): a request arriving
        # while the old monitor shuts down must not be missed.
        with self.lock:
            self.lock.wait_for(lambda: STOP.is_set() or self.requested(audio=True), 1.)

    def set_audio(self, status, monitor='', bands=None):
        with self.lock:
            if status == self.audio_state == "idle":
                return
            self.audio_seq += 1
            self.lock.notify_all()
            self.audio_state, self.monitor = status, monitor
            self.bands = ZERO[:] if bands is None else bands
            self.updated = time.monotonic()


STATE = State()
STOP = threading.Event()


def stop_capture(proc):
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=0.7)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    except ProcessLookupError:
        pass
    if proc.stdout:
        proc.stdout.close()


def audio_worker():
    native = None
    try:
        from spectrum_native import GstFFT
        native = GstFFT(HANN, EDGES)
        # Check the precision, ABI and band mapping on this machine.
        check = array.array('h', (int(2500 * math.sin(i * .32)) for i in range(N))).tobytes()
        if native(check) != spectrum(check):
            raise RuntimeError("FFT self-check failed")
        print("Spectrum: GstFFT 48kHz / 2048 / 16", flush=True)
    except (ImportError, OSError, AttributeError, RuntimeError, ValueError) as err:
        if native:
            native.close()
        native = None
        print("Spectrum: Python fallback", err, flush=True)
    try:
        capture(native or spectrum)
    finally:
        if native:
            native.close()


def capture(analyze):
    proc, source, buffer = None, '', bytearray()
    next_check = 0.0
    smoothed = ZERO[:]
    try:
        while not STOP.is_set():
            if not STATE.requested(audio=True):
                stop_capture(proc)
                proc, source, buffer = None, '', bytearray()
                smoothed = ZERO[:]
                STATE.set_audio('idle')
                next_check = 0.0
                STATE.wait_for_audio()
                continue
            now = time.monotonic()
            if now >= next_check or proc is None:
                new_source = monitor_source()
                next_check = now + 2.0
                if proc is not None and (source != new_source or proc.poll() is not None):
                    stop_capture(proc)
                    proc, buffer, smoothed = None, bytearray(), ZERO[:]
                source = new_source
                if not source:
                    STATE.set_audio('no-monitor')
                    STOP.wait(0.6)
                    continue
                if proc is None:
                    try:
                        proc = subprocess.Popen(['parec', '--raw', '--device=' + source,
                                                 '--format=s16le', '--rate=' + str(RATE),
                                                 '--channels=1', '--latency-msec=40'],
                                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                bufsize=0)
                        STATE.set_audio('waiting', source)
                    except OSError:
                        STATE.set_audio('capture-error', source)
                        STOP.wait(1.0)
                        continue
            ready, _, _ = select.select([proc.stdout], [], [], 0.25)
            if not ready:
                continue
            chunk = os.read(proc.stdout.fileno(), 16384)
            if not chunk:
                stop_capture(proc)
                proc, buffer, smoothed = None, bytearray(), ZERO[:]
                STATE.set_audio('capture-error', source)
                STOP.wait(0.5)
                continue
            buffer.extend(chunk)
            while len(buffer) >= N * 2:
                frame = bytes(buffer[:N * 2])
                del buffer[:N * 2]
                bands = analyze(frame)
                smoothed = [round(old + (new - old) * (0.68 if new > old else 0.34), 3)
                            for old, new in zip(smoothed, bands)]
                STATE.set_audio('live', source, smoothed)
    finally:
        stop_capture(proc)


def media_events():
    try:
        from mpris_watch import watch
        watch(STATE, STOP)
    except Exception as exc:
        print("MPRIS: legacy polling fallback", repr(exc), flush=True)
        metadata_worker()


def metadata_worker():
    while not STOP.is_set():
        media = read_media() if STATE.requested() else []
        STATE.publish(media)
        STOP.wait(0.85)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if (url.path != '/state' or self.headers.get('X-Boring-Notch') != '0.2'
                or self.headers.get('Host') != f'127.0.0.1:{PORT}'):
            self.send_error(404)
            return
        params = parse_qs(url.query)
        if params.get("refresh") == ["1"]:
            STATE.refresh.set()
        if params.get('watch') == ['1']:
            self.protocol_version = "HTTP/1.1"
            self.close_connection = self.headers.get('Connection', '').lower() == 'close'
        result = STATE.get(params.get('audio') == ['1'], params.get('since', [None])[0])
        data = json.dumps(result, separators=(',', ':')).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


class LocalServer(ThreadingHTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(1.5)
        return sock, addr


def main():
    server = LocalServer(('127.0.0.1', PORT), Handler)
    server.timeout = 0.25
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.set())
    workers = [threading.Thread(target=target, daemon=True) for target in (audio_worker, media_events)]
    for worker in workers:
        worker.start()
    print(f'Boring Notch bridge ready on 127.0.0.1:{PORT}', flush=True)
    try:
        while not STOP.is_set():
            server.handle_request()
    finally:
        STOP.set()
        with STATE.lock:
            STATE.lock.notify_all()
        server.server_close()
        for worker in workers:
            worker.join(timeout=3)


if __name__ == '__main__':
    main()
