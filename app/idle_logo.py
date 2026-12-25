"""Compact logo clock and playback handoff."""
from motion import playing_track, smooth
from settings import seconds


def eligible(settings, track, timer):
    if settings['idle_style']=='Classic' or (timer and settings['compact_timer']):
        return False
    if track.get('status')=='Paused' and track.get('title'):
        return settings['idle_paused']
    return not playing_track(track)


class LogoCycle:
    def __init__(self):
        self.phase=0.    # 0 = ROG, 1 = Kali
        self.elapsed=0.
        self.last=None
        self.moving=False
        self.config=None

    def update(self,now,visible,style,hold,speed,reduced):
        # Freeze while the notch morphs, shows a HUD, or is hidden. Resuming
        # from the very same slice avoids jumps on an interrupted collapse.
        config=(style,hold,speed,reduced)
        if self.config!=config:
            self.config=config
            self.elapsed=0.
            self.phase=float(style=='Kali')
            self.last=None
        if not visible or reduced or style!='ROG / Kali':
            self.last=None
            self.moving=False
            return
        if self.last is not None:
            self.elapsed+=max(0.,now-self.last)
        self.last=now
        rest=seconds(hold)
        half=rest+.64*speed
        self.elapsed%=2*half
        position=self.elapsed%half
        self.moving=position>=rest
        p=smooth(rest,half,position)
        self.phase=p if self.elapsed<half else 1-p
