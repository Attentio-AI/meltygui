"""Shared by the training-run views (lines, cursor, span, readout, chips, checklist and their
composites): where a zero-based step sits across a box, and the colour of a named series.

Every step range is inclusive, `(lo, hi)` with `lo <= hi`. `lo == hi` sits at the middle.
To change how steps map to pixels, change `to_x` and `to_step` together.
"""
import colorsys
import math
import zlib

SATURATION = .62                # levers of a series' colour
VALUE = .95


def to_x(step, span, width):
    """The x of `step` in a box `width` wide that shows the inclusive `span`."""
    lo, hi = span
    if hi <= lo:
        return width * .5
    return (step - lo) / (hi - lo) * width


def to_step(x, span, width):
    """The whole step nearest to `x`, clamped to `span`."""
    lo, hi = span
    if hi <= lo or width <= 0:
        return int(lo)
    step = lo + round(x / width * (hi - lo))
    return int(min(max(step, lo), hi))


def whole(series):
    """The inclusive range of every step in `series` (name -> sequence); (0, 0) when it is empty."""
    longest = max((len(values) for values in series.values()), default=0)
    return 0, max(longest - 1, 0)


def tone(name):
    """The RGBA colour of the series `name`: the same in every view and every run."""
    hue = (zlib.crc32(str(name).encode()) % 360) / 360.
    return (*colorsys.hsv_to_rgb(hue, SATURATION, VALUE), 1.)


def ticks(lo, hi, room, gap=80.):
    """Whole-number tick steps inside `[lo, hi]` at least `gap` pixels apart in `room` pixels."""
    if hi <= lo or room <= 0:
        return [lo]
    rough = (hi - lo) * gap / room
    base = 10 ** math.floor(math.log10(max(rough, 1)))
    every = next(base * k for k in (1, 2, 5, 10) if base * k >= rough)
    every = max(int(every), 1)
    first = -(-lo // every) * every
    return list(range(int(first), int(hi) + 1, every))
