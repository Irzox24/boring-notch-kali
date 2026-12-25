"""Frame-rate independent interpolation of measured audio bands; no synthetic motion."""
import math

class CompactFrames:
    """Schedule steady compact playback on the display clock, without drift."""
    def __init__(self):
        self.due=0.

    def ready(self,now,adaptive):
        if not adaptive:
            self.due=0.
            return True
        # The source supplies ~23.4 audio frames/s. Interpolate the small
        # strip at 30/s. Leave interaction and transitions at display rate.
        if now+.002<self.due:return False
        period=1/30
        if now-self.due>=period:self.due=now
        self.due+=period
        return True


class SpectrumMotion:
    def __init__(self, count=16, attack=.024, release=.073):
        self.values = [0.0] * count
        self.attack = attack
        self.release = release

    def advance(self, targets, dt):
        dt = max(0.0, min(.25, dt))
        # Every band shares these time constants. Silent frames need neither.
        attack = release = None
        for i, (old, target) in enumerate(zip(self.values, targets)):
            if old == target:
                continue
            target = max(0.0, min(1.0, target))
            if target > old:
                if attack is None:
                    attack = -math.expm1(-dt / self.attack)
                gain = attack
            else:
                if release is None:
                    release = -math.expm1(-dt / self.release)
                gain = release
            value = old + (target - old) * gain
            self.values[i] = target if abs(value - target) < .001 else value
        return self.values


class Tween:
    """Time-based, retargetable scalar. Reversing never jumps in position."""
    def __init__(self, value=0.0, cubic=False):
        self.natural=False
        self.cubic = cubic
        self.reset(value)

    def reset(self, value=0.0):
        """Stop at a fixed value without discarding the selected easing."""
        self.value = self.origin = self.target = float(value)
        self.started = 0.0
        self.duration = 0.0

    def sample(self, now):
        if not self.duration:
            return self.value
        t = max(0.0, min(1.0, (now-self.started)/self.duration))
        # Quintic easing: zero endpoint speed and acceleration.
        s = t*t*(3-2*t) if self.cubic else t*t*t*(t*(6*t-15)+10)
        if self.natural:
            # Front-load the movement slightly while keeping both endpoints still.
            s=t*t*(3-2*t)+1.8*t*t*(1-t)*(1-t)
        self.value = self.origin + (self.target-self.origin)*s
        if t == 1.0:
            self.value = self.target
            self.duration = 0.0
        return self.value

    def retarget(self, target, now, duration):
        self.sample(now)
        if target == self.target:
            return
        self.origin, self.target = self.value, float(target)
        self.started = now
        self.duration = duration * max(.35, abs(self.target-self.origin))
        if not self.duration:
            self.value = self.target


class HudMotion:
    """Keep the last HUD through its fade. Repeated keys only move the bar."""
    def __init__(self):
        self.item=None
        self.alpha=Tween(cubic=True)
        self.level=Tween(cubic=True)

    def update(self, hud, now, speed, reduced):
        if hud:
            label,value,_=hud
            level=float(value)/100.
            if reduced or not self.item or self.item[0]!=label:
                self.level.reset(level)
            else:
                self.level.retarget(level,now,.24*speed)
            self.item=(label,value)
        if reduced:
            if self.alpha.duration or self.alpha.value!=bool(hud):
                self.alpha.reset(bool(hud))
        else:
            self.alpha.retarget(float(bool(hud)),now,(.14 if hud else .20)*speed)
        if not hud and self.item and not self.alpha.value:
            self.item=None
            self.level.reset()

    @property
    def moving(self):
        return bool(self.alpha.duration or self.level.duration)


def mix(a, b, t):
    return a+(b-a)*t


def smooth(a, b, v):
    t=max(0., min(1., (v-a)/(b-a)))
    return t*t*(3-2*t)


def playing_track(track):
    return track.get('status')=='Playing' and bool((track.get('title') or '').strip())


class NotchMotion:
    COMPACT_W, COMPACT_H = 260, 30
    ANNOUNCE_W = 352
    STRIP_HOLD = 1.2
    EXPANDED_W, EXPANDED_H = 600, 190
    def __init__(self):
        self.open = Tween(cubic=True)
        self.strip = Tween(cubic=True)
        self.fold_at = None
        self.playing = False
        self.banner = Tween()
        self.last_track = None
        self.song_until = 0.
        self.banner_until = 0.
        self.reduced = False
        self.speed = 1.
        self.banner_time = 2.6
        self.track_banner = True

    def observe(self, track, now, blocked=False):
        self.playing = playing_track(track)
        if not self.playing:
            # A newly opened player can publish a paused song before the user
            # presses Play. Only consecutive playing tracks can be a song change.
            self.last_track = None
            self.song_until = 0.
            return
        title, artist = track['title'].strip(), track.get('artist')
        if blocked:
            # A song must never prolong a notification or a volume HUD.
            self.song_until = 0.
        elif self.last_track and self.track_banner and not self.open.target and not self.strip.value:
            old_title, old_artist = self.last_track
            if title != old_title or (artist and old_artist and artist != old_artist):
                self.song_until = now+self.banner_time
        self.last_track = (title, artist)

    @property
    def moving(self):
        return bool(self.open.duration or self.strip.duration)

    def set_open(self, expanded, now):
        p, _, _, _ = self.frame(now)
        self.fold_at = None
        self.open.retarget(float(expanded), now, .10 if self.reduced else self.speed*(.40 if expanded else .34))
        if expanded:
            # Freeze a partially folded strip while the dashboard grows over it.
            self.strip.reset(self.strip.value)
        elif self.playing and not self.reduced and p == 1:
            # At full expansion the strip and panel share their outer width.
            self.strip.reset(1.)
            self.fold_at = now + self.open.duration + self.STRIP_HOLD
        else:
            self.strip.retarget(0., now, .10 if self.reduced else .36*self.speed)

    def frame(self, now):
        show = now < max(self.banner_until, self.song_until)
        self.banner.retarget(float(show), now, .10 if self.reduced else self.speed*(.32 if show else .28))
        p, b = self.open.sample(now), self.banner.sample(now)
        if self.fold_at is not None and (now >= self.fold_at or not self.playing):
            self.strip.retarget(0., min(now,self.fold_at), .38*self.speed)
            self.fold_at = None
        if p == 1 and self.open.target == 1 and self.strip.value:
            self.strip.reset()
        strip = self.strip.sample(now)
        # Width leads height on expansion. Both directions use the same path.
        span = p + .52*p*(1-p)
        small = mix(self.COMPACT_W, self.ANNOUNCE_W, b)
        width = mix(mix(small, self.EXPANDED_W, strip), self.EXPANDED_W, span)
        height = mix(self.COMPACT_H, self.EXPANDED_H, p)
        return p, b, width, height


def input_rows(canvas_w, width, height, zoom=1.,radius=20):
    """Conservative input outline: transparent shoulders/corners do not eat clicks."""
    left = (canvas_w-width)/2
    wing = min(14*zoom, width/10)
    r = min(radius*zoom, height*.43)
    # Mirror the curved notch outline; conservative circular bottom corners.
    for y in range(max(0, int(height))):
        inset=wing
        if y+.5>height-r:
            dy=y+.5-(height-r)
            inset += r-math.sqrt(max(0,r*r-dy*dy))
        x=math.ceil(left+inset)
        end=math.floor(left+width-inset)
        if end>x:
            yield (x,y,end-x,1)


def input_rectangles(canvas_w, width, height, zoom=1., radius=20):
    """Merge adjacent input rows with identical bounds for Cairo regions."""
    count = 0
    for x, y, w, _ in input_rows(canvas_w, width, height, zoom, radius):
        if count:
            if x == left and w == span and y == top + count:
                count += 1
                continue
            yield left, top, span, count
        left, top, span, count = x, y, w, 1
    if count:
        yield left, top, span, count


def title_offset(elapsed, distance, speed):
    """Hold both endpoints and ramp velocity over the first and last 250 ms."""
    if distance <= 0:
        return 0., False
    hold = 1.3
    ramp = min(.25, distance/speed)
    travel = distance/speed + ramp
    half = hold + travel
    phase = max(0., elapsed) % (2*half)
    forward = phase < half
    t = phase % half - hold
    if t <= 0:
        return (0. if forward else distance), False
    if t < ramp:
        offset = speed*t*t/(2*ramp)
    elif t > travel-ramp:
        offset = distance-speed*(travel-t)**2/(2*ramp)
    else:
        offset = speed*(t-ramp/2)
    return (offset if forward else distance-offset), True
