"""Two inputs, their squares, and a third view that says which result belongs to which input.

    .venv/bin/python examples/relate_numbers.py

`x` holds -2 and 2, so both results are 4. The app draws the two dicts and calls `follow(x, y, square)`
over them. Nothing is passed from the two views to the third: it is given the same two dicts, asks where
each is drawn (`shown`) and joins their rows by key.

Try: before any edit, read the slopes on the wires. The two fours differ there: nudge `a` up and its
square falls by 4 for every 1, nudge `b` up and its square rises by 4. Then drag or type a number on the
left. Its wire lights up and says where the input and its result came from, until the other one changes.
"""
from meltygui import gui, imgui, os_window, shown
from meltygui.rust import draw_any

FALLS, RISES = (1., .42, .28), (.30, .72, 1.)   # a result that goes down as its input goes up, and one that goes up
LIT = 1.8           # how much brighter the wire of the last change is (above white is fine)
NUDGE = 1e-4        # how far an input is moved to see what it moves, as a share of it
PIECES = 28         # pieces a wire's curve is drawn in


def slopes(f, x):
    """{(input, result): dy/dx} for each number of `f(x)` that moves when that number of `x` is nudged."""
    found, base = {}, f(x)
    for key, value in x.items():
        step = NUDGE * max(abs(value), 1.)
        down, up = (f({**x, key: value + move}) for move in (-step, step))
        # (Compared with the result, not by the slope: at the bottom of a square the slope is 0 and it still depends.)
        found.update({(key, out): (up[out] - down[out]) / (2 * step) for out in base if not down[out] == base[out] == up[out]})
    return found


class Trace:
    """What `follow` keeps between runs: both dicts as last seen, and as they were before the last inputs to change did."""

    def __init__(self):
        self.last = self.start = {}, {}
        self.moved = []
        self.wires = {}         # {(input, result): (from, to, label, whether it is lit)} as last drawn

    def see(self, x, y):
        # (In the frame of an edit this can come first with the new x and the old y: only `start` is taken from the past.)
        moved = [key for key in x if key in self.last[0] and x[key] != self.last[0][key]]
        if moved and moved != self.moved:       # (the same one going on, as in a drag, keeps where it started)
            self.moved, self.start = moved, self.last
        self.last = dict(x), dict(y)

    def label(self, x, y, key, out, slope):
        """What the wire says, and whether it is the one that changed."""
        if key in self.moved and out in self.start[1] and x[key] != self.start[0][key]:
            return '{:.4g} → {:.4g} gives {:.4g} → {:.4g}'.format(self.start[0][key], x[key], self.start[1][out], y[out]), True
        return '' if slope is None else f'slope {slope:+.3g}' if slope else 'slope 0', False


def wire(dl, start, end, color, label, lit):
    (x0, y0), (x1, y1) = start, end
    parts = [part / PIECES for part in range(PIECES + 1)]
    dl.add_polyline([(x0 + (x1 - x0) * part, y0 + (y1 - y0) * part * part * (3 - 2 * part)) for part in parts],
                    (*color, 1. if lit else .6), 0, 2.5 if lit else 1.5)
    for x, y in (start, end):
        dl.add_circle_filled(x, y, 3.5 if lit else 2.5, (*color, 1.))
    if label:
        size = imgui.calc_text_size(label)
        x, y = (x0 + x1 - size.x) / 2, (y0 + y1 - size.y) / 2
        dl.add_rect_filled(x - 5, y - 1, x + size.x + 5, y + size.y + 1, (.05, .05, .06, 1.), 4.)
        dl.add_text(x, y, (*color, 1.), label)


@gui(listen=(), no_save=('trace',))
def follow(input_value, result, f=None, *, trace: Trace):
    """A wire from each input to the result it gives, over the views that draw the two dicts. With `f` a wire is
    drawn for each result that depends on the input and carries the slope. Without it they are joined by key."""
    trace.see(input_value, result)
    trace.wires = {}
    views = shown(input_value)[:1] + shown(result)[:1]
    if len(views) < 2:
        return
    rows, outs = (view.parts() for view in views)
    right, left = views[0].left + views[0].width, views[1].left     # (a row's part is its field: the key is painted left of it)
    joined = slopes(f, input_value) if f else {(key, key): None for key in input_value if key in result}
    for (key, out), slope in joined.items():
        a, b = rows.get((key,)), outs.get((out,))           # (a collection names a row by its keys from the top)
        if a and b and out in result:
            label, lit = trace.label(input_value, result, key, out, slope)
            trace.wires[key, out] = (right, a.top + a.height / 2), (left, b.top + b.height / 2), label, lit
    dl = imgui.get_window_draw_list()
    for (key, out), (start, end, label, lit) in sorted(trace.wires.items(), key=lambda item: item[1][3]):    # the lit one on top
        color = FALLS if (joined[key, out] or 0.) < 0 else RISES
        wire(dl, start, end, tuple(part * LIT for part in color) if lit else color, label, lit)


# --- the app ------------------------------------------------------------------------------------------------------
x = {'a': -2.0, 'b': 2.0}


def square(x):
    return {key: value * value for key, value in x.items()}


@os_window(name='x and x times x', app_id='meltygui-relate-numbers', width=760, height=300)
def numbers():
    draw_any(x, name='x', left=20., top=20., width=200., height=110.)
    y = square(x)
    draw_any(y, name='y', editable=False, left=540., top=20., width=200., height=110.)
    follow(x, y, square, left=0., top=0.)
