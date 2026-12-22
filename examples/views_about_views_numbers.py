"""Follow a number to its result: x and y = x * x in plain Python, with -2 and 2 together.

    .venv/bin/python examples/views_about_views_numbers.py

Both results are 4. `follow(inputs, squares)` ties each x to its y by the name the two views
give their fields (`key=name`), so the threads are right before the first edit: dashed, "by
name". Drag an x: its thread turns solid and shows what it saw, the slope dy/dx (-4 for -2, +4
for 2), "seen". Tick `Crossed` and the app computes each y from the other x while the names
stay: the dashed threads are now wrong, and the first drag shows the real one in red.

What this cannot do: tell two equal numbers apart with no name and no edit. The values carry
nothing of where they came from; the names the calls give them do, and watching an edit does.
"""
from meltygui import columns, gui, imgui, os_window, rows, save, shown
from meltygui.rust import draw_bool, draw_float

BACK = (0.07, 0.08, 0.10)       # behind a slope, so its thread does not strike it through
NAMED = (0.55, 0.60, 0.70)      # a thread known by name only
SEEN = (0.35, 0.95, 0.55)       # one an edit was seen to travel
WRONG = (1.35, 0.30, 0.25)      # seen to travel where the names did not say


@save
class Numbers:
    xs = {'a': -2.0, 'b': 2.0}
    crossed = False


@gui
def inputs(input_value: dict):
    changed = False
    for name, x in input_value.items():
        imgui.text(f'x {name}')
        imgui.same_line(48.0)
        edited, input_value[name] = draw_float(x, key=name)
        changed |= edited
    return changed, input_value


@gui
def squares(input_value: dict):
    for name in sorted(input_value, reverse=True):          # its own order: b above a
        imgui.text(f'y {name}')
        imgui.same_line(48.0)
        draw_float(input_value[name], key=name, editable=False)


@gui
def crossing(input_value: bool):
    imgui.text('Crossed')
    imgui.same_line(80.0)
    return draw_bool(input_value, width=64.0)


def thread(ink, start, end, width, colour, solid):
    """A curve across the view from height `start` to `end`; dashed while it is only named."""
    points = []
    for at in range(25):
        t = at / 24.0
        ease = t * t * (3.0 - 2.0 * t)
        points.append((width * t, start + (end - start) * ease))
    for at in range(24):
        if solid or at % 2 == 0:
            ink.add_line(*points[at], *points[at + 1], colour, 2.0 if solid else 1.0)


@gui(listen=(), no_save=('last',))
def follow(a, b, seen: dict, last: dict, width=0.0):
    """`seen[x] = (y, slope)`: where an edit of x was last seen to go. Named pairs come from the keys."""
    a, b = shown(a), shown(b)
    xs = {key: item.value for key, item in a.parts.items() if isinstance(item.value, (int, float))}
    ys = {key: item.value for key, item in b.parts.items() if isinstance(item.value, (int, float))}
    before, after = last.get('x', xs), last.get('y', ys)
    moved = [key for key in xs if key in before and xs[key] != before[key]]
    if len(moved) == 1:
        gone = [key for key in ys if key in after and ys[key] != after[key]]
        if len(gone) == 1:
            for other in [key for key, (to, _) in seen.items() if to == gone[0]]:
                del seen[other]                 # a result has one input here: what was seen before no longer holds
            seen[moved[0]] = (gone[0], (ys[gone[0]] - after[gone[0]]) / (xs[moved[0]] - before[moved[0]]))
    last['x'], last['y'] = xs, ys
    ink, line = imgui.get_window_draw_list(), imgui.get_text_line_height()
    for key, item in a.parts.items():
        start = item.rect.center[1]
        to, slope = seen.get(key, (None, 0.0))
        if key in b.parts and to != key:
            thread(ink, start, b.parts[key].rect.center[1], width, (*NAMED, 0.7 if to is None else 0.25), False)
        if to in b.parts:
            colour, end, text = SEEN if to == key else WRONG, b.parts[to].rect.center[1], f'{slope:+.2f}'
            thread(ink, start, end, width, colour, True)
            # What was seen, at the result's end of the thread.
            wide = imgui.calc_text_size(text).x
            ink.add_rect_filled(width - wide - 12.0, end - line * 0.5, width, end + line * 0.5, BACK)
            ink.add_text(width - wide - 6.0, end - line * 0.5, colour, text)


@os_window(name='Follow a number', app_id='meltygui-views-about-views-numbers', width=620, height=200)
def numbers():
    with columns(('x', 'follow', 'y'), fixed=(None, 170, None), padding=8) as panes:
        with panes.cell('x'), rows(('numbers', 'crossed'), fixed=(None, 38), padding=8) as stack:
            with stack.cell('numbers'):
                _, Numbers.xs = inputs(Numbers.xs)
            with stack.cell('crossed'):
                _, Numbers.crossed = crossing(Numbers.crossed)
        xs = Numbers.xs
        ys = {name: x * x for name, x in xs.items()}                    # plain Python
        if Numbers.crossed:
            ys = dict(zip(ys, reversed(ys.values())))                   # each y from the other x
        with panes.cell('y'):
            squares(ys)
        with panes.cell('follow'):
            follow(inputs, squares)
