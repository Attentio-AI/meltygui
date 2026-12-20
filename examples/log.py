"""Event history in `draw_log`: search it, page through the matches, click an entry to read it all.

    .venv/bin/python examples/log.py

`Events.lines` is a tuple the app appends to by passing a new one. Add 1000 makes a long history,
Stream adds a line a second (the log follows on its last page), Trace adds one long entry.
The history, the search, the page and the open entries are kept for the next launch.
"""
import random
import threading
import time

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_log

WORDS = ('render', 'upload', 'cache', 'resize', 'save', 'load', 'click', 'scroll', 'font', 'shader')
LEVELS = ('info', 'info', 'info', 'warn', 'error')


@save
class Events:
    lines = ()
    streaming = False


def event(number):
    pick = random.Random(number)
    return f'{pick.choice(LEVELS)} {pick.choice(WORDS)} {pick.choice(WORDS)} took {pick.randint(1, 900)} us'


def trace(number):
    frames = '\n'.join(f'  frame {at}: {event(number * 31 + at)}' for at in range(12))
    return f'error crash in {event(number)} with a long explanation that runs on ' * 3 + '\n' + frames


class Stream:
    """Appends a line a second while `Events.streaming`, from a thread: a stand-in for any producer."""

    def __init__(self):
        self.wake, self.started, self.ticks = None, False, 0

    def start(self, wake):
        self.wake = wake
        if not self.started:
            self.started = True
            threading.Thread(target=self.run, daemon=True, name='log-stream').start()

    def run(self):
        while True:
            time.sleep(1.)
            if Events.streaming:
                self.ticks += 1
                self.wake()


stream = Stream()


@gui(height=None, no_save=('seen',))
def toolbar(input_value: tuple, streaming=False, seen=None, cache=None, draw_state=None):
    """Return (changed, lines) with what the buttons append."""
    if seen is None:
        seen = stream.ticks
    stream.start(lambda node=cache.current: cache.wake(node))
    many, _ = draw_button('Add 1000', name='many', width=None)
    imgui.same_line()
    long, _ = draw_button('Trace', name='trace', width=None)
    imgui.same_line()
    toggled, _ = draw_button('Stop' if streaming else 'Stream', name='stream', width=None)
    if toggled:
        Events.streaming = not Events.streaming
    count, lines = len(input_value), input_value
    if many:
        lines += tuple(event(at) for at in range(count, count + 1000))
    if long:
        lines += (trace(count),)
    lines += tuple(event(at) for at in range(len(lines), len(lines) + stream.ticks - seen))
    draw_state.seen = stream.ticks
    return toggled or lines is not input_value, lines       # a toggle runs the caller, which passes `streaming`


@os_window
def log():
    _, Events.lines = toolbar(Events.lines, streaming=Events.streaming)
    draw_log(Events.lines, page_size=20)

