"""Parse bounded LRC or plain text from the lyrics provider in memory."""
from bisect import bisect_right
from dataclasses import dataclass
import math
import re


MAX_BYTES = 512 * 1024
MAX_LINES = 8192
MAX_LINE = 4096
_STAMP = re.compile(r'\[([0-9]{1,4}):([0-5][0-9])(?:[.,]([0-9]{1,6}))?\]')
_WORD = re.compile(r'<[0-9]{1,4}:[0-5][0-9](?:[.,][0-9]{1,6})?>')
_TAG = re.compile(r'\[([a-zA-Z][\w-]*):([^\]]*)\]')


@dataclass(frozen=True)
class Lyrics:
    lines: tuple[str, ...]
    times: tuple[int, ...] = ()

    def index(self, position_us, shift_ms=0):
        """Return the active line, or -1 before playback reaches the first cue."""
        if not self.times:
            return 0
        if type(position_us) not in (int, float) or position_us < 0:
            return -1
        if isinstance(position_us, float) and not math.isfinite(position_us):
            return -1
        return bisect_right(self.times, position_us // 1000 + shift_ms) - 1


def parse(text):
    """Parse UTF-8 text. A positive global offset advances every cue."""
    if not isinstance(text, str) or len(text) > MAX_BYTES or len(text.encode()) > MAX_BYTES:
        raise ValueError('Invalid or oversized lyrics')
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text):
        raise ValueError('Invalid control character')
    timed, plain = [], []
    offset = 0
    for raw in text.lstrip('\ufeff').splitlines():
        if len(raw) > MAX_LINE:
            raise ValueError('Line too long')
        line = raw.strip()
        stamps = []
        while line.startswith('['):
            stamp = _STAMP.match(line)
            if stamp:
                minutes, seconds, fraction = stamp.groups()
                ms = int(((fraction or '') + '000')[:3])
                stamps.append((int(minutes) * 60 + int(seconds)) * 1000 + ms)
                line = line[stamp.end():].lstrip()
                continue
            tag = _TAG.match(line)
            if not tag:
                if re.match(r'\[[0-9]+:', line):
                    raise ValueError('Invalid timestamp')
                break
            if tag[1].lower() == 'offset':
                value = tag[2].strip()
                if not re.fullmatch(r'[+-]?[0-9]{1,9}', value):
                    raise ValueError('Invalid offset')
                offset = int(value)
            line = line[tag.end():].lstrip()
        if stamps:
            # Enhanced LRC word cues are not part of the visible line. Keep
            # empty timed lines so a preceding line ends during a break.
            line = _WORD.sub('', line).strip()
            timed.extend((ms, line) for ms in stamps)
        elif line:
            plain.append(line)
        if len(timed) + len(plain) > MAX_LINES:
            raise ValueError('Too many lines')
    if timed:
        timed.sort(key=lambda cue: cue[0])
        lines = tuple(line for _, line in timed)
        if any(lines):
            return Lyrics(lines, tuple(ms - offset for ms, _ in timed))
    elif plain:
        return Lyrics(tuple(plain))
    raise ValueError('No lyrics found')
