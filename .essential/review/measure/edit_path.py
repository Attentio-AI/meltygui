"""One reading position in two versions of a text.

The diff of two texts is a path: every step takes a line of the old one, of the new one, or of
both. `progress` counts the lines of both that lie behind a place on it, so one number says
where both panes stand. An insertion or a deletion is a stretch of the path like any other:
one side waits while the other is read.

    reading = Reading()
    path = EditPath(old_lines, new_lines)           # once per pair of versions
    scrolls = reading.frame(path, panes, wheel)     # every frame: where each pane scrolls to

A pane is anything with `scroll`, `reach` (its largest scroll), `focus` (pixels from its top to
the level where the two texts are held together), `top(line)` (content pixels above a fractional
line) and `line(y)` (the fractional line at a content pixel). How a pane lays out its lines is
its own business: it is only asked about places near the reading position.
"""
import math
from bisect import bisect_right
from difflib import SequenceMatcher

PRECISION = 1e-9    # Lever: lines a search may be off by. Each halving asks both panes for one place.
HAIR = 1e-6         # Pixels: places nearer than this are one place, so a search's error never shows as a pixel.


class EditPath:
    """The diff of two lists of lines as one path through both."""

    def __init__(self, old, new):
        self.chunks = SequenceMatcher(None, old, new).get_opcodes()
        self.starts = [chunk[1] for chunk in self.chunks], [chunk[3] for chunk in self.chunks]
        self.passed = [chunk[1] + chunk[3] for chunk in self.chunks]
        self.length = len(old) + len(new)

    def lines(self, progress):
        """The (old, new) fractional lines at `progress`. Inside a chunk both sides move in
        proportion, so a side with nothing in it stands still."""
        if not self.chunks:
            return 0., 0.
        _, i, j, p, q = self.chunks[max(bisect_right(self.passed, progress) - 1, 0)]
        share = min(max((progress - i - p) / (j - i + q - p), 0.), 1.)
        return i + share * (j - i), p + share * (q - p)

    def progress(self, side, line):
        """A place where `side` (0 old, 1 new) stands at `line`."""
        if not self.chunks:
            return 0.
        _, i, j, p, q = self.chunks[max(bisect_right(self.starts[side], line) - 1, 0)]
        start, size = ((i, j - i), (p, q - p))[side]
        share = min(max((line - start) / size, 0.), 1.) if size else 0.
        return i + p + share * (j - i + q - p)


def places(path, panes, progress):
    """Each pane's scroll with its line at `progress` on the focus, as far as its range allows."""
    return [min(max(pane.top(line) - pane.focus, 0.), pane.reach) for pane, line in zip(panes, path.lines(progress))]


def offsets(path, panes, progress):
    """The same in whole pixels, as the panes are scrolled: never past a range that ends between two.
    (A place a hair under a half pixel rounds as the half does.)"""
    return [float(min(math.floor(place + .5 + HAIR), math.floor(pane.reach)))
            for pane, place in zip(panes, places(path, panes, progress))]


def search(near, far, holds):
    """Between `near`, where `holds` is true, and `far`, where it is not: the places on either side of the turn."""
    while abs(far - near) > PRECISION:
        middle = (near + far) / 2
        near, far = (middle, far) if holds(middle) else (near, middle)
    return near, far


def advance(path, panes, progress, pixels):
    """Read on until the pane with more to show has scrolled `pixels`. Stretches where neither
    pane can move (both folded, both at an end) take no wheel at all."""
    start = places(path, panes, progress)

    def short(at):
        return max(abs(now - was) for now, was in zip(places(path, panes, at), start)) < abs(pixels)

    def ahead(distance):
        return min(max(progress + math.copysign(distance, pixels), 0.), path.length)

    distance, near, far = 1., progress, ahead(1.)
    while short(far) and far != ahead(math.inf):    # look twice as far each time, then halve onto the place
        distance *= 2
        near, far = far, ahead(distance)
    return search(near, far, short)[1]


def follow(path, panes, leader):
    """A pane went somewhere by itself: the reading position goes to its line on the focus.
    Where that leaves a choice (the leader has nothing to show there, or is at an end), the
    other pane stays as near to its own place as the leader's allows."""
    near, far = (path.progress(side, panes[side].line(panes[side].scroll + panes[side].focus))
                 for side in (leader, 1 - leader))

    def still(at):
        return abs(places(path, panes, at)[leader] - panes[leader].scroll) < HAIR

    return far if still(far) else search(near, far, still)[0]


class Reading:
    """The reading position: `progress` on the edit path, tied to the panes or not."""
    tied = True         # False: the panes go their own ways

    def __init__(self):
        self.progress, self.path, self.focuses = 0., None, None

    def frame(self, path, panes, wheel=0., prefer=0):
        """One frame: returns the scroll of each pane.

        Whatever happens inside a pane leaves that pane alone: one that is not where the
        position puts it has scrolled or folded and takes the position along. After an edit
        (another `path`) that is `prefer`, the pane being worked in. A wheel frame allows each
        pane the wheel's own distance, since the pane under it has scrolled already, and then
        the wheel (pixels, down positive) moves the position whichever pane it turned over.
        What happens to both at once, a window that changes height, moves neither: the panes
        are put where the position still is."""
        if not self.tied:
            self.path = self.focuses = None
            return [pane.scroll for pane in panes]
        edited, self.path = path is not self.path, path
        was, self.focuses = self.focuses, [pane.focus for pane in panes]
        aim = offsets(path, panes, self.progress)
        slack = abs(wheel) + 1 if wheel else 0.
        strayed = [side for side in (prefer, 1 - prefer) if abs(panes[side].scroll - aim[side]) > slack]
        if was is not None and was != self.focuses:
            return aim
        if strayed:
            self.progress = follow(path, panes, prefer if edited else strayed[0])
        elif wheel:
            self.progress = advance(path, panes, self.progress, wheel)
        return offsets(path, panes, self.progress)
