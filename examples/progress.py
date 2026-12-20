"""Many jobs, each with a progress bar, in an order you pick and a look edited beside them.

    .venv/bin/python examples/progress.py

- Run advances every started job from a worker thread; Start begins one that has not started.
- The tabs reorder the list. Rows keep their identity by key, so a bar never jumps to another job.
- Drag a job's number to set its share by hand, past 1 or below 0 too.
- The right pane edits `Bar`, the style every bar gets from outside the view. It writes into this file.
  `Picked` restyles the one job named by `HIGHLIGHT` through a key selector.
"""
import random
import threading
import time

from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_float, draw_str, draw_tabs

from progress_view import draw_progress

ORDERS = {'Added': 'added', 'Progress': 'done', 'Name': 'title'}
TICK = 0.05                     # seconds between worker steps
STEP = 0.03                     # the largest share a job advances per step
HIGHLIGHT = 'render'            # the key `Picked` styles


@save
class Jobs:
    items = {'fetch': {'title': 'Fetch data', 'done': 1.0}, 'train': {'title': 'Train', 'done': 0.42},
             'render': {'title': 'Render', 'done': 0.08}, 'export': {'title': 'Export', 'done': 0.0},
             'upload': {'title': 'Upload', 'done': None}}
    order = 'added'
    running = False
    next = 1


@save(to_code=True)
class Bar:
    radius = 0
    background = (0.0, 0.0, 0.0)


@save(to_code=True)
class Picked:
    background = (0.12, 0.0, 0.08)


bar = Source(Bar)
picked = Source(Picked)
LOOKS = {draw_progress: style(Bar), (HIGHLIGHT, draw_progress): style(Picked)}   # one table: a new one each run would rerun the rows


def run(wake):
    """Advance started jobs until all are done or Run is pressed again."""
    while Jobs.running:
        live = [job for job in Jobs.items.values() if job['done'] is not None and job['done'] < 1.0]
        if not live:
            break
        for job in live:
            job['done'] = min(job['done'] + random.random() * STEP, 1.0)
        wake()
        time.sleep(TICK)
    Jobs.running = False
    wake()


@gui(height=None)
def job(input_value: float = None, title=''):
    """One row: the title, the share as a number (a Start button before it begins) and the bar."""
    draw_str(title, editable=False, width=110)
    imgui.same_line()
    if input_value is None:
        started, _ = draw_button('Start', width=70)
        value = 0.0 if started else None
    else:
        _, value = draw_float(input_value, width=70)
    imgui.same_line()
    draw_progress(value)
    return value != input_value, value


def ordered(items, order):
    keys = list(items)
    if order == 'added':
        return keys
    if order == 'done':
        return sorted(keys, key=lambda key: -1.0 if items[key]['done'] is None else items[key]['done'], reverse=True)
    return sorted(keys, key=lambda key: items[key]['title'].lower())


@gui(scroll=True)
def board(cache=None):
    """The toolbar and the rows. The worker wakes this view, which passes each row its new share."""
    node = cache.current
    pressed, _ = draw_button('Pause' if Jobs.running else 'Run', name='run', width=None)
    if pressed:
        Jobs.running = not Jobs.running
        if Jobs.running:
            threading.Thread(target=run, args=(lambda: cache.wake(node),), daemon=True).start()
    imgui.same_line()
    added, _ = draw_button('Add', name='add', width=None)
    if added:
        Jobs.items = {**Jobs.items, f'job{Jobs.next}': {'title': f'Job {Jobs.next}', 'done': None}}
        Jobs.next += 1
    imgui.same_line()
    _, Jobs.order = draw_tabs(Jobs.order, options=ORDERS, name='order')
    with style(inside=LOOKS):
        for key in ordered(Jobs.items, Jobs.order):
            item = Jobs.items[key]
            changed, done = job(item['done'], title=item['title'], key=key)
            if changed:
                item['done'] = done


@gui
def looks():
    draw_any(bar, name='bar', height=None)
    draw_any(picked, name='picked', height=None)


@os_window
def progress():
    with columns(('jobs', 'look'), sizes=(0.65, 0.35)) as panes:
        with panes.cell('jobs'):
            board()
        with panes.cell('look'):
            looks()
