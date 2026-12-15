"""F2 fit trial, live: one gauntlet screen in several panes under one dial.

    cd ~/Desktop/meltygui-w1-f2
    .venv/bin/python trials/f2/fit_demo.py                       # 169 Smart Home: stock | anchor
    .venv/bin/python trials/f2/fit_demo.py 121 plain,stock,anchor
    .venv/bin/python trials/f2/fit_demo.py 169 stock,hold,center,anchor

Panes: `plain` has no style; `stock` has the Type sweep's style with the fit pass off, as the unchanged binding
draws it; `hold`, `center` and `anchor` are the candidate's three policies. Drag `k` (0.88 to 1.24; the plan's
sweep is 0.88 to 1.08) and watch the same place in each pane. `pane` picks what the last pane shows.
Each pane is its own running copy of the screen with its own state, so a click in one does not act in another.
The fit mode is a switch of this build's binding (`meltygui_imgui.core.style_fit`): each pane's copy sets its own
as its frame begins. Hosting uses the gauntlet's `counted_children` workaround for `with imgui.begin_child`.
Levers: FACE, BASE, STOPS (the sweep), GAP (between panes), Dial (what starts selected).
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import meltygui_imgui as imgui
from tests.gauntlet import readout

from meltygui import gui_module, os_window, style
from meltygui.rust import draw_dropdown, draw_float

FACE, BASE, STOPS = 'DejaVu Sans', 18, 4
GAP, BAR = 12.0, 44.0
MODES = ('stock', 'hold', 'center', 'anchor')        # the binding's numbers 0..3
NUMBER = int(sys.argv[1]) if len(sys.argv) > 1 else 169
PANES = tuple(sys.argv[2].split(',')) if len(sys.argv) > 2 else ('stock', 'anchor')
NAME = next(n for n in readout.gauntlet.names() if int(n.split('_')[0]) == NUMBER)
WIDE, TALL = readout.gauntlet.target(NAME)['size']
FOLDER = Path(tempfile.mkdtemp(prefix='f2-fit-demo-'))
# Appended to each pane's copy: its fit mode is set where its own frame begins, whoever runs it.
SWITCH = '''

_f2_draw = draw
def draw():
    imgui.core.style_fit({mode})
    _f2_draw()
'''


class Dial:
    k = 1.0             # the Type sweep's factor per level
    pane = PANES[-1]    # what the last pane shows


def guest(pane):
    """The screen as its own running app, with this pane's fit mode. `plain` and `stock` draw with the pass off."""
    path = FOLDER / f'{NAME}_{pane}.py'
    if not path.exists():
        mode = MODES.index(pane) if pane in MODES else 0
        path.write_text((readout.gauntlet.SCREENS / f'{NAME}.py').read_text() + SWITCH.format(mode=mode) + readout.LOOP)
    return gui_module(path, background=False)


def stops(k):
    return [BASE * (k ** i - 1) for i in range(STOPS)]


@os_window(name=f'F2 fit: {NAME}', width=int(len(PANES) * (WIDE + GAP) + GAP), height=int(TALL + BAR + GAP), use_cache=False)
def main(width=None, height=None):
    _, Dial.k = draw_float(Dial.k, name='k', left=GAP, top=8.0, width=120.0, start=0.88)
    k = min(1.24, max(0.88, Dial.k))        # the field keeps what was dragged: writing a clamp back runs it twice
    _, Dial.pane = draw_dropdown(Dial.pane, name='pane', choices=('plain',) + MODES, left=GAP + 132, top=8.0, width=140.0)
    shown = PANES[:-1] + (Dial.pane,)
    sizes = [BASE * k ** i for i in range(1, STOPS)]
    imgui.set_cursor_pos((GAP + 290, 14.0))
    imgui.text(f'k {k:.3f}   levels {sizes[0]:.1f} / {sizes[1]:.1f} / {sizes[2]:.1f} pt   panes: ' + '  |  '.join(shown))
    for index, pane in enumerate(shown):
        place = dict(name=f'pane{index}:{pane}', left=GAP + index * (WIDE + GAP), top=BAR, width=WIDE, height=TALL)
        if pane == 'plain':
            guest(pane)(**place)
        else:
            with style(font=[FACE] * STOPS, font_size=stops(k)):
                guest(pane)(**place)


# The window opens when this module's top level returns (app.py): nothing calls `main`.
CHILDREN = readout.counted_children()       # held for the life of the app: letting it go undoes it
CHILDREN.__enter__()
