"""Views about views: a third view reads two others, and a fourth reads the third.

    .venv/bin/python examples/views_about_views.py

A bread formula. `ingredients` edits grams and `dough` draws what they make: two ordinary views
that know nothing of each other. `shown(view)` is all the others use (core/rendering/gui_shown.py).

- `sway(ingredients, dough)` is a view about those two. It watches what each is given, learns how
  much every result moves with every ingredient, and draws that between the rows where each one
  is on screen. Drag each ingredient once: warm raises, cool lowers, thick moves it most.
- `steer(Formula.grams, sway, dough)` is a view about that view and one of the originals. Drag a
  grip sideways: the ingredients turn, by what `sway` learned, so that this result moves and the
  others stay.
- `change(steer, ingredients)` is a view about that one and the other original: beside each
  ingredient, what the last grip drag added or took. It reads `steer`'s grip and the rows of
  `ingredients`, and neither knows.

The root declares what edits the grams above what shows them, as any immediate mode root does:
a view about views reads the others as they are in the frame it runs in.

Levers: the formula (`baked`), the sizes and colours below, how fast a grip pulls (`PULL`).
"""
from math import exp, log

from meltygui import columns, gui, imgui, os_window, part, save, shown
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_float

GAP = 14.0                      # px between the widest label and the numbers
ROW = 38.0                      # px a result row is high
PULL = 240.0                    # px of drag that multiply a result by e
STEP = 0.25                     # the most one drag sample turns an ingredient (in logs)
TEXT = (0.86, 0.88, 0.92)
DIM = (0.50, 0.53, 0.60)
TRACK = (0.16, 0.18, 0.22)
BAR = (0.36, 0.62, 0.96)
RAISES = (1.00, 0.56, 0.20)     # a ribbon: more of this ingredient raises that result
LOWERS = (0.30, 0.66, 1.00)
UNIT = {'Hydration': '%', 'Salt': '%', 'Weight': 'g'}
FULL = {'Hydration': 100.0, 'Salt': 4.0, 'Weight': 2000.0}      # a full bar


@save
class Formula:
    grams = {'Flour': 500.0, 'Water': 350.0, 'Salt': 10.0, 'Starter': 100.0}


def labels(names):
    """Where the numbers start: right of the widest name, in the font in force."""
    return max((imgui.calc_text_size(name).x for name in names), default=0.0) + GAP


def baked(grams):
    """What a baker reads off a formula. The starter is half flour, half water."""
    flour = grams['Flour'] + grams['Starter'] * 0.5
    water = grams['Water'] + grams['Starter'] * 0.5
    return {'Hydration': 100.0 * water / flour, 'Salt': 100.0 * grams['Salt'] / flour, 'Weight': sum(grams.values())}


# --- two ordinary views --------------------------------------------------------
@gui
def ingredients(input_value: dict):
    changed, label = False, labels(input_value)
    for name, grams in input_value.items():
        imgui.text(name)
        imgui.same_line(label)
        edited, input_value[name] = draw_float(grams, key=name)
        changed |= edited
    return changed, input_value


@gui(listen=())
def dough(input_value: dict, width=0.0):
    """Draws its own rows, so it names them: `part` is all it adds to be read."""
    ink = imgui.get_window_draw_list()
    line, label = imgui.get_text_line_height(), labels(input_value)
    for at, (name, amount) in enumerate(input_value.items()):
        top = at * ROW
        ink.add_text(0.0, top, TEXT, name)
        ink.add_text(label, top, DIM, f'{amount:.1f} {UNIT[name]}')
        ink.add_rect_filled(0.0, top + line + 4.0, width, top + ROW - 8.0, TRACK, 3.0)
        ink.add_rect_filled(0.0, top + line + 4.0, width * min(amount / FULL[name], 1.0), top + ROW - 8.0, BAR, 3.0)
        part(name, 0.0, top, width, ROW)
    imgui.dummy(width, len(input_value) * ROW)


# --- a view about those two ------------------------------------------------------
def numbers(view):
    """{key: number} of a view's parts that show a positive one."""
    return {key: float(item.value) for key, item in view.parts.items()
            if isinstance(item.value, (int, float)) and item.value > 0}


def learn(slopes, last, xs, ys):
    """`slopes[j][i]`: the percent result `j` moves per percent of input `i`, from two looks at both
    (Broyden's update, in logs: one input moved alone gives its column exactly)."""
    before = last.get('x')
    if before is not None and before.keys() == xs.keys() and last['y'].keys() == ys.keys():
        moved = {i: log(xs[i] / before[i]) for i in xs if xs[i] != before[i]}
        size = sum(step * step for step in moved.values())
        if size > 1e-12:
            for j in ys:
                row = slopes.setdefault(j, {})
                miss = log(ys[j] / last['y'][j]) - sum(row.get(i, 0.0) * step for i, step in moved.items())
                for i, step in moved.items():
                    row[i] = row.get(i, 0.0) + miss * step / size
    last['x'], last['y'] = xs, ys


@gui(listen=(), no_save=('last',))
def sway(a, b, slopes: dict, last: dict, width=0.0):
    """How `b`'s numbers move with `a`'s, learned by watching both, drawn between where each is."""
    a, b = shown(a), shown(b)
    xs, ys = numbers(a), numbers(b)
    learn(slopes, last, xs, ys)
    ink = imgui.get_window_draw_list()
    for i in xs:
        _, start = a.parts[i].rect.center
        for j in ys:
            _, end = b.parts[j].rect.center
            pull = slopes.get(j, {}).get(i)
            if pull is None:
                ink.add_bezier_cubic(0.0, start, width * 0.5, start, width * 0.5, end, width, end, (*DIM, 0.18), 1.0)
            elif abs(pull) > 0.005:
                strength = min(abs(pull), 1.0)
                ink.add_bezier_cubic(0.0, start, width * 0.5, start, width * 0.5, end, width, end,
                                     (*(RAISES if pull > 0 else LOWERS), 0.35 + 0.65 * strength), 1.0 + 5.0 * strength)


# --- a view about that view and one of the originals ----------------------------------
def solve(matrix, right):
    """x of `matrix` x = `right`, by elimination with pivoting: as small as the results are few."""
    size = len(right)
    rows = [row[:] + [right[at]] for at, row in enumerate(matrix)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda at: abs(rows[at][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for at in range(size):
            if at != column:
                factor = rows[at][column] / rows[column][column]
                rows[at] = [value - factor * other for value, other in zip(rows[at], rows[column])]
    return [rows[at][size] / rows[at][at] for at in range(size)]


def turn(slopes, knobs, wanted):
    """The smallest turn of the knobs (in logs) that moves each result in `wanted` by its amount:
    least squares through what was learned. {} while the one asked to move is not learned."""
    results = [j for j in wanted if any(slopes.get(j, {}).get(i) for i in knobs)]
    if not results or any(wanted[j] and j not in results for j in wanted):
        return {}
    table = [[slopes[j].get(i, 0.0) for i in knobs] for j in results]
    square = [[sum(a * b for a, b in zip(row, other)) + (1e-6 if row is other else 0.0) for other in table] for row in table]
    weights = solve(square, [wanted[j] for j in results])
    return {i: max(-STEP, min(STEP, sum(weight * row[at] for weight, row in zip(weights, table))))
            for at, i in enumerate(knobs)}


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('grip',))
def steer(input_value: dict, learned, result, grip=None, event=None, draw_state=None, width=0.0):
    """Drag a result. `learned` is a view that has `slopes` (`sway`), `result` the view whose parts
    are dragged; the edit goes to the knobs this view is given, like any view's."""
    learned, result = shown(learned), shown(result)
    rows, slopes = result.parts, learned.state.slopes if learned else {}
    if event.left_mouse_down():
        grip = draw_state.grip = next((j for j, row in rows.items() if row.rect.top <= event.y < row.rect.bottom), None)
    dragged = event.left_mouse_drag()
    if event.left_mouse_up():
        grip = draw_state.grip = None
    changed = False
    if dragged and grip in rows and event.dx:
        # The grip moves by the drag, every other result stays.
        for i, step in turn(slopes, list(input_value), {j: event.dx / PULL * (j == grip) for j in rows}).items():
            input_value[i] *= exp(step)
            changed = True
    ink = imgui.get_window_draw_list()
    for j, row in rows.items():
        x, y = width * 0.5, row.rect.center[1]
        # Dim until `learned` knows what moves this result.
        arrow = TEXT if j == grip else DIM if any(slopes.get(j, {}).values()) else (*DIM, 0.3)
        ink.add_rect_filled(4.0, y - 9.0, width - 4.0, y + 9.0, TRACK, 9.0)
        ink.add_triangle_filled(x - 6.0, y - 5.0, x - 6.0, y + 5.0, x - 13.0, y, arrow)
        ink.add_triangle_filled(x + 6.0, y - 5.0, x + 6.0, y + 5.0, x + 13.0, y, arrow)
    if rows:
        event.reach(0.0, min(row.rect.top for row in rows.values()), width, max(row.rect.bottom for row in rows.values()))
    return changed, input_value


# --- a view about that one and the other original ------------------------------------
@gui(listen=(), no_save=('gripped',))
def change(a, b, base: dict, gripped=False, draw_state=None, width=0.0):
    """What `b`'s numbers gained since the grip of `a` last went down, at the row of each."""
    a, b = shown(a), shown(b)
    now = numbers(b)
    held = bool(a) and a.state.grip is not None
    if held and not gripped:
        base.clear()
        base.update(now)
    draw_state.gripped = held
    ink = imgui.get_window_draw_list()
    line = imgui.get_text_line_height()
    for key, amount in now.items():
        gained = amount - base.get(key, amount)
        if abs(gained) >= 0.05:
            text = f'{gained:+.1f}'
            ink.add_text(width - imgui.calc_text_size(text).x, b.parts[key].rect.center[1] - line * 0.5,
                         RAISES if gained > 0 else LOWERS, text)


@os_window(name='Views about views', app_id='meltygui-views-about-views-demo', width=900, height=220)
def bakery():
    with columns(('ingredients', 'change', 'sway', 'dough', 'steer'), fixed=(None, 76, 130, None, 72), padding=8) as panes:
        with panes.cell('steer'):
            _, Formula.grams = steer(Formula.grams, sway, dough)
        with panes.cell('ingredients'):
            _, Formula.grams = ingredients(Formula.grams)
        with panes.cell('dough'):
            dough(baked(Formula.grams))
        with panes.cell('sway'):
            sway(ingredients, dough)
        with panes.cell('change'):
            change(steer, ingredients)
