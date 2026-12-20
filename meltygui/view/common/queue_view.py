"""A batch of jobs: a row per job with its share done, under a bar for the whole batch.

    changed, jobs = draw_queue(jobs)            # {job_name: fraction done, 0 to 1}

Cancel on an unfinished job deletes it from `jobs` in place: the dict and the other jobs stay as
they are and the view returns (True, jobs). A job at 1 or more is finished and has no Cancel. The
top row is the batch: how many jobs are done and the mean share of those still in it. None or NaN
counts as nothing done yet. Width fills by default, height wraps the rows.

The bars are `draw_progress` and the buttons `draw_button`, so their levers and styles reach them.
GAP and CANCEL are the levers of a row, `batch` writes the top row's caption.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import TINT, draw_button
from meltygui.view.common.progress_view import WIDE, draw_progress
from meltygui.view.common.value_view import PAD, box_row, look

GAP = 6.                        # between the name, the bar and the button, and under the batch row
CANCEL = 'Cancel'               # the button's caption


def share(value):
    """The part of a job done, 0 to 1. None, NaN and anything else that is no number count as 0."""
    if isinstance(value, (int, float)) and not math.isnan(value):
        return min(max(float(value), 0.), 1.)
    return 0.


def batch(done, count):
    return f'{done} of {count} done' if count else 'No jobs'


@gui(listen=(), height=None)
def row(input_value=None, title='', label=0., cancel=True, width=0., height=0., canvas=None):
    """`title` in a column `label` wide, the bar, then Cancel or its empty slot, so bars line up.
    Returns (True, input_value) on Cancel."""
    if canvas.height is None:
        height = min(height, box_row())
    button = imgui.core._box_text(CANCEL).x + 2. * PAD        # what draw_button wraps to
    imgui.dummy(label, height)
    y = (height - imgui.core._box_text(title).y) * .5
    imgui.get_window_draw_list().add_text(0., y, look(TINT).text, title)
    imgui.same_line(0., GAP)
    draw_progress(input_value, name='bar', width=max(width - label - button - 2. * GAP, 0.), height=height)
    imgui.same_line(0., GAP)
    if not cancel:
        imgui.dummy(button, height)
        return False, input_value
    pressed, _ = draw_button(CANCEL, name='cancel', width=button, height=height)
    return pressed, input_value


@gui(listen=(), height=None)
def draw_queue(input_value: dict, width=0., height=0., canvas=None):
    """Return (True, input_value) after Cancel deleted a job from it. Width fills by default, height wraps."""
    jobs = list(input_value.items())
    done = sum(1 for _, value in jobs if share(value) >= 1.)
    caption = batch(done, len(jobs))
    label = max([imgui.core._box_text(str(name)).x for name, _ in jobs] + [imgui.core._box_text(caption).x])
    if canvas.width is None:
        width = min(width, label + WIDE + imgui.core._box_text(CANCEL).x + 2. * PAD + 2. * GAP)
    whole = sum(share(value) for _, value in jobs) / len(jobs) if jobs else None
    row(whole, name='batch', title=caption, label=label, cancel=False, width=width)
    imgui.dummy(width, GAP)
    changed = False
    for name, value in jobs:
        pressed, _ = row(value, key=name, title=str(name), label=label, cancel=share(value) < 1., width=width)
        if pressed:
            del input_value[name]
            changed = True
    return changed, input_value
