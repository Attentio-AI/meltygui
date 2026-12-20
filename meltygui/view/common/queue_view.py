"""A batch of jobs: one bar for the whole batch, then a row per job.

    _, batch = draw_queue(batch)            # batch is {job_name: fraction_done}

Cancel on an unfinished job deletes that name from the mapping, in place: the other jobs, their
order and the mapping itself are kept, and the call returns (True, the same mapping). A finished
job (1 or more) has no Cancel. The batch bar is the mean of the jobs, each clamped to 0..1, with
None or NaN (not started) counted as 0; with no jobs it is empty. Its caption counts the finished.
When the caller changes fractions in place, it calls `cache.invalidate(batch)` on the render thread.
The names share a column as wide as the widest, so every bar starts and ends at the same x.
A row is `draw_button`, job_view's `name` and `draw_progress`, keyed by the job's name.
Levers: the caption in `caption`, `DONE`, `CANCEL` (job_view).
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.job_view import CANCEL, name
from meltygui.view.common.progress_view import draw_progress
from meltygui.view.common.value_view import PAD, box_row

DONE = 1.0                      # a job at or past this is finished: no Cancel


def share(done):
    """A job's part of the batch bar."""
    return 0.0 if done is None or math.isnan(done) else min(max(done, 0.0), 1.0)


def caption(finished, total):
    return f'{finished}/{total}'


@gui(listen=(), height=None)
def draw_queue(input_value: dict):
    """Return (True, input_value) when a job was cancelled (deleted from it), else (False, input_value)."""
    shares = [share(done) for done in input_value.values()]
    count = caption(sum(done >= DONE for done in shares), len(shares))
    column = max(imgui.core._box_text(text).x for text in (count, *map(str, input_value))) + 2.0 * PAD
    button = imgui.core._box_text(CANCEL).x + 2.0 * PAD      # what a wrapping Cancel takes
    imgui.dummy(button, box_row())
    imgui.same_line()
    name(count, name='count', width=column)
    imgui.same_line()
    draw_progress(sum(shares) / len(shares) if shares else None, name='batch')
    changed = False
    for job, done in list(input_value.items()):
        if share(done) >= DONE:
            imgui.dummy(button, box_row())                  # finished: nothing to cancel
        elif draw_button(CANCEL, key=job, width=None)[0]:
            del input_value[job]
            changed = True
        imgui.same_line()
        name(str(job), key=job, width=column)
        imgui.same_line()
        draw_progress(done, key=job)
    return changed, input_value
