"""A job's status row: a Cancel button, the job's name and how much of it is done.

    cancel, done = draw_job(job.done, title=job.name, key=job.id)
    if cancel:
        job.stop()                      # the caller decides what a press cancels

Fills across and is one control high. The button and the name wrap, then the bar takes the rest,
so the bars of a column of rows end together. None is not started yet (an empty bar), and with no
title there is no name. The bar is `draw_progress`, styled as that view.
Levers: the caption `CANCEL`, the name's colour `look(TINT).text`.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.progress_view import draw_progress
from meltygui.view.common.value_view import PAD, SLATE, box_row, look

CANCEL = 'Cancel'
TINT = SLATE                    # the tint the name's colour is taken from


@gui(listen=(), width=None, height=None)
def name(input_value: str, width=0.0, height=0.0, canvas=None):
    """A job's name, as wide as its text and as high as a control."""
    text = imgui.core._box_text(input_value)
    if canvas.width is None:
        width = min(width, text.x + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_text(PAD, max((height - text.y) * 0.5, 0.0), look(TINT).text, input_value)
    draw_list.pop_clip_rect()


@gui(listen=(), height=None)
def draw_job(input_value: float = None, title='', height=0.0, canvas=None):
    """Return (True, fraction) when Cancel is pressed, else (False, fraction)."""
    tall = None if canvas.height is None else height       # a given height goes to every part
    cancel, _ = draw_button(CANCEL, name='cancel', width=None, height=tall)
    if title:
        imgui.same_line()
        name(title, name='name', height=tall)
    imgui.same_line()
    draw_progress(input_value, name='bar', width=None if canvas.width is None else 1e8, height=tall)
    return cancel, input_value
