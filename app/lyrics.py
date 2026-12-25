"""Follow Spotify's playback position. No lyrics are read from or written to disk."""
from concurrent.futures import ThreadPoolExecutor
import threading
import lyrics_online
from media import number
from motion import Tween, smooth


def identity(track):
    title, artist = track.get('title'), track.get('artist')
    if not isinstance(title, str) or not title.strip():
        return None
    return title.strip(), artist.strip() if isinstance(artist, str) else ''


def playback_position(track,now):
    """Extrapolate only since the bridge client last advanced its snapshot."""
    pos=number(track.get('position'))
    sample=number(track.get('position_time'))
    if pos is not None and sample is not None and track.get('status')=='Playing':
        elapsed=max(0.,min(.5,now-sample))
        pos+=round(elapsed*(number(track.get('rate')) or 1)*1_000_000)
        pos=min(pos,number(track.get('length')) or pos)
    return pos


class LyricsPanel:
    def __init__(self):
        self.key=None
        self.query=None
        self.active=False
        self.sheet=None
        self.source=''
        self.index=-1
        self.shift=0
        self.synced=False
        self.revision=0
        self.animation=Tween(1.)
        self.direction=1
        self.pool=None
        self.remote=None
        self.stop=None
        self.retry_at=0.
        self.retry_delay=4
        self.metadata=None
        self.tuning=False
        self.slide=0.
        self.pages=1
        self.page=0
        self.page_override=False
        self.previous_pos=None
        self.entered_cue=False

    def close(self):
        self._cancel()
        if self.pool:self.pool.shutdown(wait=False,cancel_futures=True)

    def _cancel(self):
        if self.remote:
            # Ignore any in-flight response and prevent follow-up requests.
            self.stop.set()
            self.remote.cancel()
            self.remote=None

    def _accept(self,result,now):
        self.sheet,self.source=result
        self.revision+=1
        if self.source=='offline':
            self.retry_at=max(now+self.retry_delay,lyrics_online.retry_after())
            self.retry_delay=min(60,self.retry_delay*2)
        elif not self.sheet:
            self.retry_at=now+300

    def _stream(self,now):
        if self.remote:
            if not self.remote.done():return
            task,self.remote=self.remote,None
            self._accept(task.result(),now)
        if self.query and not self.sheet and now>=self.retry_at:
            hit=lyrics_online.cached(self.query)
            if hit:
                self._accept(hit,now)
                return
            if self.pool is None:
                self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='lyrics-online')
            self.stop=threading.Event()
            self.remote=self.pool.submit(lyrics_online.lookup,*self.query,self.stop)

    def update(self,track,visible,now,reduced=False,speed=1.,prefetch=False):
        self.slide=0.
        was_visible=self.active
        self.active=visible
        if not visible:
            self.animation.reset(1.)
            if not prefetch or track.get('status')!='Playing':
                self._cancel()
                return
        metadata=(track.get('service'),track.get('title'),track.get('artist'),track.get('length'))
        if metadata!=self.metadata:
            self.metadata=metadata
            key=identity(track)
            query=lyrics_online.signature(track,key)
        else:
            key,query=self.key,self.query
        if query!=self.query or key!=self.key:
            self._cancel()
            self.key,self.query=key,query
            self.sheet,self.source=None,''
            self.synced=False
            self.index=-1
            self.shift=0
            self.revision+=1
            self.animation.reset(1.)
            self.retry_at=now
            self.retry_delay=4
            self.tuning=False
            self._reset_pages()
            self.previous_pos=None
        had_sheet=self.sheet is not None
        self._stream(now)
        if not self.sheet or not visible:return
        pos=playback_position(track,now)
        self.synced=bool(self.sheet.times and pos is not None)
        target=self.sheet.index(pos,self.shift) if self.synced else max(0,self.index)
        if target!=self.index:
            self._reset_pages()
        if self.synced:
            self.animation.reset(1.)
            self._timed_motion(track,pos,target,was_visible and had_sheet,reduced,speed)
        else:
            if reduced or not was_visible:self.animation.reset(1.)
            self.slide=self.direction*(1-self.animation.sample(now))
        self.index=target
        self.previous_pos=pos

    def _reset_pages(self):
        self.page=0
        self.pages=1
        self.page_override=False

    def _timed_motion(self,track,pos,target,continuing,reduced,speed):
        # The two halves of the same scroll meet at the exact MPRIS cue.
        times=self.sheet.times
        lines=self.sheet.lines
        ms=pos/1000+self.shift
        if target<0:return
        end=times[target+1] if target+1<len(times) else (number(track.get('length')) or 0)/1000
        if self.pages>1 and not self.page_override and end>times[target]:
            progress=(ms-times[target])/(end-times[target])
            self.page=max(0,min(self.pages-1,int(progress*self.pages)))
        moving=(continuing and not reduced and track.get('status')=='Playing' and
                self.previous_pos is not None and 0<=pos-self.previous_pos<350000)
        if not moving or not lines[target]:
            self.entered_cue=False
            return
        if target!=self.index:
            self.entered_cue=target==self.index+1 and bool(self.line(0))
        for boundary in (target,target+1):
            if boundary==0 or boundary>=len(times):continue
            if boundary==target and not self.entered_cue:continue
            if not lines[boundary-1] or not lines[boundary]:continue
            half=min(140*speed,(times[boundary]-times[boundary-1])*.4)
            if boundary+1<len(times):half=min(half,(times[boundary+1]-times[boundary])*.4)
            distance=ms-times[boundary]
            if half>0 and abs(distance)<half:
                fraction=smooth(-half,half,distance)
                self.slide=(1-fraction) if boundary==target else -fraction
                return

    def upcoming(self):
        if self.sheet and self.synced:
            for i in range(self.index+1,len(self.sheet.lines)):
                if self.sheet.lines[i]:
                    return self.sheet.lines[i],max(0,self.sheet.times[i]-self.shift)
        return '',0

    def adjust(self,step,now,reduced,speed):
        if not self.sheet:return
        if self.synced:
            self.shift=max(-10000,min(10000,self.shift+500*step)) if step else 0
        else:
            index=max(0,min(len(self.sheet.lines)-1,self.index+step)) if step else 0
            if index!=self.index:
                self._reset_pages()
                self.direction=1 if index>self.index else -1
                self.index=index
                if not reduced:
                    self.animation.reset()
                    self.animation.retarget(1.,now,.22*speed)

    def line(self,delta):
        i=self.index+delta
        if self.sheet and 0<=i<len(self.sheet.lines):return self.sheet.lines[i]
        return ''

    def signature(self):
        return (self.revision,self.index,self.shift,self.synced,self.source,self.remote is not None,
                self.tuning,self.page,self.pages)
