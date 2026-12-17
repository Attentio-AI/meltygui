"""A batch of jobs that advance on a thread; Cancel on a row removes that job.

    .venv/bin/python examples/batch_queue.py

`batch` is the {name: done share} the batch is: the worker raises the shares of the jobs still in
it and `draw_queue` deletes a cancelled one, so a cancelled job stops advancing and leaves the
batch bar. Change STEP or the jobs to try other batches.
"""
import random
import threading
import time

from meltygui import gui, os_window
from meltygui.rust import draw_queue

STEP = 0.02                     # the most a job advances in a tick
TICK = 0.1                      # seconds between ticks

batch = {'resize images': 0.0, 'train model': 0.0, 'export mesh': 0.0, 'render preview': 1.0, 'upload': 0.0}


def work(batch, wake):
    """Advance every unfinished job a little each tick, until all are done."""
    while any(done < 1.0 for done in batch.values()):
        time.sleep(TICK)
        for job, done in list(batch.items()):
            if job in batch and done < 1.0:
                batch[job] = min(done + random.uniform(0.0, STEP), 1.0)
        wake()


@gui(listen=(), no_save=('started',))
def monitor(input_value: dict, started=False, draw_state=None, cache=None, width=0.0, height=0.0):
    """The queue, and the worker it starts once: each tick wakes this view."""
    if not started:
        node = cache.current
        threading.Thread(target=work, args=(input_value, lambda: cache.wake(node)), daemon=True).start()
        draw_state.started = True
    return draw_queue(input_value, name='queue')


def queue(width=None, height=None):
    monitor(batch, name='monitor', left=8.0, top=8.0, width=width - 16.0, height=None)


if __name__ == '__main__':
    os_window(queue)                    # the window opens when this module's body returns
