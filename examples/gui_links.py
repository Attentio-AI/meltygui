"""Links between views: nothing here asks for one.

    .venv/bin/python examples/gui_links.py

Top, left and middle: one dict drawn twice. `gain` and `bias` hold the same number, `steps` and
`count` the same int, `name` and `label` the same text: each row is joined to its own twin only.
Top right, views of this app's own. `plot` gets the `Curve` object the dict holds, and `dial` the
number `mix`, each handed on through a variable and a function. Two numbers are computed where the
view is called, one of them from a literal of the code below. All are joined at once: the object
by being that object, the numbers by how the call spells them. `scaled(settings)` computes inside a
function, which the call does not spell: drag `bias`, and it is joined to it from then on.
Hover any end. A middle click on a row of the code's tree brings its literal into view.

Bottom: a disposable copy of gui_editor_sample.py as it was at launch (read only), as it is now,
and its tree. Drag a number in the tree or type in the middle editor: the literal stays joined to
its row, and the lines that differ from the launch text are joined across the two editors.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, gui, imgui, os_window, rows
from meltygui.rust import draw_any, draw_editor, draw_float


class Curve:
    """A thing the dict holds: its row shows this text, `plot` draws its points."""

    def __init__(self, points):
        self.points = points

    def __repr__(self):
        return f'Curve of {len(self.points)} points'


settings = {'gain': 0.5, 'bias': 0.5, 'mix': 0.25, 'steps': 7, 'count': 7, 'name': 'left', 'label': 'left',
            'curve': Curve((.1, .5, .3, .9, .6, .8)), 'shape': {'gain': 0.5, 'rows': 7}}

sample = Path(__file__).with_name('gui_editor_sample.py')
scratch = Path(tempfile.mkdtemp(prefix='melty-links-')) / sample.name
shutil.copyfile(sample, scratch)
source = Source(scratch)
launch = Source(scratch.read_text(), source.file.path)       # another text of the same path: a revision of it


@gui(height=26.)
def dial(input_value: float, width=0., height=0., event=None):
    """A bar that a sideways drag fills."""
    value = input_value
    if event.left_mouse_drag():
        value = round(min(max(event.x / width, 0.), 1.), 3)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0., 4., width, height - 4., (.12, .13, .15), 4.)
    draw_list.add_rect_filled(0., 4., width * min(max(value, 0.), 1.), height - 4., (.25, .55, .95), 4.)
    return value != input_value, value


@gui(height=56., listen=())
def plot(input_value: Curve, width=0., height=0.):
    """The points of a curve as a line."""
    points = input_value.points
    imgui.get_window_draw_list().add_polyline(
        [(at * width / (len(points) - 1), height - 4. - point * (height - 8.)) for at, point in enumerate(points)],
        (.35, .85, .6), 0, 2.)


def through(value):
    return value


def scaled(values):
    """What the call that shows it does not spell: only an edit tells what it is made of."""
    return values['bias'] * values['shape']['rows']


@gui
def uses(input_value: dict, width=0.):
    """What the app does with the dict besides listing it."""
    curve = input_value['curve']
    imgui.text('plot(through(curve))')
    plot(through(curve), width=width - 16.)
    mix = input_value['mix']
    imgui.text('dial(through(mix))')
    turned, mix = dial(through(mix), width=width - 16.)
    if turned:
        input_value['mix'] = mix
    imgui.text("settings['gain'] * settings['steps']")
    draw_float(input_value['gain'] * input_value['steps'], name='product', editable=False, width=width - 16.)
    imgui.text("round(scaled(settings), 3)")
    draw_float(round(scaled(input_value), 3), name='scaled', editable=False, width=width - 16.)
    imgui.text("source['SCALE'] * settings['count']")
    draw_float((source['SCALE'] if 'SCALE' in source else 0.) * input_value['count'], name='code', editable=False,
               width=width - 16.)
    return turned, input_value


@os_window(name='Links', app_id='meltygui-gui-links', width=1500, height=900)
def app(values: list, code: list, bands: list):
    with rows(('values', 'code'), sizes=bands or (300, None), padding=0) as frame:
        with frame.cell('values'):
            with columns(('first', 'second', 'uses'), key='values', sizes=values or (420, 420, None)) as panes:
                with panes.cell('first'):
                    draw_any(settings, name='first', expand=2)
                with panes.cell('second'):
                    draw_any(settings, name='second', expand=2)
                with panes.cell('uses'):
                    uses(settings)
                values[:] = panes.sizes()
        with frame.cell('code'):
            with columns(('launch', 'now', 'tree'), key='code', sizes=code or (540, 540, None)) as panes:
                with panes.cell('launch'):
                    draw_editor(launch, name='launch', editable=False)
                with panes.cell('now'):
                    draw_editor(source, name='now')
                with panes.cell('tree'):
                    draw_any(source, name='tree')
                code[:] = panes.sizes()
        bands[:] = frame.sizes()
