"""Line alignment between two versions of one text, and the scroll position map across it.

Positions are fractional 0-based lines. Line n covers [n, n + 1).
"""

from bisect import bisect_right
from difflib import SequenceMatcher

# Most aligned lines each side of an insert or delete that share its scroll. A gap borrows
# no more than its own size. With room on both sides, small ones pass at up to 1.5x and
# larger ones at (gap + 2 * BORROW) / (2 * BORROW). Raise for a gentler crossing, lower to
# keep more lines exactly aligned.
BORROW = 6


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
    """The sample as (old, new)."""
    head = ['"""Camera response"""', 'EXPOSURE = 1.0', 'GAMMA = 1.2', 'WHITE = 4.0', '']
    first = ['', 'def exposure(signal):', '    return signal * EXPOSURE', '', '']
    second = ['', 'def exposure(signal):', '    scaled = signal * EXPOSURE',
              '    return max(0, scaled) ** GAMMA', '', '']
    gate = ['SHADOW_END = 0.25', '']
    bridge = ['', 'def blend(a, b, f):', '    return a + f * (b - a)', '', 'MID_START = 0.3']
    common = bridge + points('mid', 34) + ['MID_END = 0.68', '']
    tail = ['', 'HIGHLIGHT_START = 0.7'] + points('highlight', 39) + [
        '', 'def finish(signal):', '    return min(WHITE, exposure(signal))', '', 'OUTPUT = finish(1.0)']
    old = head + first + points('shadow', 23) + gate + common + points('legacy', 47) + tail
    new = head + second + points('shadow', 23) + gate + points('toe', 72) + common + tail
    new[1] = 'EXPOSURE = 1.5'
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


def split_lines(text):
    """Lines as an editor counts them: only a newline splits, and empty text is one empty line."""
    return text.removesuffix('\n').split('\n')


class Alignment:
    """Matches old to new once. `map` is a cheap lookup, so keep the instance until a text changes.

    blocks: difflib opcodes (tag, old_start, old_end, new_start, new_end), equal ones included.
    """

    def __init__(self, old: str, new: str):
        a, b = split_lines(old), split_lines(new)
        self.blocks = SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        self.knots = seams(self.blocks, len(a), len(b))
        # Each wheel step advances one shared distance. The longer side of each span sets its length.
        self.axis = [0.]
        for x0, x1, y0, y1 in zip(self.knots[0], self.knots[0][1:], self.knots[1], self.knots[1][1:]):
            self.axis.append(self.axis[-1] + max(x1 - x0, y1 - y0))

    def map(self, side: int, pos: float) -> float:
        """The position on the other side. Past either end it continues line for line."""
        return self.interpolate(self.knots[side], self.knots[1 - side], pos)

    def distance(self, side, line):
        return self.interpolate(self.knots[side], self.axis, line)

    def line(self, side, distance):
        return self.interpolate(self.axis, self.knots[side], distance)

    @staticmethod
    def interpolate(here, there, pos):
        i = bisect_right(here, pos) - 1
        if i < 0:
            return pos - here[0] + there[0]
        step = pos - here[i]
        if i + 1 < len(here):
            width, other = here[i + 1] - here[i], there[i + 1] - there[i]
            if width != other:
                step = step / width * other
        return there[i] + step


def seams(blocks, old_end, new_end):
    """Matching (old, new) positions where the scroll rate changes.

    Same-size replacements stay line for line. Two gaps never borrow past the middle of
    the lines between them, so that middle is always aligned.
    """
    gaps = [block[1:] for block in blocks if block[2] - block[1] != block[4] - block[3]]
    old, new = [0.0], [0.0]
    for n, (i1, i2, j1, j2) in enumerate(gaps):
        reach = min(BORROW, abs((i2 - i1) - (j2 - j1)))
        before = min(reach, (i1 - gaps[n - 1][1]) / 2 if n else i1)
        after = min(reach, (gaps[n + 1][0] - i2) / 2 if n + 1 < len(gaps) else old_end - i2)
        for x, y in ((i1 - before, j1 - before), (i2 + after, j2 + after)):
            if x > old[-1]:
                old.append(float(x))
                new.append(float(y))
    if old_end > old[-1]:
        old.append(float(old_end))
        new.append(float(new_end))
    return old, new
