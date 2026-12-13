"""Frame-rate independent interpolation of measured audio bands; no synthetic motion."""
import math

class SpectrumMotion:
    def __init__(self, count=16, attack=.025, release=.055):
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
