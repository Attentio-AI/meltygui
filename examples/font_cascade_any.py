"""Drag the step to compare each key's size with its value in draw_any."""
from functools import lru_cache

from meltygui import gui, imgui, os_window, style
from meltygui.rust import draw_any, draw_button

FILLS = [(0.12, 0.17, 0.33), (0.14, 0.29, 0.54), (0.06, 0.42, 0.52)]
PAD = 14


@lru_cache(maxsize=1)
def sample(a, b, c, d):
    return {
        "Level 1": f"{a:g} → {b:g} pt",
        "Inside": {
            "Level 2": f"{b:g} → {c:g} pt",
            "Inside": {"Level 3": f"{c:g} → {d:g} pt"},
        },
    }


@gui(scroll=True)
def preview(step: int):
    with style(font_size=lambda parent, delta: parent + delta + step, background=FILLS, font_color=0.76):
        # The collection view and its first fill lead to the first key.
        # Each nested dictionary and each value field adds one more fill.
        data = sample(*(imgui.style_font_inside(depth) for depth in range(2, 6)))
        draw_any(data, expand=3, editable=False, height=None)


@os_window(name="Font cascade in draw_any", app_id="meltygui-font-cascade-any", width=540, height=344)
def font_cascade(step=2, width=0., height=0., draw_state=None):
    imgui.set_cursor_pos((PAD, PAD))
    imgui.text("Points per level")
    imgui.same_line()
    _, step = draw_any(step, width=80)
    imgui.same_line()
    reset, _ = draw_button("Reset", width=None)
    if reset:
        step = 2
    draw_state.step = step

    top = imgui.get_cursor_pos().y + 8
    preview(step, left=PAD, top=top, width=width - 2 * PAD, height=height - top - PAD)
