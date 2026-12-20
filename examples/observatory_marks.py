"""The observatory with the log drawn on the altitude curve: one mark per event of the picked target.

    .venv/bin/python examples/observatory_marks.py

The idea tried after using examples/observatory.py: having found "Cloud passed over M 31" in the
log, I wanted to see where on M 31's night it happened. Each event that names the picked target
is a tick at its time: kept frames short and dim, rejections tall and red, a meridian flip tall
and yellow. Hover near a tick to read its line above the curve. Everything else is the original
app, imported; this file only swaps its `sky` view. The night is the same Night.pkl.

Levers: `Marks` colours, NEAR for how close the pointer must be, `kind` for what counts as which.
"""
import re

import observatory as app
from meltygui import gui, imgui

NEAR = 6.                       # pixels from a tick that still show its line


class Marks:
    kept = (.55, .80, 1.0, .35)
    bad = (1.4, .35, .25, 1.)               # above white on an HDR display
    flip = (1.5, 1.2, .3, 1.)
    note = (.92, .94, .96, 1.)
    back = (.05, .07, .10, .85)


def kind(line):
    if 'rejected' in line:
        return Marks.bad
    if 'flip' in line:
        return Marks.flip
    return Marks.kept if line.split('  ', 1)[1].startswith('Saved') else None


def marks(key, events):
    """(hours after dusk, colour, line) of each event naming `key` as a whole designation."""
    named = re.compile(rf'(?<![\w-]){re.escape(key)}(?![\w-])')
    found = []
    for line in events:
        colour = kind(line)
        if colour is not None and named.search(line):
            hh, mm, ss = (int(part) for part in line[:8].split(':'))
            found.append(((hh - app.NIGHT.hour - app.LOCAL) % 24 + mm / 60. + ss / 3600., colour, line))
    return found


@gui(height=app.HEIGHT)
def sky(input_value: str, hours=0., spans=(), width=0., height=0., event=None):
    """The original curve, then the marks of the picked target and the line of the one under the pointer."""
    event.mouse_moved()
    bottom = app.chart(input_value, hours, spans, width, height)
    ink = imgui.get_window_draw_list()
    x = lambda h: h / app.HOURS * width
    best, line = (True, NEAR), None             # a reject or a flip in reach wins over a nearer kept frame
    for at, colour, text in marks(input_value, app.Night.events):
        tall = 10. if colour is Marks.kept else bottom * .45
        ink.add_line(x(at), bottom - tall, x(at), bottom, colour, 2.)
        rank = (colour is Marks.kept, abs(event.x - x(at)))
        if event.is_hovered() and rank[1] < NEAR and rank < best:
            best, line = rank, text
    if line is not None:
        size = imgui.calc_text_size(line)
        ink.add_rect_filled(2., 2., min(size.x + 10., width - 2.), size.y + 8., Marks.back, 4.)
        ink.push_clip_rect(2., 2., width - 6., size.y + 8., True)
        ink.add_text(6., 6., Marks.note, line)
        ink.pop_clip_rect()


app.sky = sky                   # `target` looks `sky` up when it runs
