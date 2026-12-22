"""Compare two mixes. In Stamp mode move the changes window up or down,
then click a colored arrow to apply that row's adjustment to the facing fader.
"""
from meltygui import LiveDict, gui, imgui, os_window
from meltygui.rust import draw_button, draw_tabs

A = (("Kick", 62), ("Snare", 36), ("Hats", 53), ("Bass", 62),
     ("Guitar", 28), ("Keys", 48), ("Voice", 74), ("Room", 22))
B = (("Voice", 62), ("Room", 47), ("Guitar", 62), ("Bass", 45),
     ("Keys", 43), ("Kick", 62), ("Hats", 28), ("Snare", 62))
MODES = ("Compare", "Stamp")
MINT, PINK, BLUE = (.15, .85, .68), (1.1, .27, .18), (.52, .44, 1.1)
DIM, WHITE, LINE = (.31, .38, .51), (.96, .98, 1.), (.073, .097, .14)
INK, SLATE = (.019, .025, .037), (.035, .046, .066)


def label(x, y, text, ink=WHITE, align=0.):
    w, h = imgui.calc_text_size(text)
    imgui.get_window_draw_list().add_text(round(x - align*w), round(y - h/2), ink, text)


def assign(items, key, value):
    return tuple((k, min(100, max(0, value)) if k == key else v) for k, v in items)


@gui(no_save=("marks",), cursor=imgui.MOUSE_CURSOR_RESIZE_EW)
def faders(input_value: tuple, marks: LiveDict, width, height, event):
    data = input_value
    held = event.is_left_mouse_held()
    event.mouse_moved()
    pen = imgui.get_window_draw_list()
    step = height / max(1, len(data))
    at = int((event.start_y if held else event.y) // step)
    hot = data[at][0] if (held or event.is_hovered()) and 0 <= at < len(data) else None
    left, span = 90, max(1, width - 162)
    event.reach(left - 8, 0, left + span + 8, height)
    if hot and (event.left_mouse_down() or event.left_mouse_drag()):
        data = assign(data, hot, round(100 * (event.x - left) / span))
    ports = {}
    for i, (key, v) in enumerate(data):
        y = (i + .5) * step
        x = left + v * span / 100
        color = WHITE if key == hot else MINT
        label(12, y, key, color)
        pen.add_line(left, y, left + span, y, LINE, 4)
        pen.add_line(left, y, x, y, color, 4)
        pen.add_circle_filled(x, y, 6, color)
        label(width - 28, y, str(v), color, 1)
        ports[key] = width - 4, y
        pen.add_circle_filled(*ports[key], 3, color)
    marks["plot"] = ports, hot
    return data != input_value, data


@gui(no_save=("marks",))
def spectrum(input_value: tuple, marks: LiveDict, width, height, event):
    """Ranked snapshot. Equal values retain the order of the recording."""
    pen = imgui.get_window_draw_list()
    event.mouse_moved()
    over = event.is_hovered()
    ports, trace, hot = {}, [], None
    for i, (key, value) in enumerate(sorted(input_value, key=lambda pair: -pair[1])):
        step = height / len(input_value)
        y = (i + .5) * step
        if over and abs(event.y - y) < step / 2:
            hot = key
        color = WHITE if hot == key else BLUE
        ports[key] = 4, y
        x = 20 + max(1, width - 162) * value / 100
        pen.add_line(4, y, x, y, LINE, 1)
        pen.add_circle_filled(*ports[key], 3, color)
        pen.add_circle_filled(x, y, 5, color)
        trace.append((x, y))
        label(width - 113, y, str(value), color)
        label(width - 12, y, key, color, 1)
    if len(trace) > 1:
        pen.add_polyline(trace, BLUE, thickness=1.5)
    marks["plot"] = ports, hot


def deltas(live, scene):
    before = dict(live)
    return {key: v - before[key] for key, v in scene if key in before}


@gui
def compare(input_value: tuple, scene, left_marks, right_marks, width, draw_state, focus="Bass"):
    """Hover a channel to follow it across the permutation."""
    pen = imgui.get_window_draw_list()
    a, first = left_marks["plot"]
    b, second = right_marks["plot"]
    key = first or second or focus
    if key != focus:
        draw_state.focus = key
    changes = deltas(input_value, scene)
    for name in sorted(changes, key=lambda k: k == key):
        start, end = a[name][1], b[name][1]
        selected = name == key
        pen.add_bezier_cubic(0, start, width*.42, start, width*.58, end, width, end,
                             WHITE if selected else LINE, 2.5 if selected else 1.5)
    if key in changes:
        delta = changes[key]
        x, y = width/2, (a[key][1] + b[key][1])/2
        pen.add_rect_filled(x-72, y-18, x+72, y+18, SLATE, 8)
        label(x, y, f"{key}   {delta:+}", MINT if delta >= 0 else PINK, .5)


def ranked(live, scene, capacity):
    changes = deltas(live, scene)
    return sorted(((k, d) for k, d in changes.items() if d), key=lambda pair: -abs(pair[1]))[:capacity]


ROW = 52


@gui(no_save=("marks",), min_width=190, min_height=100)
def recall(input_value: tuple, scene, marks: LiveDict, event, width, height):
    """Show only the biggest differences that actually fit. Click one to copy."""
    rows = ranked(input_value, scene, max(0, int((height-36) // ROW)))
    pen = imgui.get_window_draw_list()
    pen.add_rect_filled(0, 0, width, height, INK)
    pen.add_rect_filled(0, 0, width, 36, SLATE)
    pen.add_rect(.5, .5, width-.5, height-.5, LINE, 3)
    label(12, 17, "Click to match")
    label(width-12, 17, "B - A", DIM, 1)
    event.reach(0, 36, width, 36 + len(rows)*ROW)
    event.mouse_moved()
    over, pressed = event.is_hovered(), event.left_mouse_clicked()
    ports, hot = {}, None
    for i, (name, change) in enumerate(rows):
        y = 36 + (i + .5)*ROW
        color = MINT if change > 0 else PINK
        if over and abs(event.y - y) < ROW/2:
            hot = name
            pen.add_rect_filled(1, y-23, width-1, y+23, SLATE, 5)
        ports[name] = 4, y, change
        pen.add_circle_filled(4, y, 3, color)
        label(16, y, name)
        label(width-12, y, f"{change:+}", color, 1)
    if not rows:
        label(width/2, height/2 + 12, "Matched" if not ranked(input_value, scene, 1) else "Enlarge", DIM, .5)
    marks["plot"] = ports, hot
    if pressed and hot:
        return True, assign(input_value, hot, dict(scene)[hot])


def facing(points, visible, dy):
    """Each displayed adjustment aims at the closest fader, in screen space."""
    if points:
        for name, (_, y, amount) in visible.items():
            target = min(points, key=lambda k: abs(points[k][1] - (dy+y)))
            if abs(points[target][1] - (dy+y)) < ROW/2:
                yield target, name, amount, dy+y


@gui
def stamp(input_value: tuple, original, panel, dx, dy, width, event):
    """Use the position and visible rows of the movable comparison."""
    ports, _ = original["plot"]
    visible, hovered = panel["plot"]
    pen = imgui.get_window_draw_list()
    event.mouse_moved()
    over, pressed = event.is_hovered(), event.left_mouse_clicked()
    span = min(width, max(0, dx))
    event.reach(0, 0, span, max((p[1] for p in ports.values()), default=0) + ROW/2)
    for dest, source, amount, y in facing(ports, visible, dy):
        top = ports[dest][1]
        hot = over and abs(event.y - y) < ROW/2
        color = WHITE if hot or source == hovered else MINT if amount > 0 else PINK
        pen.add_bezier_cubic(0, top, span*.4, top, span*.6, y, span, y, color, 3 if hot else 1.5)
        if span > 105:
            pen.add_rect_filled(12, y-15, 100, y+15, SLATE, 6)
            label(56, y, f"<  {amount:+}", color, .5)
        if hot and pressed:
            updated = assign(input_value, dest, dict(input_value)[dest] + amount)
            return updated != input_value, updated


if __name__ == "__main__":
    @os_window(name="Mix routes", app_id="meltygui-relate-routes", width=1120, height=610, use_cache=False)
    def app(live: tuple = A, mode="Compare", width=0., height=0., draw_state=None):
        side, top = round(width*.29), 66
        span, tall = width - 2*side, height - top - 14
        header = imgui.get_cursor_screen_pos().y + 30
        label(12, header, "A    Live", MINT)
        label(width - 12, header, "B    Snapshot", BLUE, 1)
        _, mode = draw_tabs(mode, options=MODES, left=side, top=12, width=210, height=34)
        draw_state.mode = mode
        reset, _ = draw_button("Reset", left=width-side-80, top=12, width=80, height=34)
        if reset:
            live = A
        moved, value, a = faders(live, left=0, top=top, width=side, height=tall, return_extras=True)
        if moved:
            live = value
        _, _, b = spectrum(B, left=width-side, top=top, width=side, height=tall, return_extras=True)
        if mode == "Compare":
            compare(live, B, a.marks, b.marks, left=side, top=top, width=span, height=tall)
        else:
            match, value, c = recall(live, B, name="Changes", melty_window=True, movable=True, resizable=True,
                                     content_offset=(0, 0), return_extras=True,
                                     initial=dict(left=width-side-236, top=top+30, width=224, height=308))
            apply, stamped = stamp(live, a.marks, c.marks, c.left-side, c.top-top,
                                   left=side, top=top, width=span, height=tall)
            if match:
                live = value
            elif apply:
                live = stamped
        draw_state.live = live
