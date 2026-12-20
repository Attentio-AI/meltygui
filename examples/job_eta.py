"""job.py with one more thing per row: the time left, estimated from the pace so far.

    .venv/bin/python examples/job_eta.py

The estimate is the caller's: a fixed width label before the row, so `draw_job` stays as it is and
the bars of every row still end together. It changes once a second, so the label runs that often.
Levers: `FIRST`, `TICK`, `WIDE`.
"""
import itertools
import math
import random
import threading
import time

import meltygui_imgui as imgui

from meltygui import gui, os_window
from meltygui.rust import draw_button, draw_job
from meltygui.view.common.value_view import PAD, SLATE, box_row, look

FIRST = (('Render frames', 6.0), ('Bake lighting', 11.0), ('Export', 3.0))     # name, seconds to finish
TICK = 0.05                     # seconds between a worker's steps
WIDE = 64.0                     # the label's width, so the rows line up


class Job:
    def __init__(self, title, seconds):
        self.title, self.seconds = title, seconds
        self.done = 0.0
        self.begun = time.monotonic()
        self.stopped = threading.Event()

    def left(self):
        """Seconds to go at the pace so far, as the label shows them."""
        if self.done >= 1.0:
            return 'done'
        if self.done <= 0.0:
            return ''
        return f'{math.ceil((time.monotonic() - self.begun) * (1.0 - self.done) / self.done)} s'

    def start(self, wake):
        def work():
            while self.done < 1.0 and not self.stopped.wait(TICK):
                self.done = min((time.monotonic() - self.begun) / self.seconds, 1.0)
                wake()
        threading.Thread(target=work, daemon=True).start()


class Board:
    def __init__(self):
        self.ids = itertools.count(1)
        self.jobs = {}
        self.wake = None

    def add(self, seconds, title=''):
        key = next(self.ids)
        job = self.jobs[key] = Job(title or f'Job {key}', seconds)
        job.start(self.wake)


@gui(listen=(), height=None)
def left(input_value: str, width=0.0, height=0.0, canvas=None):
    """The time left, right aligned in a fixed width."""
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)
    text = imgui.core._box_text(input_value)
    imgui.get_window_draw_list().add_text(width - text.x - PAD, max((height - text.y) * 0.5, 0.0),
                                          look(SLATE).dim, input_value)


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
        left(job.left(), key=('left', key), width=WIDE)
        imgui.same_line()
        cancel, _ = draw_job(job.done, title=job.title, key=key)
        if cancel:
            job.stopped.set()
            del board.jobs[key]


@os_window
def job_eta():
    jobs(name='jobs')
