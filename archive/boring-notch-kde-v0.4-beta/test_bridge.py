#!/usr/bin/env python3
import importlib.util
import json
import math
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

root = pathlib.Path(__file__).resolve().parent
p = root / 'package/contents/backend/audio_bridge.py'
spec = importlib.util.spec_from_file_location('bridge', p)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

def tone(f, a=0.05):
    return struct.pack('<' + 'h' * b.N, *(int(32767 * a * math.sin(2*math.pi*f*i/b.RATE)) for i in range(b.N)))

assert b.spectrum(bytes(b.N * 2)) == [0.0] * b.BANDS
print('PASS: silent PCM gives zero spectrum')
for f in (140, 460, 1000, 4000, 10000):
    a = b.spectrum(tone(f))
    target = next(i for i, (lo, hi) in enumerate(zip(b.EDGES, b.EDGES[1:])) if lo <= round(f*b.N/b.RATE) < hi)
    assert abs(a.index(max(a)) - target) <= 1, (f, a, target)
    assert max(a) > .55 and min(a) < .15, (f, a)
    print('PASS: FFT frequency localization', f, 'Hz')
assert b.dict_variants([{'mpris:artUrl': {'type':'s','data':'https://example.test/art.jpg'}, 'mpris:length':{'type':'x','data':135036000}}]) == {'mpris:artUrl':'https://example.test/art.jpg', 'mpris:length':135036000}
print('PASS: busctl a{sv} variant parsing')

# Exercise the real bridge threads, HTTP handler, FFT and sink selection with
# controlled replacements for pactl, parec and busctl. No desktop required.
import threading
from unittest.mock import patch

sink = 'test.bluetooth'
capturelog = []
frame = tone(1000)

def fake_run(*args):
    if args[:2] == ('pactl', 'get-default-sink'):
        return sink
    if args[:3] == ('pactl', 'list', 'short'):
        monitor = '' if sink == 'missing' else f'42 {sink}.monitor PipeWire s16le 2ch 48000Hz RUNNING\n'
        return monitor + '43 test.microphone PipeWire s16le 2ch 48000Hz RUNNING'
    if args[0] == 'busctl' and 'list' in args:
        return 'org.mpris.MediaPlayer2.spotify 123 spotify user :1.2 - -'
    if args[0] == 'busctl':
        value = {'Metadata': {'type':'a{sv}', 'data':[{'xesam:title':{'type':'s','data':'Test track'},'xesam:artist':{'type':'as','data':['Test artist']},'mpris:artUrl':{'type':'s','data':'https://example.test/art.jpg'},'mpris:length':{'type':'x','data':135036000}}]}, 'Position': {'type':'x','data':54000000}, 'PlaybackStatus': {'type':'s','data':'Playing'}}.get(args[-1], {})
        return json.dumps(value)
    raise AssertionError(args)

class FakeParec:
    def __init__(self, args, **kwargs):
        source = next(a.split('=',1)[1] for a in args if a.startswith('--device='))
        assert source.endswith('.monitor'), source
        capturelog.append(source)
        rd, wr = os.pipe()
        self.stdout = os.fdopen(rd, 'rb', buffering=0)
        self.wr = wr
        self.stop = threading.Event()
        self.returncode = None
        os.set_blocking(wr, False)
        self.thread = threading.Thread(target=self.emit, daemon=True)
        self.thread.start()
    def emit(self):
        try:
            while not self.stop.is_set():
                try: os.write(self.wr, frame)
                except BlockingIOError: pass
                self.stop.wait(b.N/b.RATE)
        finally:
            os.close(self.wr)
            self.returncode = 0
    def poll(self): return self.returncode
    def terminate(self): self.stop.set()
    def kill(self): self.stop.set()
    def wait(self, timeout=None):
        self.thread.join(timeout)
        if self.thread.is_alive(): raise subprocess.TimeoutExpired('fake parec',timeout)
        return self.returncode

def read(audio=True, header=True):
    req = urllib.request.Request('http://127.0.0.1:18742/state?audio='+('1' if audio else '0'), headers={'X-Boring-Notch':'0.2'} if header else {})
    with urllib.request.urlopen(req, timeout=2) as f: return json.load(f)

def wait_for(pred, timeout=9, audio=True):
    end = time.monotonic()+timeout
    latest = None
    while time.monotonic()<end:
        latest = read(audio)
        if pred(latest): return latest
        time.sleep(.12)
    raise AssertionError(latest)

with patch.object(b, 'run', fake_run), patch.object(b.subprocess,'Popen',FakeParec):
    server=b.LocalServer(('127.0.0.1', b.PORT), b.Handler)
    server.timeout=.2
    def serve():
        while not b.STOP.is_set(): server.handle_request()
    threads=[threading.Thread(target=t,daemon=True) for t in (serve,b.audio_worker,b.metadata_worker)]
    for t in threads: t.start()
    try:
        s=wait_for(lambda x:x['audioState']=='live' and x['media'] and max(x['bands'])>.5)
        assert s['monitor']=='test.bluetooth.monitor'
        assert s['media'][0]['length']==135036000 and s['media'][0]['position']==54000000 and s['media'][0]['art']=='https://example.test/art.jpg'
        print('PASS: simulated Bluetooth monitor, real HTTP response, live FFT and MPRIS artwork/position')
        try: read(header=False); raise AssertionError('Unmarked request unexpectedly succeeded')
        except urllib.error.HTTPError as e: assert e.code==404
        print('PASS: rejects requests without application header')
        sink='test.internal'
        wait_for(lambda x:x['monitor']=='test.internal.monitor' and x['audioState']=='live')
        print('PASS: automatic default-sink switch')
        sink='missing'
        s=wait_for(lambda x:x['audioState']=='no-monitor')
        assert s['bands']==b.ZERO
        assert all(x.endswith('.monitor') for x in capturelog)
        print('PASS: no microphone fallback')
        sink='test.internal'
        wait_for(lambda x:x['audioState']=='live')
        print('PASS: recovery after output monitor returns')
        s=wait_for(lambda x:x['audioState']=='idle',timeout=6,audio=False)
        assert s['bands']==b.ZERO
        print('PASS: capture stops after playback requests expire')
    finally:
        b.STOP.set()
        for t in threads: t.join(timeout=4)
        server.server_close()
        assert not any(t.is_alive() for t in threads)
    print('PASS: graceful worker shutdown')
