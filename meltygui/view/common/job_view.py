"""A job's status row: its name, its done share as a bar and a Cancel button.

    cancel, done = draw_job(job.done, key=job.id, title=job.name)
    if cancel:
        job.stop()                      # the caller decides what a press cancels

The row is the name, the button and `draw_progress` filling the rest, so a `style` on the call
reaches the bar and the button as it does those views alone. The levers are below and in
progress_view.py (the bar) and button_view.py (the button).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.progress_view import TINT, draw_progress
from meltygui.view.common.value_view import box_row, look

CANCEL = 'Cancel'               # the button's label
GAP = 6.0                       # pixels between the name, the button and the bar


@gui(listen=(), height=None)
def draw_job(input_value: float = 0.0, title='', width=0.0, height=0.0):
    """Show a job named `title` at done share `input_value`. Returns (True, input_value) in the
    run Cancel is pressed. Width fills by default, height is a row."""
    if title:
        row = box_row()
        label = imgui.calc_text_size(title)
        imgui.dummy(label.x, row)       # the name is a draw list shape: this is what the row measures
        imgui.get_window_draw_list().add_text(0.0, (row - label.y) * 0.5, look(TINT).text, title)
        imgui.same_line(spacing=GAP)
    pressed, _ = draw_button(CANCEL, name='cancel', width=None)
    imgui.same_line(spacing=GAP)
    draw_progress(input_value, name='bar')
    return pressed, input_value
