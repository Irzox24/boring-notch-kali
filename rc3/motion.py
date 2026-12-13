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
    def __init__(self, value=0.0):
        self.value = self.origin = self.target = float(value)
        self.started = 0.0
        self.duration = 0.0

    def sample(self, now):
        if not self.duration:
            return self.value
        t = max(0.0, min(1.0, (now-self.started)/self.duration))
        # Quintic easing: zero endpoint speed and acceleration.
        s = t*t*t*(t*(6*t-15)+10)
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
    EXPANDED_W, EXPANDED_H = 600, 190
    def __init__(self):
        self.open = Tween()
        self.banner = Tween()
        self.last_track = None
        self.banner_until = 0.
        self.reduced = False
        self.speed = 1.
        self.banner_time = 2.6
        self.track_banner = True

    def observe(self, track, now):
        key = (track.get('title'), track.get('artist'))
        if not key[0]:
            return
        if self.track_banner and self.last_track is not None and key != self.last_track:
            self.banner_until = now+self.banner_time
        self.last_track = key

    def set_open(self, expanded, now):
        self.open.retarget(float(expanded), now, .10 if self.reduced else self.speed*(.36 if expanded else .29))

    def frame(self, now):
        self.banner.retarget(float(now < self.banner_until), now, .10 if self.reduced else self.speed*(.32 if now < self.banner_until else .28))
        p, b = self.open.sample(now), self.banner.sample(now)
        width = mix(mix(self.COMPACT_W, self.ANNOUNCE_W, b), self.EXPANDED_W, p)
        height = mix(self.COMPACT_H, self.EXPANDED_H, p)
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
