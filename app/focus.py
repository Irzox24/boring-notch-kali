"""Session timer. The GTK idle clock checks deadlines even while collapsed."""
import math

PRESETS=(5,15,25,45,60)

class Focus:
    def __init__(self):
        self.reset(25)

    def reset(self, minutes=None):
        if minutes is not None:
            if minutes not in PRESETS:
                raise ValueError(minutes)
            self.minutes=minutes
        self.left=self.minutes*60
        self.deadline=None

    def toggle(self,now):
        if self.deadline is None:
            if not self.left:
                self.reset()
            self.deadline=now+self.left
        else:
            self.left=max(0,self.deadline-now)
            self.deadline=None

    def tick(self,now):
        if self.deadline is None:
            return False
        self.left=max(0,self.deadline-now)
        if self.left:
            return False
        self.deadline=None
        return True

    @property
    def label(self):
        m,s=divmod(math.ceil(self.left),60)
        return f'{m:02}:{s:02}'

    @property
    def state(self):
        if self.deadline is not None: return 'Running'
        if not self.left: return 'Complete'
        return 'Ready' if self.left==self.minutes*60 else 'Paused'

    @property
    def badge(self):
        return self.label if self.state in ('Running','Paused') else ''

class Pomodoro(Focus):
    def __init__(self):
        self.enabled=False
        super().__init__()

    def reset(self,minutes=None):
        self.rounds=0
        self.phase='Focus'
        self.work=minutes or getattr(self,'work',25)
        super().reset(self.work)

    def tick(self,now):
        if not super().tick(now):return False
        if self.enabled:
            if self.phase=='Focus':
                self.rounds+=1
                self.phase='Long break' if self.rounds%4==0 else 'Break'
                duration=15 if self.rounds%4==0 else 5
            else:
                self.phase='Focus'
                duration=self.work
            super().reset(duration)
            self.toggle(now)
        return True
