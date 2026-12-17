"""Radio buttons: one value out of `options`, each a button with a marker.

    changed, mode = draw_radio(mode, options=MODES)
    changed, path = draw_radio(path, options=PATHS, label=basename, horizontal=True)

The same call as `draw_tabs` and `draw_dropdown`: `options` is a sequence (named by `label`) or a
dict {label: value}. The value is the option itself, so two options with the same label stay apart.
Picking the current one returns (False, input_value). The markers are `ON` and `OFF`; the buttons
are `draw_button`, styled through `(draw_radio, draw_button)`.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.choice_view import entries

ON = '●  '                      # before the selected option's label
OFF = '○  '                     # before the others


@gui(height=None)
def draw_radio(input_value: object, options=(), label=str, horizontal=False):
    """Returns (True, option) in the run another option is pressed. Keys are positions in
    `options`, so equal labels and equal `str` of options do not collide."""
    value = input_value
    for at, (text, option) in enumerate(entries(options, label)):
        if horizontal and at:
            imgui.same_line()
        pressed, _ = draw_button((ON if option == input_value else OFF) + text, key=at, width=None)
        if pressed:
            value = option
    return value != input_value, value
