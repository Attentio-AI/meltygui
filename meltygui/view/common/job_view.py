"""A job's status row: its name, the completed share as a bar, and Cancel.

    cancel, _ = draw_job(job.done, title=job.name, key=job.id)     # fills across, one row high
    if cancel:
        job.stop()

A press reports (True, fraction); the caller decides what to cancel. The bar is `draw_progress` and
the button `draw_button`, so their levers and styles reach them here. NAME, GAP and CANCEL are the
levers of the row.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import TINT, draw_button
from meltygui.view.common.progress_view import WIDE, draw_progress
from meltygui.view.common.value_view import PAD, box_row, look

NAME = 160.                     # least width of the name, so the bars of a column of rows line up
GAP = 6.                        # between the name, the bar and the button
CANCEL = 'Cancel'               # the button's caption


@gui(height=None)
def draw_job(input_value: float = 0., title='', width=0., height=0., canvas=None):
    """Return (True, input_value) when Cancel is pressed. Width fills by default, height wraps."""
    if canvas.height is None:
        height = min(height, box_row())
    name = max(NAME, imgui.core._box_text(title).x) if title else 0.
    button = imgui.core._box_text(CANCEL).x + 2. * PAD       # what draw_button wraps to
    lead = name + GAP if title else 0.
    if canvas.width is None:
        width = min(width, lead + WIDE + GAP + button)
    if title:
        imgui.dummy(name, height)
        y = (height - imgui.core._box_text(title).y) * .5
        imgui.get_window_draw_list().add_text(0., y, look(TINT).text, title)
        imgui.same_line(0., GAP)
    draw_progress(input_value, name='bar', width=max(width - lead - GAP - button, 0.), height=height)
    imgui.same_line(0., GAP)
    pressed, _ = draw_button(CANCEL, name='cancel', width=None, height=height)
    return pressed, input_value
