"""Links between what is on screen, with no code for them in the views. Experimental.

    .venv/bin/python examples/links_between_views.py

Everything edits disposable copies in a temp folder.

Code      One `Source` in `draw_editor(source)` and `draw_any(source)`, as examples/gui_editor_tree.py
          (which gets the same links unchanged). Point at a control: a ribbon runs to its literal.
          Point at code: to the row that holds it. Drag a number, close a section, scroll, drag the
          divider. Hold Alt for every link at once.
Diff      Two editors on two files. `link(changes)` is all this file adds: the ribbons, their
          colours and their ends come from the surface. Scroll either side, type in either.
          Press a ribbon in the room between (`draw_links()`) to bring both its ends into sight.
Data      A plain dict, no `Source`: two `draw_any` on the same dicts link row to row. `bars`
          paints its own parts, so it says where each is (`cache.shows`): the cost for such a view.

The line at the bottom is an ordinary retained view that reads what the surface drew
(`cache.render.read()`): it runs again only when a link changed or moved.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Changes, Source, columns, gui, imgui, link, os_window, rows
from meltygui.rust import draw_any, draw_button, draw_editor, draw_links, draw_tabs

sample = Path(__file__).with_name('gui_editor_sample.py')
scratch = Path(tempfile.mkdtemp(prefix='melty-links-'))
shutil.copyfile(sample, scratch / 'sample.py')


def revised(text):
    """The sample with a line changed, a function removed and one added."""
    removed = text[text.index('def area(radius):'):text.index('def table(')]
    for old, new in (('SCALE = 1.5', 'SCALE = 2.25'), ("WARM = '#e0703a'", "WARM = '#e0703a'\nCOOL = '#3a8fe0'"),
                     ('def mix(low, high, amount=0.25):', 'def mix(low, high, amount=0.5):'),
                     ('line.append(area(row + column) * SCALE)', 'line.append((row + column) * SCALE)'),
                     (removed, ''), ('    data = np.zeros(STEPS)\n', '    data = [0.0] * STEPS\n    data.reverse()\n')):
        assert old in text, old
        text = text.replace(old, new)
    return text


(scratch / 'revised.py').write_text(revised(sample.read_text()))
source = Source(scratch / 'sample.py')
other = Source(scratch / 'revised.py')
changes = Changes(source, other)        # a model: which lines of one are which lines of the other

DATA = {
    'name': 'melty', 'enabled': True, 'gain': 0.25, 'tint': (0.2, 0.55, 0.9),
    'window': {'width': 1280, 'height': 720, 'position': {'left': 80, 'top': 40}},
    'training': {'rate': 0.3, 'epochs': 12, 'warmup': 5, 'decay': 0.98, 'optimizer': 'adamw'},
}
TABS = ('Code', 'Diff', 'Data')
INK = (.62, .66, .72)
BAR = (.30, .55, .85)


class Show:
    def __init__(self):
        self.tab = TABS[0]


class Bars:
    """Where each bar is. A view that paints its own parts keeps this much for the surface."""
    def __init__(self):
        self.found = {}

    def where(self, part):
        return [self.found[part]] if part in self.found else ()

    def at(self, x, y):
        return next((key for key, (left, top, wide, tall) in self.found.items()
                     if left <= x < left + wide and top <= y < top + tall), None)


@gui(listen=(), no_save=('placed',))
def bars(input_value: dict, placed: Bars, width=0., height=0., cache=None):
    """The numbers of a dict as bars, painted here and not by child views."""
    draw_list = imgui.get_window_draw_list()
    numbers = [(key, value) for key, value in input_value.items() if type(value) in (int, float)]
    most = max((abs(value) for _, value in numbers), default=1.) or 1.
    line = imgui.get_text_line_height() + 10.
    placed.found = {}
    for at, (key, value) in enumerate(numbers):
        top, wide = 8. + at * line, max((width - 120.) * abs(value) / most, 2.)
        draw_list.add_text(8., top + 3., INK, str(key))
        draw_list.add_rect_filled(100., top + 2., 100. + wide, top + line - 4., BAR, 3.)
        placed.found[key] = (100., top + 2., wide, line - 6.)
    cache.shows(input_value, placed)


def told(place):
    """A place in words: a row by its key, a text by its line."""
    if hasattr(place.part, 'low'):
        return f'line {place.obj.native.slice(0, place.part.low).count(chr(10)) + 1}'
    return str(place.part)


@gui(listen=())
def readout(input_value=None, height=0., cache=None):
    """What is linked now, in words. It reads the render like any model: no view told it anything."""
    found = cache.render.read()
    same = [f'{told(a)}  is  {told(b)}' for kind, a, b in found if kind == 'same']
    kinds = [kind for kind, _, _ in found if kind != 'same']
    text = ',  '.join(same[:4]) or ',  '.join(f'{kinds.count(kind)} {kind}' for kind in dict.fromkeys(kinds)) \
        or 'Point at a value or at code. Hold Alt for every link.'
    imgui.get_window_draw_list().add_text(10., (height - imgui.get_text_line_height()) * .5, INK, text)


@gui
def bar(input_value: Show, cache=None):
    """The tabs, and a button whose caption is the state: every link stays drawn, as while Alt is held."""
    every = cache.render.everything
    pressed, _ = draw_button('Every link' if every else 'Pointed link', width=None)
    if pressed:
        cache.render.everything = not every
    imgui.same_line()
    picked, input_value.tab = draw_tabs(input_value.tab, options=TABS)
    return pressed or picked, input_value


@os_window(name='Links between views', app_id='meltygui-links-between-views', width=1500, height=900)
def app(show: Show, code: list, data: list):
    with rows(('tabs', 'body', 'told'), fixed=(34, None, 26), padding=0) as frame:
        with frame.cell('tabs'):
            bar(show)
        with frame.cell('body'):
            if show.tab == 'Code':
                with columns(('code', 'properties'), key='code', sizes=code or (860, None)) as panes:
                    with panes.cell('code'):
                        draw_editor(source, name='code')
                    with panes.cell('properties'):
                        draw_any(source, name='properties')
                    code[:] = panes.sizes()
            elif show.tab == 'Diff':
                # (The cell between is only room for the ribbons: they need none.)
                with columns(('old', 'between', 'new'), key='diff', fixed=(None, 56, None), padding=0) as panes:
                    with panes.cell('old'):
                        draw_editor(source, name='old')
                    with panes.cell('between'):
                        draw_links()        # optional: a ribbon pressed here brings both its ends into sight
                    with panes.cell('new'):
                        draw_editor(other, name='new')
                link(changes)
            else:
                with columns(('all', 'parts'), key='data', sizes=data or None) as panes:
                    with panes.cell('all'):
                        draw_any(DATA, name='all', expand=3)
                    with panes.cell('parts'):
                        with rows(('training', 'bars'), key='parts') as parts:
                            with parts.cell('training'):
                                draw_any(DATA['training'], name='training')
                            with parts.cell('bars'):
                                bars(DATA['training'])
                    data[:] = panes.sizes()
        with frame.cell('told'):
            readout()
