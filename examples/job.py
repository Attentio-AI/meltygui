"""Jobs running on threads, one `draw_job` row each.

    .venv/bin/python examples/job.py

Add starts another job. Cancel on a row stops that job and drops its row: `draw_job` only reports
the press with the fraction it showed, this file decides what the press does. A finished job keeps
its row at 100% until it is cancelled. Jobs live for the run: a restart starts the first three again.
Levers: `FIRST`, `TICK`.
"""
import itertools
import random
import threading
import time

from meltygui import gui, os_window
from meltygui.rust import draw_button, draw_job

FIRST = (('Render frames', 6.0), ('Bake lighting', 11.0), ('Export', 3.0))     # name, seconds to finish
TICK = 0.05                     # seconds between a worker's steps


class Job:
    def __init__(self, title, seconds):
        self.title, self.seconds = title, seconds
        self.done = 0.0
        self.stopped = threading.Event()

    def start(self, wake):
        def work():
            begun = time.monotonic()
            while self.done < 1.0 and not self.stopped.wait(TICK):
                self.done = min((time.monotonic() - begun) / self.seconds, 1.0)
                wake()                  # thread safe: runs the list with the new fraction
        threading.Thread(target=work, daemon=True).start()


class Board:
    """The running jobs by key, in order. Runtime only: threads do not survive a restart."""
    def __init__(self):
        self.ids = itertools.count(1)
        self.jobs = {}
        self.wake = None

    def add(self, seconds, title=''):
        key = next(self.ids)
        job = self.jobs[key] = Job(title or f'Job {key}', seconds)
        job.start(self.wake)


@gui(no_save=('board',), height=None)
def jobs(input_value=None, board: Board = None, cache=None, draw_state=None):
    if board is None:
        board = draw_state.board = Board()
        node = cache.current
        board.wake = lambda: cache.wake(node)
        for title, seconds in FIRST:
            board.add(seconds, title)
    added, _ = draw_button('Add', name='add', width=None)
    if added:
        board.add(random.uniform(2.0, 9.0))
    for key, job in list(board.jobs.items()):
        cancel, _ = draw_job(job.done, title=job.title, key=key)
        if cancel:
            job.stopped.set()
            del board.jobs[key]


@os_window
def job():
    jobs(name='jobs')
