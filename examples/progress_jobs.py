"""Watch jobs finish and reorder them while they run: `draw_progress(fraction, key=job)`.

    .venv/bin/python examples/progress_jobs.py

What to try:
- Drag a row by its grip (left) up or down past its neighbours while the jobs run. Reverse and
  Sort reorder all of them; each bar keeps its own job.
- Pause stops the worker thread: nothing runs until Run. Finished jobs rest.
- The style editor (floating) restyles every bar from the caller: `background` brightens the
  track and the fill, `radius` adds to their corners. Any `style` keyword can go in `Bar`.

Levers: TICK and SPEEDS set how fast the jobs move, PITCH and GRIP the rows.
"""
import math
import random
import threading
import time

from meltygui import gui, imgui, os_window, save, style
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_progress, style_editor

TICK = 0.05                         # seconds between the worker's steps
SPEEDS = (0.002, 0.012)             # the least and most a job advances per step, as a share
PITCH = 34.0                        # height of a row
GRIP = 26.0                         # width of the drag handle at a row's left
NAME = 96.0                         # width of a job's name
SHARE = 52.0                        # width of the percentage at a row's right
BAR = 14.0                          # height of a bar
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)


@save
class Jobs:
    """Each job's fraction, in the order shown. Kept between runs in Jobs.pkl."""
    order = ['Index', 'Preview', 'Export', 'Thumbnails', 'Upload', 'Backup']
    done = {name: 0.0 for name in order}
    speed = {name: 0.006 for name in order}
    running = True


@save(to_code=True)
class Bar:
    """The bars' style, offsets on what draw_progress draws. Edited live by the style editor."""
    background = 0.0                # grey added to the track and the fill; (r, g, b) for a colour
    radius = 0


class Worker:
    """Advances every unfinished job on a thread and wakes the list; waits without polling while paused."""
    def __init__(self):
        self.going = threading.Event()
        self.thread = None
        self.wake = None

    def start(self, wake):
        self.wake = wake
        self.thread = threading.Thread(target=self.run, name='progress-jobs', daemon=True)
        self.thread.start()

    def run(self):
        while self.going.wait():
            moved = False
            for name, fraction in list(Jobs.done.items()):
                if fraction < 1.0:
                    Jobs.done[name] = min(fraction + Jobs.speed[name], 1.0)
                    moved = True
            if moved:
                self.wake()
            else:
                self.going.clear()          # everything finished: rest until Restart
            time.sleep(TICK)


@gui(cursor=mouse_cursor.HAND)
def row(input_value: list, job='', fraction=0.0, width=0.0, height=0.0, event=None):
    """One job of the order `input_value`: a grip that drags `job` through it (moved in place), its
    name, its bar and its share."""
    event.reach(0.0, 0.0, GRIP, height)
    moved = False
    if event.left_mouse_drag():
        # The row follows the pointer: rows above or below it in its own coordinates.
        at = input_value.index(job)
        target = min(max(at + math.floor(event.y / height), 0), len(input_value) - 1)
        if target != at:
            input_value.insert(target, input_value.pop(at))
            moved = True
    draw_list = imgui.get_window_draw_list()
    middle = (height - imgui.get_text_line_height()) * 0.5
    draw_list.add_text(8.0, middle, DIM, f'')
    draw_list.add_text(GRIP, middle, TEXT, job)
    draw_list.add_text(width - SHARE, middle, DIM, f'{fraction:4.0%}')
    with style(Bar):
        draw_progress(fraction, name='bar', left=GRIP + NAME, top=(height - BAR) * 0.5,
                      width=width - GRIP - NAME - SHARE - 8.0, height=BAR)
    return moved, input_value


@gui(scroll=True, no_save=('worker',))
def board(input_value: list, worker: Worker, running=True, width=0.0, height=0.0, cache=None):
    """Every job, one keyed row each. Woken by the worker after each step; `running` pauses it."""
    if worker.thread is None:
        node = cache.current
        worker.start(lambda: cache.wake(node))
    if running:
        worker.going.set()
    else:
        worker.going.clear()
    changed = False
    for at, name in enumerate(list(input_value)):
        moved, _ = row(input_value, key=name, job=name, fraction=Jobs.done[name],
                       left=0.0, top=at * PITCH, width=width, height=PITCH)
        if moved:
            changed = True
    return changed, input_value


@os_window(min_width=420, min_height=240, use_cache=False)
def progress_jobs(width=None, height=None, cache=None):
    top = 8.0
    paused, _ = draw_button('Pause' if Jobs.running else 'Run', name='run', left=8.0, top=top, width=70.0)
    imgui.same_line()
    reverse, _ = draw_button('Reverse', name='reverse', width=None)
    imgui.same_line()
    sort, _ = draw_button('Sort', name='sort', width=None)
    imgui.same_line()
    restart, _ = draw_button('Restart', name='restart', width=None)
    if paused:
        Jobs.running = not Jobs.running
    if reverse:
        Jobs.order.reverse()
    if sort:
        Jobs.order.sort(key=lambda name: -Jobs.done[name])
    if restart:
        for name in Jobs.order:
            Jobs.done[name] = 0.0
            Jobs.speed[name] = random.uniform(*SPEEDS)
        Jobs.running = True
    if reverse or sort or restart:
        cache.invalidate(Jobs.order)        # changed in place, outside the view that shows it
    top += 40.0
    board(Jobs.order, name='board', running=Jobs.running, left=0.0, top=top, width=width, height=height - top)
    style_editor(Bar, name='style', melty_window=True, initial={'left': width - 300.0, 'top': height - 110.0})

