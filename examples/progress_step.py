"""Progress with its last step: what each job gained in the last Step, lit above white on its bar.

    .venv/bin/python examples/progress_step.py

The experiment beside examples/progress.py (the plain comparison, still runnable). `draw_progress`
is unchanged: `step` draws it, then `gain` paints the share from the value before to the value now,
as a view on top. Press Step a few times and watch which jobs move most; Reverse keeps each gain
with its job. Run a copy in a folder of its own, so `Steps.pkl` lands there.
"""
from meltygui import gui, imgui, os_window, run, save
from meltygui.rust import draw_button, draw_progress
from meltygui.view.common.progress_view import share
from meltygui.view.common.value_view import ROUND, row

# Levers: sizes in logical pixels, colours (extended sRGB: above 1.0 is brighter than white), rates.
LABEL = 70.0
TEXT = (0.92, 0.94, 0.96)
LIT = (0.0, 1.6, 1.8, 1.0)      # the last step: the fill's teal, about two stops above it
RATES = {'render': 0.1, 'encode': 0.25, 'upload': 0.05, 'index': 0.4}


@save
class Steps:
    done = dict.fromkeys(RATES, 0.0)
    before = dict.fromkeys(RATES, 0.0)
    order = list(RATES)


@gui(listen=(), width=LABEL, height=None)
def label(input_value: str):
    tall = row()
    imgui.dummy(LABEL, tall)
    imgui.get_window_draw_list().add_text(0.0, (tall - imgui.get_text_line_height()) * 0.5, TEXT, input_value)


@gui(listen=())
def gain(input_value: tuple, width=0.0, height=0.0):
    """(before, now): the share between them, lit. Drawn over a bar of the same size."""
    start = width * share(input_value[0])
    end = width * share(input_value[1])
    if end > start:
        draw_list = imgui.get_window_draw_list()
        draw_list.push_clip_rect(start, 0.0, end, height, True)
        draw_list.add_rect_filled(0.0, 0.0, width, height, LIT, ROUND)
        draw_list.pop_clip_rect()


@gui(listen=(), height=None)
def step(input_value: tuple, width=0.0, height=0.0, canvas=None):
    """A bar for (before, now) with its gain on top."""
    tall = row()
    draw_progress(input_value[1], name='bar', left=0.0, top=0.0, width=width, height=tall)
    gain(input_value, name='gain', left=0.0, top=0.0, width=width, height=tall)
    imgui.dummy(width, tall)


@gui
def board(input_value=None):
    stepped, _ = draw_button('Step', width=None)
    imgui.same_line()
    reverse, _ = draw_button('Reverse', width=None)
    imgui.same_line()
    reset, _ = draw_button('Reset', width=None)
    if stepped:
        Steps.before = dict(Steps.done)
        Steps.done = {job: min(fraction + RATES[job], 1.0) for job, fraction in Steps.done.items()}
    if reverse:
        Steps.order = Steps.order[::-1]
    if reset:
        Steps.done = dict.fromkeys(RATES, 0.0)
        Steps.before = dict(Steps.done)
    for job in Steps.order:
        label(job, key=('label', job))
        imgui.same_line()
        step((Steps.before[job], Steps.done[job]), key=job)


def progress_step(width=None, height=None):
    board(name='board', left=8.0, top=8.0, width=width - 16.0, height=height - 16.0)


if __name__ == '__main__':
    os_window(progress_step, min_width=360, min_height=160)
    run()
