"""Local event history and opt-in desktop notifications; no notification snooping."""
from dataclasses import dataclass
from datetime import datetime
from collections import deque
import queue, shutil, subprocess, threading

@dataclass(frozen=True)
class Notice:
    title: str
    detail: str
    when: str
    app: str=""
    ident: int=0
    icon: str=""
    action: bool=False

class History:
    def __init__(self): self.entries=deque(maxlen=30)
    def add(self,title,detail):
        n=Notice(str(title)[:90],str(detail)[:250],datetime.now().strftime('%H:%M'))
        self.entries.appendleft(n);return n
    def clear(self):self.entries.clear()

class SystemNotices:
    def __init__(self): self.power=None;self.sink=None;self.low=False
    def observe(self,state):
        events=[]; b=state.battery
        if b.percent is not None:
            if self.power is not None and b.plugged!=self.power:
                events.append(('Power connected' if b.plugged else 'Power disconnected',f'Battery {b.percent}%'))
            if b.percent<=15 and not b.plugged and not self.low and self.power is not None:
                events.append(('Low battery',f'Battery {b.percent}% - connect charger'))
            if b.percent>20 or b.plugged:self.low=False
            elif b.percent<=15:self.low=True
            self.power=b.plugged
        cur=state.current()
        if state.audio_ok and cur:
            if self.sink is not None and self.sink!=cur.name:
                events.append(('Audio output changed','Bluetooth audio' if cur.bluetooth else 'System audio'))
            self.sink=cur.name
        return events

class DesktopTasks:
    """Blocking external commands are isolated from the render thread."""
    def __init__(self,enabled=False):
        self.enabled=enabled;self.q=queue.Queue(maxsize=16);self.results=queue.Queue(maxsize=16)
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def enqueue(self,kind,*args):
        try:self.q.put_nowait((kind,args));return True
        except queue.Full:return False
    def notify(self,notice):
        if self.enabled:self.enqueue('notify',notice.title,notice.detail)
    def open_folder(self,path):return self.enqueue('folder',path)
    def close(self):self.enqueue('stop')
    def loop(self):
        while True:
            kind,args=self.q.get()
            if kind=='stop':return
            if kind=='check':
                try:
                    from updates import check
                    self.update_status=check()
                except Exception:self.update_status='GitHub unavailable'
                continue
            if kind=='link':
                cmd=['xdg-open','https://github.com/Irzox24/boring-notch-kali'+args[0]]
            elif kind=='notify':
                cmd=['notify-send','--app-name=Boring Notch','--expire-time=4000','--',*args] if shutil.which('notify-send') else ['busctl','--user','call','org.freedesktop.Notifications','/org/freedesktop/Notifications','org.freedesktop.Notifications','Notify','susssasa{sv}i','Boring Notch','0','',*args,'0','0','4000']
            else:
                from pathlib import Path
                cmd=['xdg-open',str(Path(args[0]).parent)]
            try:
                ok=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
            except (OSError,subprocess.SubprocessError):ok=False
            if not ok:
                try:self.results.put_nowait('Desktop notification failed' if kind=='notify' else 'Could not open containing folder')
                except queue.Full:pass
