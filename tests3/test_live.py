"""Read-only playback smoke test. Uses only a temporary bridge and the current output monitor."""
import os, socket, threading, time, json, http.client
from unittest.mock import patch
import media, audio_bridge as b
from system_state import SystemClient

def status():
    conn=http.client.HTTPConnection('127.0.0.1', b.PORT, timeout=1)
    try:
        conn.request('GET','/state?audio=0',headers={'X-Boring-Notch':'0.2'})
        return json.loads(conn.getresponse().read())
    finally:
        conn.close()
def wait(condition, limit=7):
    deadline=time.monotonic()+limit
    while time.monotonic()<deadline:
        if condition():return
        time.sleep(.06)
    raise AssertionError('timeout')
with socket.socket() as conn:
    conn.bind(('127.0.0.1',0))
    b.PORT=conn.getsockname()[1]
media.URL=f'http://127.0.0.1:{b.PORT}/state?audio='
server=b.LocalServer(('127.0.0.1', b.PORT),b.Handler)
threads=[threading.Thread(target=t,daemon=True) for t in (server.serve_forever,b.audio_worker,b.media_events)]
client=media.Client()
for t in threads:t.start()
try:
    client.threads[0].start()
    wait(lambda: client.read()[0][3])
    wait(lambda: any(x.get('service') for x in status()['media']))
    playing=client.read()[0][0].get('status')=='Playing'
    wait(lambda: client.read()[0][0].get("service"))
    tr=client.read()[0][0]
    assert 'shuffle' in tr and 'repeat' in tr
    print('Gio player + flags',tr['status'],flush=True)
    if tr['status']=='Playing':
        wait(lambda:client.read()[0][2]=='live')
        assert status()['monitor']==b.monitor_source() and b.monitor_source().endswith('.monitor')
        assert len(client.read()[0][1])==16
        rev=b.STATE.audio_seq
        time.sleep(2)
        print('FFT frame count / 2s',b.STATE.audio_seq-rev,'threads',threading.active_count(),flush=True)
        assert b.STATE.audio_seq-rev > 25
        client.visible=False
        wait(lambda:status()['audioState']=='idle',4)
        assert not any(client.read()[0][1])
        client.visible=True
        wait(lambda:client.read()[0][2]=='live')
        print('hidden stop + resume OK')
    else:
        assert status()['audioState']=='idle'
finally:
    client.close();b.STOP.set()
    server.shutdown();server.server_close()
    for t in [*threads,client.threads[0]]:
        t.join(4)
        assert not t.is_alive()
print('Clean shutdown')
