"""Fixed field-first control supplied by the host to every styling trial."""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float


@gui(height=None)
def draw_bus(input_value: float):
    imgui.dummy(198., 35.)
    changed, value = draw_float(input_value, width=96, left=0, top=0)
    if draw_button("Mute", width=96, left=102, top=0)[0]:
        return input_value != 0.0, 0.0
    return changed, value
