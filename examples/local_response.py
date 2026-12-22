"""Hover either signal, then drag a dot horizontally. Run from the checkout with
.venv/bin/python examples/local_response.py
"""
from itertools import combinations, product
from meltygui import LiveDict, gui, imgui, os_window

SEED = (-.32, .58, .22, -.54, .68, .42, -.16, -.76, .49)


def f(x):
    return tuple(b*b - a*c for a, b, c in zip(x, x[1:], x[2:]))


def replace(x, i, value):
    return (*x[:i], value, *x[i + 1:])


def sensitivity(f, x, y, i):
    """A sparse column. Keep a zero if either small nudge actually moved y."""
    h = 1e-4
    plus = f(replace(x, i, x[i] + h))
    minus = f(replace(x, i, x[i] - h))
    return {j: (p - m) / (2*h) for j, (p, m) in enumerate(zip(plus, minus))
            if p != y[j] or m != y[j]}


def gradient(f, x, y, j):
    return {i: column[j] for i in range(len(x)) if j in (column := sensitivity(f, x, y, i))}


def escape(f, x, j, goal):
    """At a flat point try moving one or two coordinates together."""
    error = abs(goal - f(x)[j])
    for n in (1, 2):
        for indices in combinations(range(len(x)), n):
            for steps in product((.05, -.05), repeat=n):
                trial = x
                for i, step in zip(indices, steps):
                    trial = replace(trial, i, max(-1., min(1., x[i] + step)))
                if abs(goal - f(trial)[j]) < error:
                    return trial
    return x


def pull(f, x, j, goal):
    """Take short minimum-norm steps from the press, keeping the best reachable value."""
    for _ in range(20):
        y = f(x)
        error = goal - y[j]
        if abs(error) < 1e-4:
            break
        g = {i: d for i, d in gradient(f, x, y, j).items() if abs(x[i]) < 1 or x[i]*d*error < 0}
        norm = sum(d*d for d in g.values())
        trial = x
        if norm:
            scale = max(-.75, min(.75, error/norm))
            for i, d in g.items():
                trial = replace(trial, i, max(-1., min(1., x[i] + scale*d)))
        if abs(goal - f(trial)[j]) >= abs(error):
            trial = escape(f, x, j, goal)
            if trial == x:
                break
        x = trial
    return x


PAPER = (.013, .016, .023)
TRACK = (.065, .082, .115)
DIM = (.33, .39, .5)
WHITE = (.94, .96, 1.)
AQUA = (.14, .86, .69)
PEACH = (1.2, .33, .16)
LILAC = (.57, .44, 1.2)


def text(x, y, string, color=DIM, align=.5):
    w, h = imgui.calc_text_size(string)
    imgui.get_window_draw_list().add_text(round(x - w*align), round(y - h/2), color, string)


def row(event, height, count):
    event.mouse_moved()
    if count and (event.is_hovered() or event.is_left_mouse_held()):
        y = event.start_y if event.is_left_mouse_held() else event.y
        return max(0, min(count - 1, int(y * count / height)))


@gui(cursor=imgui.MOUSE_CURSOR_RESIZE_EW, no_save=("marks",))
def levels(input_value: tuple, marks: LiveDict, width, height, event):
    """Horizontal bipolar faders."""
    x = input_value or ()
    pen = imgui.get_window_draw_list()
    left = 112 if width >= 176 else 68
    right = max(left + 1, width - 10)
    event.reach(left - 8, 0, width, height)
    hot = row(event, height, len(x))
    if (event.left_mouse_down() or event.left_mouse_drag()) and hot is not None:
        value = max(-1., min(1., 2*(event.x - left)/(right - left) - 1))
        x = replace(x, hot, value)
    points = []
    for i, value in enumerate(x):
        py = (i + .5)*height/len(x)
        px = (left + right + (right - left)*value)/2
        points.append((px, py))
        ink = WHITE if i == hot else AQUA
        if width >= 176:
            text(0, py, f"x{i}", DIM, 0)
        text(left - 20, py, f"{value:+.2f}", ink, 1)
        pen.add_line(left, py, right, py, TRACK, 3)
        pen.add_line((left + right)/2, py, px, py, ink, 3)
        pen.add_circle_filled(px, py, 6 if i == hot else 4, ink)
    marks["plot"] = points, hot
    return x != input_value, x


@gui(cursor=imgui.MOUSE_CURSOR_RESIZE_EW, no_save=("marks", "origin"))
def profile(input_value: tuple, marks: LiveDict, width, height, event, draw_state, origin=None):
    """A vertical trace with a zero line."""
    y = input_value or ()
    pen = imgui.get_window_draw_list()
    inset = 48 if width >= 176 else 4
    event.reach(0, 0, width - inset - 54, height)
    hot = row(event, height, len(y))
    step = max(1, (width - inset - 74)/3)
    zero = step + 10
    pen.add_line(zero, 0, zero, height, TRACK, 1)
    points = [(zero + value*step, (j + .5)*height/len(y)) for j, value in enumerate(y)]
    if len(points) > 1:
        pen.add_polyline(points, (.23, .17, .45), thickness=2)
    for j, (px, py) in enumerate(points):
        ink = WHITE if j == hot else LILAC
        pen.add_circle_filled(px, py, 6 if j == hot else 4, ink)
        text(width - inset, py, f"{y[j]:+.2f}", ink, 1)
        if width >= 176:
            text(width, py, f"y{j}", DIM, 1)
    marks["plot"] = points, hot
    marks["held"] = event.is_left_mouse_held()
    if event.left_mouse_down() and hot is not None:
        draw_state.origin = origin = y[hot]
    if event.left_mouse_drag() and hot is not None and origin is not None:
        value = max(-1., min(2., origin + event.total_dx/step))
        return value != y[hot], replace(y, hot, value)


@gui(listen=(), no_save=("start",))
def response(input_value: tuple, f, source, target, width, height, draw_state, start=None, focus=()):
    """Join two drawn vectors using the local derivatives of ordinary Python f."""
    pen = imgui.get_window_draw_list()
    pen.add_rect_filled(0, 0, width, height, PAPER)
    top, pad = 56, 26
    wide, tall = width * .35 - pad, height - top - 20
    text(pad, 28, "Input", AQUA, 0)
    text(width/2, 28, "dy / dx", WHITE)
    text(width - pad, 28, "Output", LILAC, 1)

    changed, x, a = source(input_value, left=pad, top=top, width=wide, height=tall, return_extras=True)
    ax, ay = imgui.get_item_rect_min()
    y = f(x)
    edit, desired, b = target(y, left=width-pad-wide, top=top, width=wide, height=tall, return_extras=True)
    bx, by = imgui.get_item_rect_min()

    inputs, i = a.marks["plot"]
    outputs, j = b.marks["plot"]
    if not inputs or not outputs:
        return changed, x
    if i is not None or j is not None:
        if focus != (i, j):
            draw_state.focus = i, j
    elif focus:
        i, j = focus

    mid = width/2
    if j is not None and j < len(y):
        slopes = gradient(f, x, y, j)
        center, ends = outputs[j], inputs
        origin, other = (bx, by), (ax, ay)
    else:
        i = len(x)//2 if i is None or i >= len(x) else i
        slopes = sensitivity(f, x, y, i)
        center, ends = inputs[i], outputs
        origin, other = (ax, ay), (bx, by)
    u, v = origin[0] + center[0], origin[1] + center[1]
    pen.add_circle(u, v, 9, WHITE, thickness=1.5)
    for k, slope in slopes.items():
        p, q = other[0] + ends[k][0], other[1] + ends[k][1]
        color = DIM if abs(slope) < .005 else AQUA if slope > 0 else PEACH
        bend = (u + mid)/2
        weight = 1 + 2*abs(slope)
        pen.add_bezier_cubic(u, v, bend, v, bend, q, mid, q, color, weight)
        pen.add_line(mid, q, p, q, color, weight)
        pen.add_circle(p, q, 9, color, thickness=1.5)
        pen.add_rect_filled(mid - 34, q - 11, mid + 34, q + 11, PAPER)
        text(mid, q, f"{slope:+.2f}" if color != DIM else "0.00", color)

    if b.marks.get("held"):
        if start is None:
            draw_state.start = start = x
    elif start is not None:
        draw_state.start = None
    if edit and j is not None:
        x = pull(f, start or x, j, desired[j])
    return x != input_value, x


if __name__ == "__main__":
    from meltygui.rust import draw_button

    @os_window(name="Local response", app_id="meltygui-relate-math", width=960, height=584, scroll=True)
    def app(x: tuple = SEED, draw_state=None, width=0., height=0.):
        text(26, 23, "y[i] = x[i+1]²  -  x[i] × x[i+2]", WHITE, 0)
        reset, _ = draw_button("Reset", left=width-98, top=8, width=78, height=30)
        _, draw_state.x = response(SEED if reset else x, f, levels, profile,
                                   left=0, top=46, width=width, height=max(326, height-46))
