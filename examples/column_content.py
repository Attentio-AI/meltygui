"""Content for the layouts in column_cases.py."""
from meltygui import gui, imgui


@gui(listen=(), tint=(.105, .16, .22, 1.))
def panel(input_value: str, width=0., height=0.):
    ink = imgui.get_window_draw_list()
    size = f'{width:.0f} × {height:.0f}'
    line = imgui.calc_text_size(input_value)
    measure = imgui.calc_text_size(size)
    stacked = height >= 62
    y = (height - line.y) * .5
    if stacked:
        y -= line.y * .65
    ink.add_text(12., y, (.86, .92, 1.), input_value)
    if stacked or width > line.x + measure.x + 40:
        x = 12. if stacked else width - measure.x - 12.
        ink.add_text(x, y + line.y * 1.3 if stacked else y, (.45, .71, .94), size)


@gui
def tile(input_value: dict):
    panel(f"Tile {input_value['id']}")
    return False, input_value
