"""The idea after examples/job.py: a list of jobs whose bars line up, every name in one column.

    .venv/bin/python examples/job_columns.py

`job.py` stays the comparison: there each row is as wide as its own name, so the bars start
ragged and a name that grows (" (cancelled)") moves its Cancel button. Here the rows share the
widest name's width, measured once per run of the list, and the state is drawn after the bar.
"""
import threading
import time

from meltygui import gui, imgui, os_window, run
from meltygui.rust import draw_button, draw_progress

RATES = {'Download weights': 0.07, 'Tokenize corpus': 0.12, 'Train epoch': 0.03, 'Export': 0.2}
TICK = 1 / 30
PAD = 10.0                      # pixels around the list
GAP = 6.0                       # pixels between the columns
STATE = 'cancelled'             # the widest word of the last column: its width is the column's


@gui(listen=(), height=None)
def draw_jobs(input_value: dict, width=0.0, height=0.0):
    """{name: {'done': share, 'state': str}} as aligned rows. Returns (True, name) in the run that
    name's Cancel is pressed, else (False, None)."""
    names = max((imgui.calc_text_size(name).x for name in input_value), default=0.0)
    tail = imgui.calc_text_size(STATE).x
    pressed = None
    for name, job in input_value.items():
        imgui.text(name)
        imgui.same_line(names + GAP)
        cancel, _ = draw_button('Cancel', key=name, width=None)
        imgui.same_line(spacing=GAP)
        draw_progress(job['done'], key=name, width=max(width - imgui.get_cursor_pos().x - tail - GAP, 1.0))
        imgui.same_line(spacing=GAP)
        imgui.text(job['state'] if job['state'] != 'running' else '')
        if cancel:
            pressed = name
    return pressed is not None, pressed


class Jobs:
    def __init__(self):
        self.items = {name: {'done': 0.0, 'state': 'running'} for name in RATES}
        self.wake = None
        self.thread = threading.Thread(target=self.run, name='jobs', daemon=True)

    def run(self):
        while any(job['state'] == 'running' for job in self.items.values()):
            time.sleep(TICK)
            for name, job in self.items.items():
                if job['state'] == 'running':
                    job['done'] = min(job['done'] + RATES[name] * TICK, 1.0)
                    if job['done'] >= 1.0:
                        job['state'] = 'finished'
            self.wake()


jobs = Jobs()


def job_columns(width=None, height=None, cache=None):
    if jobs.wake is None:
        jobs.wake = lambda: cache.request_frame and cache.request_frame()
        jobs.thread.start()
    cancel, name = draw_jobs(jobs.items, name='jobs', left=PAD, top=PAD, width=width - 2.0 * PAD)
    if cancel and jobs.items[name]['state'] == 'running':
        jobs.items[name]['state'] = 'cancelled'
    cache.invalidate(jobs.items)        # changed in place on the thread


if __name__ == '__main__':          # decorated here: an @os_window anywhere starts the importer's loop
    os_window(min_width=360, min_height=160, use_cache=False)(job_columns)
    run()
