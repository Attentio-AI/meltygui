"""A job's status row: its title, its done share as a percent, a Cancel button and a progress bar.

    cancel, _ = draw_job(job.fraction, title=job.name, key=job.id)
    if cancel:
        job.stop()                      # the caller decides what Cancel means

Returns (True, fraction) on the press of Cancel, else (False, fraction): the fraction comes back as it
was given. The title and the percent wrap their text, the button its label, the bar fills the rest.
The colours are the value views' (value_view.py); the levers are below.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.progress_view import draw_progress
from meltygui.view.common.value_view import FLOAT, PAD, box_row, look

TINT = FLOAT                    # the tint the title and percent are drawn in
WIDEST = '100%'                 # the percent takes this text's width, so the row does not shift as it counts


def percent(value):
    """`value` as a whole percent, '--' for NaN."""
    if math.isnan(value):
        return '--'
    return f'{round(min(max(float(value), 0.0), 1.0) * 100)}%'


def label(text, room, align=0.0):
    """Text in a box `room` wide and a row high, at the cursor, `align` 0 left to 1 right."""
    tall = box_row()
    x, y = imgui.get_cursor_pos()
    size = imgui.calc_text_size(text)
    imgui.get_window_draw_list().add_text(x + (room - size.x) * align, y + (tall - size.y) * 0.5,
                                          look(TINT).text, text)
    imgui.dummy(room, tall)


@gui(listen=(), height=None)
def draw_job(input_value: float, title='', width=0.0, height=0.0):
    """Return (True, input_value) when Cancel is pressed. Width fills by default, height is a row."""
    if title:
        label(title, imgui.calc_text_size(title).x)
        imgui.same_line(spacing=PAD)
    label(percent(input_value), imgui.calc_text_size(WIDEST).x, align=1.0)
    imgui.same_line(spacing=PAD)
    cancel, _ = draw_button('Cancel', name='cancel', width=None)
    imgui.same_line(spacing=PAD)
    draw_progress(input_value, name='bar')
    return cancel, input_value
