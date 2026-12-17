"""examples/job.py with the bars lined up: every row's title takes the widest title's width.

    .venv/bin/python examples/job_aligned.py

The trial of one idea beside the original (job.py stays as it was, for comparison): a row here is
`aligned`, draw_job's layout with a `room` for the title, built from job_view's own helpers.
"""
from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_progress
from meltygui.view.common.job_view import WIDEST, label, percent
from meltygui.view.common.value_view import PAD

import job as original
from job import Jobs, jobs


@gui(listen=(), height=None)
def aligned(input_value: float, title='', room=0.0, width=0.0, height=0.0):
    """draw_job with the title `room` wide (0: its own width)."""
    label(title, room or imgui.calc_text_size(title).x)
    imgui.same_line(spacing=PAD)
    label(percent(input_value), imgui.calc_text_size(WIDEST).x, align=1.0)
    imgui.same_line(spacing=PAD)
    cancel, _ = draw_button('Cancel', name='cancel', width=None)
    imgui.same_line(spacing=PAD)
    draw_progress(input_value, name='bar')
    return cancel, input_value


@gui(listen=(), no_save=('started',))
def rows(input_value: Jobs, started=False, width=0.0, height=0.0, draw_state=None, cache=None):
    if not started:
        node = cache.current
        input_value.start(lambda: cache.wake(node))
        draw_state.started = True
    titles = {name: f'{name} (cancelled)' if name in input_value.stopped else name for name in input_value.done}
    room = max(imgui.calc_text_size(title).x for title in titles.values())
    for name, share in input_value.done.items():
        cancel, _ = aligned(share, title=titles[name], room=room, key=name, width=width)
        if cancel:
            input_value.stopped.add(name)
    return False, input_value


if __name__ == '__main__':
    original.rows = rows                # job()'s root draws these rows instead
    os_window(min_width=360, min_height=180, use_cache=False)(original.job)
