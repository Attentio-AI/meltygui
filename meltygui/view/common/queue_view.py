"""A batch of jobs: one bar for the whole batch, then a row per job, {name: done share}.

    changed, batch = draw_queue(batch, name='batch')    # Cancel removes that job from `batch`

An unfinished job is a `draw_job` row: its Cancel deletes its key from the dict in place, the
others and the dict itself stay. A finished job (share 1 or more) has no Cancel. The batch bar
is the mean of the shares, each held to 0..1, so a cancelled job leaves the mean. The levers are
below and in job_view.py and progress_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.job_view import GAP, draw_job
from meltygui.view.common.progress_view import TINT, draw_progress, share
from meltygui.view.common.value_view import box_row, look

TOTAL = 'Batch'                 # the label of the bar for the whole batch


def overall(batch):
    """The batch's done share: the mean of its jobs' shares, 0 for an empty batch."""
    return sum(share(done) for done in batch.values()) / len(batch) if batch else 0.0


def caption(title):
    """A name drawn on the row's line, as draw_job draws it, then the next view beside it."""
    row = box_row()
    label = imgui.calc_text_size(title)
    x, y = imgui.get_cursor_pos()       # the line this row is on: the queue stacks its rows
    imgui.dummy(label.x, row)
    imgui.get_window_draw_list().add_text(x, y + (row - label.y) * 0.5, look(TINT).text, title)
    imgui.same_line(spacing=GAP)


@gui(listen=(), height=None)
def draw_queue(input_value: dict, width=0.0, height=0.0):
    """Show the batch `input_value` ({name: done share}). Returns (True, input_value) in the run
    a job's Cancel removed it. Width fills by default, height wraps the rows."""
    caption(TOTAL)
    draw_progress(overall(input_value), name='total')
    cancelled = []
    for job, done in input_value.items():
        if share(done) >= 1.0:
            caption(str(job))
            draw_progress(done, key=('done', job))
        elif draw_job(done, key=job, title=str(job))[0]:
            cancelled.append(job)
    for job in cancelled:
        del input_value[job]
    return bool(cancelled), input_value
