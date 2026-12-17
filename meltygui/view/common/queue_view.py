"""A batch monitor: the batch's progress as a whole, then a row per job, `{job_name: fraction_done}`.

    changed, _ = draw_queue(batch)          # Cancel on a job removes it from `batch`, in place

An unfinished job has a Cancel button (`draw_job`); a finished one (fraction 1 or more) only its bar.
Cancel deletes that one key: the other jobs and the dict itself are kept, and `changed` is true in
that run. The batch row is the mean of the jobs' fractions, each clamped to 0 to 1, NaN as 0;
an empty batch shows '--'. Width fills, height wraps to the rows; pass a height and `scroll=True`
for a long batch. The levers are below and in job_view.py.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.job_view import WIDEST, draw_job, label, percent
from meltygui.view.common.progress_view import draw_progress, share
from meltygui.view.common.value_view import PAD

TITLE = 'Batch'                 # the label of the whole batch's row
DONE = 1.0                      # a job at or past this has no Cancel


def overall(jobs):
    """The batch's done share: the mean of its jobs' drawn shares, NaN when there are none."""
    if not jobs:
        return math.nan
    return sum(share(fraction) for fraction in jobs.values()) / len(jobs)


@gui(listen=(), height=None)
def bar(input_value: float, title='', width=0.0, height=0.0):
    """A row without Cancel: title, percent and a bar that fills the rest."""
    label(title, imgui.calc_text_size(title).x)
    imgui.same_line(spacing=PAD)
    label(percent(input_value), imgui.calc_text_size(WIDEST).x, align=1.0)
    imgui.same_line(spacing=PAD)
    draw_progress(input_value, name='bar')


@gui(height=None)
def draw_queue(input_value: dict, title=TITLE, width=0.0, height=0.0):
    """Return (True, input_value) in the run a job was cancelled; that job's key is gone from it."""
    bar(overall(input_value), name='batch', title=title)
    cancelled = []
    for name, fraction in input_value.items():
        if fraction >= DONE:
            bar(fraction, key=name, title=str(name))
            continue
        cancel, _ = draw_job(fraction, key=name, title=str(name))
        if cancel:
            cancelled.append(name)
    for name in cancelled:
        del input_value[name]
    return bool(cancelled), input_value

