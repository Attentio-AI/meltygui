"""Jobs that run on threads: each step stores its share and wakes the lane that shows it, nothing else.

    .venv/bin/python examples/progress_live.py

Press Run on a few lanes, also the floating one. Each bar moves on its own while the rest of the app
rests; when every job is done, nothing runs. A lane's job is its own state, so Run again restarts it.
"""
import threading
import time

from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_progress, draw_str

STEPS = 60                  # steps of a job
PAUSE = .04                 # seconds a step stands in for
NAME = 80.                  # width of a lane's name
LANES = ('render', 'bake', 'train', 'export')


class Job:
    """A share that a worker raises from 0 to 1. `done` is None until the first Run."""

    def __init__(self):
        self.done = None
        self.run = 0            # a new Run makes the previous worker stop

    def start(self, wake):
        self.run += 1
        run = self.run
        self.done = 0.

        def work():
            for step in range(1, STEPS + 1):
                time.sleep(PAUSE)
                if run != self.run:
                    return
                self.done = step / STEPS
                wake()
        threading.Thread(target=work, name='job', daemon=True).start()


@gui(height=None, no_save=('job',))
def lane(input_value: str, job: Job, cache=None):
    """Run, the job's name, then its bar filling the row."""
    pressed, _ = draw_button('Run', width=None)
    if pressed:
        node = cache.current
        job.start(lambda: cache.wake(node))
    imgui.same_line()
    draw_str(input_value, editable=False, width=NAME)
    imgui.same_line()
    draw_progress(job.done)


@gui
def board():
    for name in LANES:
        lane(name, key=name)


@os_window
def progress_live():
    board()
    lane('floating', name='floating', melty_window=True, initial={'left': 60, 'top': 200, 'width': 420, 'height': 60})
