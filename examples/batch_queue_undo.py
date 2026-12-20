"""Next idea for `draw_queue`: undo a cancel. The batch of examples/batch_queue.py, plus Undo.

    .venv/bin/python examples/batch_queue_undo.py

The rows of a running queue move up under the pointer when one is cancelled, so a second click
cancels the next job. Undo puts the last cancelled job back where it was, at the share it had,
and it carries on from there. Each Undo reaches one cancel further back; New batch forgets them.
The view is unchanged: the app sees a cancel as the keys that left the mapping since the frame
before. That is not the call that returned True: Cancel runs the queue on its own first, and the
root runs after it with the keys already gone, so `shown` keeps the rows of the last root run.
`UndoBatch` is kept in UndoBatch.pkl beside this file.
"""
import threading
import time
import zlib

from meltygui import os_window, save
from meltygui.core.windowing.glfw_utils import request_render
from meltygui.rust import draw_button, draw_queue
from meltygui.view.common.queue_view import share

FRESH = ('decode frames', 'denoise', 'upscale 4x', 'encode h265', 'write thumbnails', 'upload')
PACE = (20., 60.)               # seconds a job takes, shortest and longest
TICK = 1 / 20                   # seconds between progress reports
PAD = 10.


@save
class UndoBatch:
    jobs = dict.fromkeys(FRESH, 0.)
    gone = []                   # (position, name, share) of each cancel, latest last


def pace(name):
    """Seconds `name` takes: fixed per name, so a restart or a cancel leaves the others' pace alone."""
    low, high = PACE
    return low + (high - low) * (zlib.crc32(name.encode()) % 1000) / 999


class Ticker:
    """Calls `wake` every TICK seconds on a thread while `on`. Here `wake` is a frame: the root
    is uncached, so every frame runs it."""
    def __init__(self):
        self.on, self.thread, self.then = False, None, None

    def run(self, on, wake):
        self.on = on
        if not on:
            self.then = None            # idle: the next batch starts from 0 seconds, not from the pause
        if on and not (self.thread and self.thread.is_alive()):
            def tick():
                while self.on:
                    time.sleep(TICK)
                    wake()
            self.thread = threading.Thread(target=tick, daemon=True)
            self.thread.start()

    def step(self):
        """Seconds since the last step, 0 on the first."""
        now = time.monotonic()
        then, self.then = self.then, now
        return now - then if then is not None else 0.


ticker = Ticker()
shown = []                      # (name, share) of the rows the queue had at the end of the last root run


def advance(jobs, seconds):
    """Move each unfinished job on by `seconds`. Returns whether any is still unfinished."""
    for name, value in jobs.items():
        if share(value) < 1.:
            jobs[name] = min(share(value) + seconds / pace(name), 1.)
    return any(share(value) < 1. for value in jobs.values())


def restore(jobs, at, name, value):
    """Put `name` back at position `at` of `jobs`, in place, so the dict keeps its identity."""
    items = list(jobs.items())
    items.insert(min(at, len(items)), (name, value))
    jobs.clear()
    jobs.update(items)


@os_window(name='Batch queue with undo', app_id='meltygui-batch-queue-undo', width=460, height=300,
           use_cache=False)
def app(width=None, height=None, cache=None):
    batch = UndoBatch
    fresh, _ = draw_button('New batch', name='fresh', left=PAD, top=PAD, width=None)
    if fresh:
        batch.jobs, batch.gone = dict.fromkeys(FRESH, 0.), []
        shown.clear()
    cancelled = [(at, name, value) for at, (name, value) in enumerate(shown) if name not in batch.jobs]
    if cancelled:
        batch.gone = batch.gone + cancelled
    if batch.gone:
        undo, _ = draw_button(f'Undo cancel {batch.gone[-1][1]}', name='undo', left=PAD + 100., top=PAD, width=None)
        if undo:
            *batch.gone, last = batch.gone
            restore(batch.jobs, *last)
            cache.invalidate(batch.jobs)
    seconds = ticker.step()
    running = advance(batch.jobs, seconds)
    if seconds:
        cache.invalidate(batch.jobs)    # changed in place, outside the queue that shows it
    ticker.run(running, request_render)
    draw_queue(batch.jobs, name='queue', left=PAD, top=PAD + 34., width=width - 2. * PAD)
    shown[:] = batch.jobs.items()
