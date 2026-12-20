"""examples/job.py with a reversible Cancel: Undo puts the last cancelled job back where it was,
with its progress, and it carries on.

    .venv/bin/python examples/job_undo.py

Cancel still drops the row (draw_job is unchanged); the caller keeps what it cancelled.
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
        self.cancelled = []                             # (index, job), the last cancelled at the end
        self.ready = threading.Condition()

    def start(self):
        with self.ready:
            for title, rate in JOBS:
                self.made += 1
                self.jobs.append(Job(f'{title} {self.made}', rate))
            self.ready.notify()

    def cancel(self, job):
        with self.ready:
            self.cancelled.append((self.jobs.index(job), job))
            self.jobs.remove(job)

    def undo(self):
        with self.ready:
            at, job = self.cancelled.pop()
            self.jobs.insert(min(at, len(self.jobs)), job)
            self.ready.notify()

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
def job_meter(cache=None):
    started, _ = draw_button('Start', name='start', width=None)
    if started:
        board.start()
    if board.cancelled:
        imgui.same_line()
        undone, _ = draw_button(f'Undo {board.cancelled[-1][1].title}', name='undo', width=None)
        if undone:
            board.undo()
            cache.invalidate(board)                     # changed in place, outside the view that shows it
    imgui.same_line()
    imgui.text(f'{sum(job.done < 1. for job in board.jobs)} running')
    jobs(board, name='jobs')
