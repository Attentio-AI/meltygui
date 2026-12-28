"""Compare per-conversation height changes with ordinary ImGui drawing.

    .venv/bin/python tools/layout/layout_calls.py
"""
from meltygui import imgui
from meltygui.core.styling.layout_basis import prepare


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


def main():
    draw = prepare(panel, per_item={tall: key})
    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (640, 480)
    io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.begin("Measurements")
    capture = imgui.DrawCapture("rows")
    try:
        capture.begin_view(320, 260, 0, 0, b"panel")
        imgui.core._show_hierarchy(capture, True)
        try:
            probe = draw([{"id": "a", "part": 1.}, {"id": "b", "part": .5}])
        finally:
            capture.end_view(True)
    finally:
        capture.close()
        imgui.end()
        imgui.render()
        imgui.destroy_context(context)

    print("Add 8 units       panel bottom     A height     B height     next cursor")
    for name in ("tall['a']", "tall['b']", "Look.height"):
        changed = probe.tape.at(**{name: probe.inputs[name] + 8})
        delta = [tuple(b - a for a, b in zip(before.values, after.values, strict=True))
                 for before, after in zip(probe.tape.records, changed.records, strict=True)]
        panel_box, a, b = [diff for r, diff in zip(probe.tape.records, delta, strict=True) if r.kind == "fill"]
        print(f"{name:16} {panel_box[3]:13g} {a[3]-a[1]:12g} {b[3]-b[1]:12g} {delta[-1][1]:15g}")


if __name__ == "__main__":
    main()
