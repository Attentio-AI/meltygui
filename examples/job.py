"""Several jobs, each a `draw_job` row, advancing on a thread. Cancel stops that job only.

    .venv/bin/python examples/job.py

The window is declared under the main guard, so importing this file opens nothing.
A job runs to 1.0 at its own speed; a cancelled one stays where it stopped and its row says so.
Restart puts every job back at 0.
"""
import threading
import time

from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_job

PAD = 8.0
TICK = 0.05                     # seconds between steps of the worker
SPEEDS = {'Render': 0.07, 'Upload': 0.15, 'Index': 0.04, 'Export': 0.25}   # share per second


class Jobs:
    """name -> fraction, stepped on a thread while any job runs. `stopped` holds the cancelled ones."""
    def __init__(self):
        self.done = dict.fromkeys(SPEEDS, 0.0)
        self.stopped = set()
        self.wake = None
        self.awake = threading.Event()

    def running(self):
        return [name for name, share in self.done.items() if share < 1.0 and name not in self.stopped]

    def start(self, wake):
        self.wake = wake

        def work():
            while True:
                self.awake.wait()
                time.sleep(TICK)
                for name in self.running():
                    self.done[name] = min(self.done[name] + SPEEDS[name] * TICK, 1.0)
                if not self.running():
                    self.awake.clear()          # idle: the thread waits and nothing redraws
                self.wake()
        threading.Thread(target=work, name='jobs', daemon=True).start()
        self.awake.set()


jobs = Jobs()


@gui(listen=(), no_save=('started',))
def rows(input_value: Jobs, started=False, width=0.0, height=0.0, draw_state=None, cache=None):
    """One `draw_job` row per job, under each other."""
    if not started:
        node = cache.current
        input_value.start(lambda: cache.wake(node))
        draw_state.started = True
    for name, share in input_value.done.items():
        title = f'{name} (cancelled)' if name in input_value.stopped else name
        cancel, share = draw_job(share, title=title, key=name, width=width)
        if cancel:
            input_value.stopped.add(name)       # the caller decides what Cancel does
    return False, input_value


def job(width=None, height=None, cache=None):
    imgui.set_cursor_pos((PAD, PAD))
    restart, _ = draw_button('Restart', name='restart', width=None)
    if restart:
        jobs.done = dict.fromkeys(SPEEDS, 0.0)
        jobs.stopped.clear()
        jobs.awake.set()
        cache.invalidate(jobs)              # changed outside the view that shows it
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos()[1] + PAD))
    rows(jobs, name='rows', width=width - 2.0 * PAD, height=None)


if __name__ == '__main__':
    # Decorating boots the window (app.py), so it happens here: importing this file draws nothing.
    os_window(min_width=360, min_height=180, use_cache=False)(job)
