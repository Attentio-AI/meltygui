"""A port's name in a patch bay: a single line field and a Clear button to its right.

    changed, names[port] = draw_alias(names[port], key=port)

Every keystroke is returned, so the caller sees the name as it is typed. A name the caller replaces
(a patch change) shows at once, also while it is being typed: the field is `draw_str`
(value_view.py), which loads a text it did not give. Clear returns ''.

The row fills across and is one value row high, like the value views. `width=None` wraps it to its
name and the button, at least `LEAST` for the field. The button is `draw_button` (button_view.py),
as wide as its label; the field takes the rest. Levers below.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, box_row, draw_str

LABEL = 'Clear'                 # the button's label: its width follows
GAP = 4.0                       # between the field and the button
LEAST = 80.0                    # the field's width when the row wraps an empty or short name


@gui(listen=(), height=None)
def draw_alias(input_value: str, width=0.0, height=0.0, canvas=None):
    """Returns (True, name) for each keystroke and for a Clear that emptied it."""
    clear = imgui.core._box_text(LABEL).x + 2.0 * PAD
    if canvas.width is None:
        name = imgui.core._box_text(input_value).x + 2.0 * PAD
        width = min(width, max(name, LEAST) + GAP + clear)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)          # the children are placed: this is what a wrapping size measures
    field = max(width - GAP - clear, 0.0)
    _, value = draw_str(input_value, name='name', left=0.0, top=0.0, width=field, height=height)
    cleared, _ = draw_button(LABEL, name='clear', left=field + GAP, top=0.0, width=clear, height=height)
    if cleared:
        value = ''
    return value != input_value, value
