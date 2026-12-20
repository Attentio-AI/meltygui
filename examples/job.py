"""Several jobs progressing on a worker thread, each a `draw_job` row with its own Cancel.

    .venv/bin/python examples/job.py

Cancel stops that job and drops its row; the others carry on. Start adds a fresh batch.
The worker sleeps while no job runs, so the window is idle once every job is done or cancelled.
JOBS and STEP are the levers.
"""
import threading

from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_job

JOBS = (('Download weights', .21), ('Tokenize corpus', .09), ('Warm cache', .5), ('Export mesh', .14))
STEP = 1 / 30                   # seconds between the worker's updates


class Job:
    def __init__(self, title, rate):
        self.title, self.rate, self.done = title, rate, 0.


class Board:
    """The jobs and the thread that advances them. Plain fields, one wake per update."""

    def __init__(self):
        self.jobs, self.made, self.wake = [], 0, None
        self.ready = threading.Condition()

    def start(self):
        with self.ready:
            for title, rate in JOBS:
                self.made += 1
                self.jobs.append(Job(f'{title} {self.made}', rate))
            self.ready.notify()

    def cancel(self, job):
        with self.ready:
            self.jobs.remove(job)

    def run(self):
        while True:
            with self.ready:
                self.ready.wait_for(lambda: any(job.done < 1. for job in self.jobs))
                self.ready.wait(STEP)                   # woken early only by start()
                for job in self.jobs:
                    job.done = min(job.done + job.rate * STEP, 1.)
            self.wake()


board = Board()


@gui(listen=(), no_save=('started',))
def jobs(input_value: Board, started=False, draw_state=None, cache=None):
    if not started:
        node = cache.current
        input_value.wake = lambda: cache.wake(node)
        threading.Thread(target=input_value.run, name='jobs', daemon=True).start()
        draw_state.started = True
    cancelled = False
    for job in list(input_value.jobs):
        cancel, _ = draw_job(job.done, title=job.title, key=job.title)
        if cancel:
            input_value.cancel(job)
            cancelled = True
    return cancelled, input_value                       # an edit in place: the row goes next frame


@os_window(min_width=360, min_height=160, use_cache=False)
def job_meter():
    started, _ = draw_button('Start', name='start', width=None)
    if started:
        board.start()
    imgui.same_line()
    imgui.text(f'{sum(job.done < 1. for job in board.jobs)} running')
    jobs(board, name='jobs')
