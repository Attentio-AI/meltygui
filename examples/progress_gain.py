"""Progress with its last step: what each job gained since Step was pressed, marked on its bar.

    .venv/bin/python examples/progress_gain.py

The trial beside examples/progress.py (which stays as it was, for comparison). `Gain.before` keeps
the shares from before the last Step; `gain` paints the stretch between then and now over the
unchanged `draw_progress`. Press Step a few times: the bright stretch is how far each job moved.
"""
import random

from meltygui import gui, imgui, os_window, run, save
from meltygui.rust import draw_button, draw_progress
from meltygui.view.common.progress_view import INSET, share
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, the colour of a gained stretch.
PAD = 8.0
NAME = 90.0
TEXT = (0.92, 0.94, 0.96)
GAINED = (0.6, 1.0, 1.1, 0.55)          # over the bar: brighter than it, a little above white


@save
class Gain:
    done = {'render': 0.1, 'bake': 0.45, 'upload': 0.0, 'train': 0.8}
    before = {}


@gui(listen=())
def gain(input_value: float, before=0.0, width=0.0, height=0.0):
    """The stretch of the track between `before` and `input_value`, drawn over the bar."""
    span = width - 2.0 * INSET
    start = INSET + span * share(min(before, input_value))
    end = INSET + span * share(input_value)
    if end > start:
        imgui.get_window_draw_list().add_rect_filled(start, INSET, end, height - INSET, GAINED, 0.0)


@gui(listen=())
def job(input_value: float, title='', before=0.0, width=0.0, height=0.0):
    imgui.get_window_draw_list().add_text(0.0, (height - imgui.get_text_line_height()) * 0.5, TEXT, title)
    draw_progress(input_value, name='bar', left=NAME, top=0.0, width=width - NAME, height=height)
    gain(input_value, name='gain', before=before, left=NAME, top=0.0, width=width - NAME, height=height)


def progress_gain(width=None, height=None):
    tall = row()
    stepped, _ = draw_button('Step', name='step', left=PAD, top=PAD, width=None, height=tall)
    top = tall + 2.0 * PAD
    for at, (name, done) in enumerate(Gain.done.items()):
        job(done, key=name, title=name, before=Gain.before.get(name, done), left=PAD, top=top + at * (tall + PAD),
            width=width - 2.0 * PAD, height=tall)
    if stepped:
        Gain.before = dict(Gain.done)
        Gain.done = {name: min(done + random.uniform(0.0, 0.3), 1.0) for name, done in Gain.done.items()}


if __name__ == '__main__':
    os_window(progress_gain, min_width=320, min_height=160, use_cache=False)
    run()
