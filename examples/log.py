"""Reading a long event history with `draw_log`.

    .venv/bin/python examples/log.py

`Events.lines` is the app's log, a tuple of str kept in Events.pkl beside this file. Append, Burst
and Long append by passing a new tuple. Type in the search box, page with the pager or by typing a
page number, press an entry to read it in full. While the last page is shown it follows the appends.
"""
import random

from meltygui import imgui, os_window, save
from meltygui.rust import draw_button, draw_log

PAD = 8.0
KINDS = ('info', 'warn', 'error')
WORDS = ('loaded', 'saved', 'model.pt', 'step', 'loss', 'cuda:0', 'batch', 'grad', 'checkpoint', 'timeout')


def event(number):
    """A made-up line of history: a level and a few words, sometimes several lines long."""
    pick = random.Random(number)
    text = f'{pick.choice(KINDS)}: ' + ' '.join(pick.choice(WORDS) for _ in range(pick.randint(3, 9)))
    if pick.random() < 0.08:
        text += '\n' + '\n'.join(f'  at frame {deep}: ' + ' '.join(pick.choice(WORDS) for _ in range(12)) for deep in range(4))
    return f'{number:05d} {text}'


@save
class Events:
    lines = tuple(event(number) for number in range(500))


def log(width=None, height=None):
    imgui.set_cursor_pos((PAD, PAD))
    one, _ = draw_button('Append', name='append', width=None)
    imgui.same_line()
    burst, _ = draw_button('Burst', name='burst', width=None)
    imgui.same_line()
    long, _ = draw_button('Long', name='long', width=None)
    count = len(Events.lines)
    if one:
        Events.lines = Events.lines + (event(count),)
    if burst:
        Events.lines = Events.lines + tuple(event(count + at) for at in range(50))
    if long:
        Events.lines = Events.lines + (f'{count:05d} info: ' + ' '.join(random.choice(WORDS) for _ in range(120)),)
    top = 2.0 * PAD + imgui.get_frame_height()
    draw_log(Events.lines, name='events', left=PAD, top=top, width=width - 2.0 * PAD, height=height - top - PAD)


if __name__ == '__main__':
    # Decorated here, not above `log`: a decoration registers the window, so importing this file opens nothing.
    os_window(min_width=360, min_height=240, use_cache=False)(log)
