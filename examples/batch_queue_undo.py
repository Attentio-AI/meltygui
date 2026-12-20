"""batch_queue.py, plus Undo for the last Cancel: a cancelled job comes back where it was, at the
fraction it had, and its work resumes.

    .venv/bin/python examples/batch_queue_undo.py

`draw_queue` is unchanged: the caller sees what Cancel deleted by comparing the keys with those of
its own last run (`SHOWN`). The press runs the view before the root, so the key is already gone
when the root's call returns: a copy taken just before the call would not see it.
Levers: `NAMES`, `SPEEDS` (fraction per second), `STEP` (seconds between updates).
"""
import threading
import time

import meltygui_imgui as imgui
from meltygui import os_window
from meltygui.rust import draw_button, draw_queue

NAMES = ('decode', 'resize', 'denoise', 'encode', 'thumbnail', 'upload')
SPEEDS = (0.30, 0.22, 0.08, 0.12, 0.40, 0.05)
STEP = 0.1

JOBS = {}                       # what the view shows and edits: {job_name: fraction_done}
CANCELLED = []                  # (job_name, fraction) in the order cancelled: Undo takes the last
SHOWN = {}                      # JOBS as the root last left it


class Worker:
    """Stands in for the batch: `done` is its own progress, `wake` asks the root to run."""

    def __init__(self):
        self.done, self.run, self.thread = {}, 0, None

    def start(self, wake):
        self.wake = wake
        self.done = dict.fromkeys(NAMES, 0.0)
        JOBS.clear()
        JOBS.update(self.done)
        CANCELLED.clear()
        self.resume(fresh=True)

    def resume(self, fresh=False):
        """A new thread on a restart, or when an undone job finds the old one finished."""
        if fresh or not self.thread.is_alive():
            self.run += 1
            self.thread = threading.Thread(target=self.work, args=(self.run,), daemon=True)
            self.thread.start()

    def work(self, run):
        while run == self.run:
            time.sleep(STEP)
            live = [job for job in NAMES if job in JOBS and self.done[job] < 1.0]
            if not live:
                return
            for job in live:
                self.done[job] = min(1.0, self.done[job] + SPEEDS[NAMES.index(job)] * STEP)
            self.wake()


worker = Worker()


def feed(cache):
    moved = False
    for job in JOBS:
        if JOBS[job] != worker.done[job]:
            JOBS[job] = worker.done[job]
            moved = True
    if moved:
        cache.invalidate(JOBS)


def undo(cache):
    """Put the last cancelled job back in its place, in the same mapping."""
    job, _ = CANCELLED.pop()
    kept = {**JOBS, job: worker.done[job]}
    JOBS.clear()
    JOBS.update((name, kept[name]) for name in NAMES if name in kept)
    cache.invalidate(JOBS)
    worker.resume()


@os_window(min_width=320, min_height=160)
def batch_queue_undo(cache=None):
    if not worker.run:
        node = cache.current
        worker.start(lambda: cache.wake(node))
    restart, _ = draw_button('Restart', name='restart', width=None)
    if restart:
        worker.start(worker.wake)
        cache.invalidate(JOBS)
    if CANCELLED:
        imgui.same_line()
        if draw_button(f'Undo {CANCELLED[-1][0]}', name='undo', width=None)[0]:
            undo(cache)
    feed(cache)
    cancelled, _ = draw_queue(JOBS, name='queue')
    if cancelled:
        CANCELLED.extend((job, done) for job, done in SHOWN.items() if job not in JOBS)
    SHOWN.clear()
    SHOWN.update(JOBS)
