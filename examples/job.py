"""Several jobs, each a `draw_job` row that advances on its own; Cancel stops that one.

    .venv/bin/python examples/job.py

The jobs advance on a thread, which asks the window for a frame (`cache.request_frame`) only while one is running.
"""
import threading
import time

from meltygui import os_window, run
from meltygui.rust import draw_job

RATES = {'Download weights': 0.07, 'Tokenize corpus': 0.12, 'Train epoch': 0.03, 'Export': 0.2}
TICK = 1 / 30                   # seconds between steps of the jobs
PAD = 10.0                      # pixels around the rows


class Jobs:
    """{name: {'done': share, 'state': 'running' | 'cancelled' | 'finished'}}, stepped on a thread."""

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
            if self.wake:
                self.wake()


jobs = Jobs()


def job(width=None, height=None, cache=None):
    if jobs.wake is None:                   # the first run: an immediate root runs on every frame, so a frame is the wake
        jobs.wake = lambda: cache.request_frame and cache.request_frame()
        jobs.thread.start()
    for name, item in jobs.items.items():
        title = name if item['state'] == 'running' else f'{name} ({item["state"]})'
        cancel, done = draw_job(item['done'], key=name, title=title, left=PAD, top=None,
                                width=width - 2.0 * PAD)
        if cancel and item['state'] == 'running':
            item['state'] = 'cancelled'
            print(f'cancelled {name} at {done:.0%}', flush=True)


if __name__ == '__main__':          # decorated here: an @os_window anywhere starts the importer's loop
    os_window(min_width=360, min_height=160, use_cache=False)(job)
    run()
