"""Run with the Astra MeltyGUI and ImGui binding on PYTHONPATH."""
from meltygui import effect, gui, imgui, os_window, style


def paint(label):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, 240, 72, (0.21, 0.26, 0.34, 1), 10)
    draw.add_text(16, 20, (1, 1, 1, 1), label)


@gui(width=240, height=72)
def tile(input_value: str):
    paint(input_value)


@gui(width=240, height=72)
def caption(input_value: str):
    paint(input_value.upper())


@gui(width=264, height=96)
def panel(input_value: str):
    tile(input_value, left=12, top=12)


wash = effect('return vec4(mix(color.rgb, tint, p.x / size.x), 1.0);', tint=(0.04, 0.48, 0.62))
look = style(inside={(panel, tile): style(view=caption, effect=wash)})


@os_window(name='Astra styles', width=320, height=256)
def example():
    panel('As written', name='plain', left=16, top=16)
    with look:
        panel('Styled', name='styled', left=16, top=112)
