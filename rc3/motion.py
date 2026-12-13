"""Frame-rate independent interpolation of measured audio bands; no synthetic motion."""
import math

class SpectrumMotion:
    def __init__(self, count=16, attack=.024, release=.073):
        self.values = [0.0] * count
        self.attack = attack
        self.release = release

    def advance(self, targets, dt):
        dt = max(0.0, min(.25, dt))
        for i, (old, target) in enumerate(zip(self.values, targets)):
            target = max(0.0, min(1.0, target))
            tau = self.attack if target > old else self.release
            value = old + (target - old) * -math.expm1(-dt / tau)
            self.values[i] = target if abs(value - target) < .001 else value
        return self.values


class Tween:
    """Time-based, retargetable scalar. Reversing never jumps in position."""
    def __init__(self, value=0.0, cubic=False):
        self.cubic = cubic
        self.value = self.origin = self.target = float(value)
        self.started = 0.0
        self.duration = 0.0

    def sample(self, now):
        if not self.duration:
            return self.value
        t = max(0.0, min(1.0, (now-self.started)/self.duration))
        # Quintic easing: zero endpoint speed and acceleration.
        s = t*t*(3-2*t) if self.cubic else t*t*t*(t*(6*t-15)+10)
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


def mix(a, b, t):
    return a+(b-a)*t


def smooth(a, b, v):
    t=max(0., min(1., (v-a)/(b-a)))
    return t*t*(3-2*t)


class NotchMotion:
    COMPACT_W, COMPACT_H = 260, 30
    ANNOUNCE_W = 352
    STRIP_H = 54
    STRIP_HOLD = 1.2
    EXPANDED_W, EXPANDED_H = 600, 190
    def __init__(self):
        self.open = Tween(cubic=True)
        self.strip = Tween(cubic=True)
        self.fold_at = None
        self.playing = False
        self.banner = Tween()
        self.last_track = None
        self.banner_until = 0.
        self.reduced = False
        self.speed = 1.
        self.banner_time = 2.6
        self.track_banner = True

    def observe(self, track, now):
        key = (track.get('title'), track.get('artist'))
        self.playing = bool(key[0]) and track.get('status') == 'Playing'
        if not key[0]:
            return
        if self.track_banner and not self.open.target and not self.strip.value and self.last_track is not None and key != self.last_track:
            self.banner_until = now+self.banner_time
        self.last_track = key

    @property
    def moving(self):
        return bool(self.open.duration or self.strip.duration)

    def set_open(self, expanded, now):
        p, _, _, _ = self.frame(now)
        self.fold_at = None
        self.open.retarget(float(expanded), now, .10 if self.reduced else self.speed*(.40 if expanded else .34))
        if expanded:
            # Freeze a partially folded strip while the dashboard grows over it.
            self.strip = Tween(self.strip.value, cubic=True)
        elif self.playing and not self.reduced and p == 1:
            # At full expansion the strip and panel share their outer width.
            self.strip = Tween(1., cubic=True)
            self.fold_at = now + self.open.duration + self.STRIP_HOLD
        else:
            self.strip.retarget(0., now, .10 if self.reduced else .36*self.speed)

    def frame(self, now):
        self.banner.retarget(float(now < self.banner_until), now, .10 if self.reduced else self.speed*(.32 if now < self.banner_until else .28))
        p, b = self.open.sample(now), self.banner.sample(now)
        if self.fold_at is not None and (now >= self.fold_at or not self.playing):
            self.strip.retarget(0., min(now,self.fold_at), .38*self.speed)
            self.fold_at = None
        if p == 1 and self.open.target == 1 and self.strip.value:
            self.strip = Tween(cubic=True)
        strip = self.strip.sample(now)
        # Width leads height on expansion. Both directions use the same path.
        span = p + .52*p*(1-p)
        small = mix(self.COMPACT_W, self.ANNOUNCE_W, b)
        width = mix(mix(small, self.EXPANDED_W, strip), self.EXPANDED_W, span)
        height = mix(mix(self.COMPACT_H, self.STRIP_H, strip), self.EXPANDED_H, p)
        return p, b, width, height


def input_rows(canvas_w, width, height):
    """Conservative input outline: transparent shoulders/corners do not eat clicks."""
    left = (canvas_w-width)/2
    wing = min(14, width/10)
    r = min(20, height*.43)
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
