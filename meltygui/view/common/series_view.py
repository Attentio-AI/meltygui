"""What the curve views share: a run's colour and where a step sits across a box.

    x = place(step, span, width)        # span = (lo, hi), inclusive integer steps
    step = step_at(event.x, span, width)
    low, high = bounds(series, span)    # series = {name: sequence of floats}

The colour of a run follows its name, so a run keeps its colour while the selection around it
changes. The levers are the saturation and value in `ink`.
"""
import colorsys
import zlib

import numpy as np

SATURATION = .62
VALUE = 1.
ARRAYS = {}                     # name -> array(name, values), kept so a still run costs nothing


def ink(name, alpha=1.):
    """The colour of the run `name`: a hue from its name."""
    hue = zlib.crc32(str(name).encode()) / 2 ** 32
    return (*colorsys.hsv_to_rgb(hue, SATURATION, VALUE), alpha)


def place(step, span, width):
    """The x of `step` in a box `width` wide: `lo` at the left edge, `hi` at the right."""
    lo, hi = span
    if hi <= lo:
        return width * .5
    return (step - lo) / (hi - lo) * width


def step_at(x, span, width):
    """The step nearest to `x`, kept inside `span`."""
    lo, hi = span
    if hi <= lo or width <= 0:
        return lo
    return min(max(round(lo + x / width * (hi - lo)), lo), hi)


def array(name, values):
    """(values, floats, low, high) of a run: non finite ones are nan in the floats, low and high are
    the range of the finite ones. Kept while the run stays the same object."""
    held = ARRAYS.get(name)
    if held is not None and held[0] is values:
        return held
    if len(ARRAYS) > 4096:
        ARRAYS.clear()
    made = np.asarray(values, dtype=float)
    made = np.where(np.isfinite(made), made, np.nan)
    finite = made[~np.isnan(made)]
    held = ARRAYS[name] = (values, made, finite.min(initial=np.inf), finite.max(initial=-np.inf))
    return held


def extent(arrays, span):
    """`bounds` on arrays: the lowest and highest finite value within `span`."""
    lo, hi = max(span[0], 0), span[1] + 1
    low, high = np.inf, -np.inf
    for _, values, whole_low, whole_high in arrays:
        if lo == 0 and hi >= len(values):           # the whole run: its range was found with it
            found = whole_low, whole_high
        else:
            part = values[lo:hi]
            found = (np.nanmin(part), np.nanmax(part)) if part.size and not np.isnan(part).all() else (np.inf, -np.inf)
        low, high = min(low, found[0]), max(high, found[1])
    if low > high:
        return 0., 1.
    if low == high:
        return low - .5, high + .5
    return float(low), float(high)


def bounds(series, span):
    """The lowest and highest finite value of all `series` within `span`; (0, 1) when there is none.
    A flat curve gets a unit of room around it."""
    return extent([array(name, values) for name, values in series.items()], span)
