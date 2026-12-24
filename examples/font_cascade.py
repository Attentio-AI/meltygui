"""Drag the step to grow or shrink the type on three nested fills."""
from meltygui import imgui, os_window, style
from meltygui.rust import draw_button, draw_int

FILLS = ((0.12, 0.17, 0.33), (0.14, 0.29, 0.54), (0.06, 0.42, 0.52))
PAD = 14


@os_window(name="Font cascade", app_id="meltygui-font-cascade", width=520, height=338)
def font_cascade(step=2, width=0., height=0., draw_state=None):
    imgui.set_cursor_pos((PAD, PAD))
    imgui.text("Points per level")
    imgui.same_line()
    _, step = draw_int(step, width=80)
    imgui.same_line()
    reset, _ = draw_button("Reset", width=None)
    if reset:
        step = 2
    draw_state.step = step

    draw = imgui.get_window_draw_list()
    top = imgui.get_cursor_pos().y + 8
    band = (height - top) / len(FILLS) - PAD

    # Keep the block's font. The last stop repeats for each nested fill.
    with style(font_size=[0, lambda parent, delta: parent + delta + step]):
        parent = imgui.get_font_size()
        for level, color in enumerate(FILLS, 1):
            inset = PAD * level
            size = imgui.style_font_inside(level)
            draw.add_rect_filled(inset, top, width - inset, height - inset, color, 14)
            label = f"Level {level}     {parent:g} → {size:g} pt"
            draw.add_text(inset + PAD, top + (band - size) / 2, (1., 1., 1.), label)
            parent = size
            top += band
