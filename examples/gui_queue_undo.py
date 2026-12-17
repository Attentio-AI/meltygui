"""An experiment beside gui_queue.py: take back a Cancel. The plain monitor is still gui_queue.py.

    .venv/bin/python examples/gui_queue_undo.py

Cancel a job, then press its Restore chip under the list: it comes back at the fraction it was
cancelled at and counts on (at the end of the order). The chips are the view's own state, so
`draw_queue` and the caller's dict stay as they are.
"""
from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_queue
from meltygui.view.common.job_view import percent

from gui_queue import clock, jobs, ticker


@gui(height=None, no_save=('cancelled',))
def undo_queue(input_value: dict, cancelled: dict, width=0.0, height=0.0):
    """`draw_queue`, and a Restore chip per job it cancelled. Returns (True, input_value) on either."""
    before = dict(input_value)
    changed, _ = draw_queue(input_value, name='queue')
    for name in before.keys() - input_value.keys():
        cancelled[name] = before[name]
    for name, fraction in list(cancelled.items()):
        restore, _ = draw_button(f'Restore {name} {percent(fraction)}', key=name, width=None)
        imgui.same_line()
        if restore:
            input_value[name] = cancelled.pop(name)
            changed = True
    imgui.new_line()
    return changed, input_value


def queue_undo(width=None, height=None, cache=None):
    ticker(clock, name='ticker', left=0.0, top=0.0, width=1.0, height=1.0)
    changed, _ = undo_queue(jobs, name='undo')
    if changed:
        cache.invalidate(ticker)            # a restored job may need the clock again


def main():
    os_window(min_width=320, min_height=160, use_cache=False)(queue_undo)


if __name__ == '__main__':
    main()
