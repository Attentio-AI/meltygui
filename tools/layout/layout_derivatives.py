"""Run .venv/bin/python tools/layout/layout_derivatives.py to explore the layout recorder."""
from meltygui_imgui.layout import Recorder

from meltygui import imgui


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


def main():
    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (640, 480)
    io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.begin("Layout")
    capture = imgui.DrawCapture("panel")
    try:
        capture.begin_view(280, 240, 0, 0, b"panel")
        imgui.core._show_hierarchy(capture, True)
        tape = record(0.5)
        capture.end_view(True)
    finally:
        capture.close()
        imgui.end()
        imgui.render()
        imgui.destroy_context(context)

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


if __name__ == "__main__":
    main()
