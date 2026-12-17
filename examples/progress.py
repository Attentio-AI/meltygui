"""Progress bars: `draw_progress` (meltygui/view/common/progress_view.py) for several jobs.

    .venv/bin/python examples/progress.py

Run a copy in a folder of its own, so `Jobs.pkl` lands there. What to try:
- Step advances every job by its own rate; a finished job rests full. Reset empties them.
- Reverse and Sort reorder the jobs: each bar stays with its job (`key=`), wherever it moves.
- Drag a number in the style editor on the right: the bars are drawn inside `with style(Bars)`,
  so the track, the fill and the outline change from outside the view. The toolbar keeps its look.
"""
from meltygui import columns, gui, imgui, os_window, run, save, style
from meltygui.rust import draw_button, draw_progress, style_editor
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, colours, how fast each job goes per Step.
LABEL = 70.0                    # room for a job's name left of its bar
TEXT = (0.92, 0.94, 0.96)
RATES = {'render': 0.1, 'encode': 0.25, 'upload': 0.05, 'index': 0.4}


@save
class Jobs:
    """The app's model, kept in Jobs.pkl. A first launch starts from these."""
    done = {'render': 0.0, 'encode': 0.35, 'upload': 1.0, 'index': 0.6}
    order = ['render', 'encode', 'upload', 'index']


class Bars:
    """A live style for the bars: offsets added to what the view draws."""
    background = (0.0, 0.0, 0.0)
    radius = 0
    outline = 0.0


@gui(listen=(), width=LABEL, height=None)
def label(input_value: str):
    """A job's name, as high as a bar."""
    tall = row()
    imgui.dummy(LABEL, tall)
    imgui.get_window_draw_list().add_text(0.0, (tall - imgui.get_text_line_height()) * 0.5, TEXT, input_value)


@gui
def board(input_value=None):
    """The toolbar, then a job per line: its name, then its bar filling the rest."""
    toolbar()
    with style(Bars):
        for job in Jobs.order:
            label(job, key=('label', job))
            imgui.same_line()
            draw_progress(Jobs.done[job], key=job)


def toolbar():
    step, _ = draw_button('Step', width=None)
    imgui.same_line()
    reverse, _ = draw_button('Reverse', width=None)
    imgui.same_line()
    ordered, _ = draw_button('Sort', width=None)
    imgui.same_line()
    reset, _ = draw_button('Reset', width=None)
    if step:
        Jobs.done = {job: min(fraction + RATES[job], 1.0) for job, fraction in Jobs.done.items()}
    if reverse:
        Jobs.order = Jobs.order[::-1]
    if ordered:
        Jobs.order = sorted(Jobs.order, key=lambda job: -Jobs.done[job])
    if reset:
        Jobs.done = dict.fromkeys(Jobs.done, 0.0)


def progress(width=None, height=None):
    with columns(('jobs', 'style'), sizes=(None, 260)) as panes:
        with panes.cell('jobs'):
            board(name='board')
        with panes.cell('style'):
            style_editor(Bars)


if __name__ == '__main__':
    os_window(progress, min_width=420, min_height=200)
    run()
