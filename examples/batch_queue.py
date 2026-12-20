"""Monitor a batch with `draw_queue`: {job_name: fraction done}, Cancel deletes an unfinished job.

    .venv/bin/python examples/batch_queue.py

The jobs advance on their own, each at its own pace. Press Cancel on one: it leaves the mapping,
the others keep going and the batch bar on top is the mean of what is left. New batch starts over.
`Batch` is kept in Batch.pkl beside this file, so a restart resumes where the jobs were.

`Ticker` stands in for a batch's workers reporting in: a thread that only wakes the view, which
writes the fractions on the render thread, so Cancel and the progress never race. It stops when
every job is done. The levers are FRESH (the jobs a new batch has), PACE and TICK.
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
class Batch:
    jobs = dict.fromkeys(FRESH, 0.)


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


def advance(jobs, seconds):
    """Move each unfinished job on by `seconds`. Returns whether any is still unfinished."""
    for name, value in jobs.items():
        if share(value) < 1.:
            jobs[name] = min(share(value) + seconds / pace(name), 1.)
    return any(share(value) < 1. for value in jobs.values())


@os_window(name='Batch queue', app_id='meltygui-batch-queue', width=460, height=300, use_cache=False)
def app(width=None, height=None, cache=None):
    fresh, _ = draw_button('New batch', name='fresh', left=PAD, top=PAD, width=None)
    if fresh:
        Batch.jobs = dict.fromkeys(FRESH, 0.)
    seconds = ticker.step()
    running = advance(Batch.jobs, seconds)
    if seconds:
        cache.invalidate(Batch.jobs)    # changed in place, outside the queue that shows it
    ticker.run(running, request_render)
    draw_queue(Batch.jobs, name='queue', left=PAD, top=PAD + 34., width=width - 2. * PAD)

