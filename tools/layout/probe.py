"""Inspect a recorded layout, its inputs, helper calls or inverse edits."""
import argparse

from meltygui_imgui.layout import Recorder

from meltygui import imgui
from meltygui.core.styling.layout_basis import prepare, trace


def row(part, height, reserve=0, paint=0, maximum=max):
    """A panel laid out before its row, an opening clip and a full-height card."""
    x, y = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    shown = (height + 8) * part
    bottom = y + shown + 10
    draw.add_rect_filled(x, y, x + 240, bottom, 0xff443322)
    imgui.invisible_button("chat", 240, maximum(1, shown + reserve))
    draw.push_clip_rect(x, y, x + 240, y + shown, True)
    card = y + height + paint
    draw.add_rect_filled(x + 8, y, x + 232, card, 0xff886644)
    draw.pop_clip_rect()
    return bottom, card, imgui.get_cursor_screen_pos().y


def record(part):
    with Recorder() as tape:
        row(tape.seed("part", part), tape.seed("shared", 80),
            tape.seed("reserve", 0), tape.seed("paint", 0), tape.maximum)
    return tape


def response(tape, **direction):
    records = tape.forward(**direction)
    panel, card = (r for r in records if r.kind == "fill")
    return panel.values[3], card.values[3], records[-1].values[1]


class Look:
    height = 48
    zoom = 1.25
    gap = 6


def tall():
    return Look.height


def extent(task):
    return (tall() + Look.gap) * Look.zoom * task["part"]


def box(rows):
    total = 0
    for task in rows:
        total += extent(task)
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    draw.add_rect_filled(x, y, x + 260, y + total + 10, 0xff443322)


def chat(row):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    height = tall() * Look.zoom
    shown = (height + Look.gap * Look.zoom) * row["part"]
    imgui.invisible_button(row["id"], 240, max(1, shown))
    draw.add_rect_filled(x + 8, y, x + 232, y + height, 0xff886644)


def panel(rows):
    box(rows)
    for row in rows:
        chat(row)
    imgui.get_cursor_screen_pos()


def key(scope):
    return (scope["task"] if "task" in scope else scope["row"])["id"]


def pair(a, b):
    with imgui.begin_group():
        imgui.dummy(40, a)
        imgui.same_line()
        imgui.dummy(40, b)
    imgui.dummy(100, 12)


def label(width, icon, threshold):
    remaining = width - icon
    if remaining > threshold:
        imgui.dummy(remaining, 24)


def card(padding, margin):
    imgui.dummy(100, padding + margin + 48)


def show(name, probe, bounds, measures=None):
    print(f"\n{name}   inputs {', '.join(probe.inputs)}")
    report = probe.explore(bounds, measures)
    for step in report.steps:
        point = " ".join(f"{k}={step.values[k]:g}" for k in bounds)
        print(f"  {point:16} geometry {len(step.geometry)}  with decisions {len(step.basis)}"
              f"  unknown {step.unknown}  nonlinear {step.nonsmooth}")
    last = report.steps[-1]
    print("  Representatives", ", ".join(last.basis) or "none")
    print("  Singular values", " ".join(f"{v:.4g}" for v in last.singular_values))
    for point in report.recapture:
        print("  Needs another submission", point)


def derivatives(capture):
    tape = capture(record, .5)

    print("Half open       panel bottom    card bottom    next cursor Y")
    for name in ("shared", "reserve", "paint"):
        print(f"{name:12}", *[f"{v:14g}" for v in response(tape, **{name: 1})])

    # Panel and card are visual leaves. The invisible item allocates the row.
    panel, card = [i for i, r in enumerate(tape.records) if r.kind == "fill"]
    item, = [i for i, r in enumerate(tape.records) if r.kind == "invisible"]
    cursor = len(tape.records) - 1
    measures = {
        "panel height": ((panel, 1), (panel, 3)),
        "card height": ((card, 1), (card, 3)),
        "allocation": ((item, 1), (item, 3)),
        "following gap": ((item, 3), (cursor, 1)),
    }
    parts = (0, .005, .125, .5, 1)
    curves = tape.sweep([{"part": p} for p in parts], measures)
    print("\n+1 px of shared height at each opening fraction")
    print(f"{'Open':16}", *[f"{p:8g}" for p in parts])
    for name in measures:
        values = curves.get((name, "shared"), (0,) * len(parts))
        print(f"{name:16}", *[f"{v:8g}" for v in values])


def basis(capture):
    siblings = capture(trace, pair, 96, 40)
    hidden = capture(trace, label, 80, 12, 100)
    duplicate = capture(trace, card, 8, 4)
    chat = capture(trace, row, .5, 80)

    show("Wrapping group", siblings, {"a": (0, 160)}, {"height": ((2, 1), (2, 3))})
    show("Hidden label", hidden, {"width": (60, 160)})
    show("Shared spacing", duplicate, {})
    show("Entry Points row", chat, {"part": (0, 1)})


def calls(capture):
    draw = prepare(panel, per_item={tall: key})
    probe = capture(draw, [{"id": "a", "part": 1.}, {"id": "b", "part": .5}])

    print("Add 8 units       panel bottom     A height     B height     next cursor")
    for name in ("tall['a']", "tall['b']", "Look.height"):
        changed = probe.tape.at(**{name: probe.inputs[name] + 8})
        delta = [tuple(b - a for a, b in zip(before.values, after.values, strict=True))
                 for before, after in zip(probe.tape.records, changed.records, strict=True)]
        panel_box, a, b = [diff for r, diff in zip(probe.tape.records, delta, strict=True) if r.kind == "fill"]
        print(f"{name:16} {panel_box[3]:13g} {a[3]-a[1]:12g} {b[3]-b[1]:12g} {delta[-1][1]:15g}")


def inverse(capture):
    rows = [{"id": name, "part": 1.} for name in "abc"]
    probe = capture(prepare(panel, visual=True), rows)

    _, *faces = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"]
    print("Row    Requested change       Row-local offset before zoom")
    for row, target in zip(rows, faces, strict=True):
        for prop, amount in (("bottom", 15), ("height", 10)):
            solution = probe.solve(target, **{prop: amount})
            result = "no verified match"
            if solution:
                result = ", ".join(f"{k} {v:+g}" for k, v in solution.changes.items())
            print(f"{row['id']:7}{prop} {amount:+g} px          {result}")


def main():
    modes = {fn.__name__: fn for fn in (derivatives, basis, calls, inverse)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=modes)
    mode = parser.parse_args().mode

    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (640, 480)
    io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.begin("Layout")
    recording = imgui.DrawCapture(mode)

    def capture(draw, *args):
        recording.begin_view(360, 350, 0, 0, b"panel")
        try:
            imgui.core._show_hierarchy(recording, True)
            return draw(*args)
        finally:
            recording.end_view(True)

    try:
        modes[mode](capture)
    finally:
        recording.close()
        imgui.end()
        imgui.render()
        imgui.destroy_context(context)


if __name__ == "__main__":
    main()
