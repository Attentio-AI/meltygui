"""Read a long event history with `draw_log`.

    .venv/bin/python examples/log.py

Type in the search to keep the matching events, page through them with the arrows or the page
number, and click an event to read it in full. Add appends one event: the last page follows it.
"""
import random

from meltygui import imgui, os_window, save
from meltygui.rust import draw_button, draw_log

KINDS = ('saved', 'loaded', 'trained epoch', 'evaluated', 'exported', 'warning', 'error')


def event(n):
    """A made up event: mostly one line, some long, a few with a traceback."""
    pick = random.Random(n)
    kind = pick.choice(KINDS)
    text = f'{9 + n // 3600:02d}:{n // 60 % 60:02d}:{n % 60:02d} {kind} run-{pick.randrange(40)} loss={pick.random():.4f}'
    if kind == 'warning':
        text += ' gradient norm above threshold on ' + ', '.join(f'layer.{i}.weight' for i in range(pick.randrange(4, 30)))
    if kind == 'error':
        text += '\nTraceback (most recent call last):\n  File "train.py", line 88, in step\n    loss.backward()\nRuntimeError: CUDA out of memory'
    return text


@save
class Events:
    lines = tuple(event(n) for n in range(2000))


@os_window(name='Log', width=760, height=560)
def log():
    added, _ = draw_button('Add', width=None)
    if added:
        Events.lines += (event(len(Events.lines)),)
    draw_log(Events.lines)
