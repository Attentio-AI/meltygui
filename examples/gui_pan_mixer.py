"""A mixer: a `draw_pan` row for each channel, and automation that moves a channel's pan.

    .venv/bin/python examples/gui_pan_mixer.py

What to try: drag a pan field sideways (left goes negative), click it to type a pan, press Center
for 0.0. Vox starts automated: a thread sweeps its pan and its row follows. Flip a channel's Auto
chip to start or stop it. The channels are a `@save` class, kept between runs in Mixer.pkl beside
this file.

Parts: `Mixer` the model, `Automation` the thread that writes pans, `board` the channels, `mixer`
the window.
"""
import math
import threading
import time

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_pan

# Levers: sizes in logical pixels, the automation's motion, colours.
PAD = 8.0
GAP = 6.0                       # between two rows, and between a pan row and the Auto chip
SPACE = 8.0                     # room above and below the text of a row's controls
NAME = 72.0                     # the channel's name, left of its pan
AUTO = 64.0                     # the Auto chip, right of the pan
RATE = 0.25                     # sweeps a second
DEPTH = 0.8                     # how far a sweep goes to each side
TICK = 1.0 / 60.0               # seconds between two automation writes
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)


@save
class Mixer:
    """The channels in order, {name: {'pan': float, 'auto': bool}}. The values here are what a first
    launch starts from."""
    channels = {'Kick': {'pan': 0.0, 'auto': False},
                'Bass': {'pan': -0.15, 'auto': False},
                'Keys': {'pan': -0.6, 'auto': False},
                'Guitar': {'pan': 0.45, 'auto': False},
                'Vox': {'pan': 0.0, 'auto': True}}


class Automation:
    """Writes the pan of every channel whose 'auto' is on, TICK apart, on a thread of its own, then
    wakes the view that shows them. While no channel is automated it waits and wakes nothing."""

    def __init__(self):
        self.channels = {}
        self.wake = None
        self.armed = threading.Event()
        self.stopped = False

    def start(self, channels, wake):
        self.channels = channels
        self.wake = wake
        self.follow()
        threading.Thread(target=self.run, name='automation', daemon=True).start()

    def follow(self):
        """Run while a channel is automated: call it after an 'auto' flipped."""
        if any(channel['auto'] for channel in self.channels.values()):
            self.armed.set()
        else:
            self.armed.clear()

    def stop(self):
        self.stopped = True
        self.armed.set()

    def run(self):
        while True:
            self.armed.wait()
            if self.stopped:
                return
            now = time.monotonic()
            for at, channel in enumerate(list(self.channels.values())):
                if channel['auto']:
                    channel['pan'] = round(DEPTH * math.sin(math.tau * RATE * now + at), 3)
            self.wake()
            time.sleep(TICK)


@gui(listen=(), no_save=('automation',))
def board(input_value: dict, automation: Automation, width=0.0, height=0.0, cache=None):
    """Each channel's name, its pan row and its Auto chip, under a header. Returns (True, channels)
    after an edit."""
    if automation.wake is None:
        node = cache.current
        automation.start(input_value, lambda: cache.wake(node))
        cache.on_retire(node, automation.stop)
    line = imgui.get_text_line_height()
    tall = line + 2.0 * SPACE
    text = (tall - line) * 0.5
    across = PAD + NAME
    auto = width - PAD - AUTO
    draw_list = imgui.get_window_draw_list()
    draw_list.add_text(PAD, PAD + text, DIM, 'Channel')
    draw_list.add_text(across, PAD + text, DIM, 'Pan')
    draw_list.add_text(auto, PAD + text, DIM, 'Auto')
    changed = False
    for at, name in enumerate(input_value):
        channel = input_value[name]
        top = PAD + (at + 1) * (tall + GAP)
        draw_list.add_text(PAD, top + text, TEXT, name)
        panned, channel['pan'] = draw_pan(channel['pan'], key=name, left=across, top=top, width=auto - GAP - across,
                                          height=tall)
        flipped, channel['auto'] = draw_bool(channel['auto'], key=name, left=auto, top=top, width=AUTO, height=tall)
        if flipped:
            automation.follow()
        if panned or flipped:
            changed = True
    return changed, input_value


@os_window(min_width=320, min_height=240, use_cache=False)
def mixer(width=None, height=None):
    board(Mixer.channels, name='board', left=0.0, top=0.0, width=width, height=height)
