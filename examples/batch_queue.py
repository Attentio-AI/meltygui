"""Monitor a batch with `draw_queue`: {job_name: fraction_done}, and Cancel deletes one job.

    .venv/bin/python examples/batch_queue.py

A worker thread advances the jobs. It keeps its own fractions and only reads `JOBS` to learn what
was cancelled; the render thread copies its fractions into `JOBS` (`feed`), so the mapping is only
ever written on one thread. Restart fills the batch again.
Levers: `NAMES`, `SPEEDS` (fraction per second), `STEP` (seconds between updates).
"""
import threading
import time

from meltygui import os_window
from meltygui.rust import draw_button, draw_queue

NAMES = ('decode', 'resize', 'denoise', 'encode', 'thumbnail', 'upload')
SPEEDS = (0.30, 0.22, 0.08, 0.12, 0.40, 0.05)
STEP = 0.1

JOBS = {}                       # what the view shows and edits: {job_name: fraction_done}


class Worker:
    """Stands in for the batch: `done` is its own progress, `wake` asks the root to run."""

    def __init__(self):
        self.done = {}
        self.run = 0            # a restart retires the old thread

    def start(self, wake):
        self.run, self.wake = self.run + 1, wake
        self.done = dict.fromkeys(NAMES, 0.0)
        JOBS.clear()
        JOBS.update(self.done)
        threading.Thread(target=self.work, args=(self.run,), daemon=True).start()

    def work(self, run):
        while run == self.run:
            time.sleep(STEP)
            live = [job for job in NAMES if job in JOBS and self.done[job] < 1.0]
            if not live:
                return          # finished or all cancelled: nothing runs when idle
            for job in live:
                self.done[job] = min(1.0, self.done[job] + SPEEDS[NAMES.index(job)] * STEP)
            self.wake()


worker = Worker()


def feed(cache):
    """Render thread: bring the worker's fractions into `JOBS`, skipping cancelled jobs."""
    moved = False
    for job in JOBS:
        if JOBS[job] != worker.done[job]:
            JOBS[job] = worker.done[job]
            moved = True
    if moved:
        cache.invalidate(JOBS)  # changed in place, outside the view that shows it


@os_window(min_width=320, min_height=160)
def batch_queue(cache=None):
    if not worker.run:
        node = cache.current
        worker.start(lambda: cache.wake(node))
    restart, _ = draw_button('Restart', name='restart', width=None)
    if restart:
        worker.start(worker.wake)
        cache.invalidate(JOBS)
    feed(cache)
    draw_queue(JOBS, name='queue')
