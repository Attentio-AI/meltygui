"""Two revisions and their comparison as Python data.

    .venv/bin/python examples/gui_compare_values.py

Hover a line in either editor. Middle-click it or a property to reveal
the other end. The alignment tab inspects the same matches as the ribbons.
"""
import os
from pathlib import Path

home = Path(__file__).resolve().parents[1] / '.essential' / 'compare'
for folder in ('state', 'config', 'data', 'cache'):
    os.environ[f'XDG_{folder.upper()}_HOME'] = str(home / folder)

from meltygui import Source, columns, gui, os_window, rows
from meltygui.model.comparison_model import Comparison, Difference, Match
from meltygui.rust import draw_any, draw_editor, draw_function, draw_tabs, is_default_for

BEFORE = """from math import cos, sin, tau


class Orbit:
    radius = 180
    speed = 1.0
    center = (640, 360)
    tilt = 0.25
    offset = 0.25
    steps = 24


class Light:
    sky = (0.12, 0.28, 0.55)
    sun = (1.2, 0.85, 0.30)
    intensity = 1.0
    bloom = True
    debug = True
    trace = False


def position(t):
    phase = tau * t * Orbit.speed
    x = Orbit.radius * cos(phase)
    y = Orbit.radius * sin(phase)
    return x, y


def sample(count=24):
    for frame in range(count):
        t = frame / count
        yield position(t)


def luminance(t):
    return Light.intensity * (1 + cos(tau * t))


def render(frames=48):
    for frame in range(frames):
        t = frame / frames
        yield position(t), luminance(t)
"""
AFTER = (BEFORE.replace('radius = 180', 'radius = 240')
         .replace('steps = 24', 'steps = 24\n    drift = 0.06\n    clockwise = True')
         .replace('1.2, 0.85, 0.30', '1.5, 0.62, 0.24')
         .replace('    debug = True\n    trace = False\n', '')
         .replace('    phase = tau * t * Orbit.speed', '    angle = t * Orbit.speed + Orbit.offset\n    phase = tau * angle')
         .replace('return x, y', 'return x, y * Orbit.tilt')
         .replace('frames=48', 'frames=120'))

diff = Difference(Source(BEFORE, 'original.py'), Source(AFTER, 'revised.py'))
TABS = ('Changes', 'Properties', 'Alignment', 'Function')


@is_default_for(Difference)
@gui
def revisions(input_value: Difference, sizes: list):
    with columns(('old', 'gap', 'new'), fixed=(None, 112, None), mins=(110, 0, 110),
                 sizes=sizes or None, padding=0) as pair:
        with pair.cell('old'):
            draw_editor(input_value.left, name='original', fold_defaults=False)
        with pair.cell('new'):
            draw_editor(input_value.right, name='revised', fold_defaults=False)
        sizes[:] = pair.sizes()


def expose(brightness=1.0, red=0.8, green=0.4, blue=0.2, boost=1.25):
    return {'red light': red * brightness, 'green light': green * brightness, 'blue light': blue * brightness,
            'gain percent': 100. * boost}


inputs = {}
outputs = expose()
signals = Comparison(inputs, outputs, (
    Match(('red',), ('red light',)), Match(('green',), ('green light',)), Match(('blue',), ('blue light',)),
    Match(('boost',), ('gain percent',)), Match(('brightness',), ('red light',)),
    Match(('brightness',), ('green light',)), Match(('brightness',), ('blue light',)),
))


@gui
def form(input_value: Comparison, cache=None):
    with columns(('inputs', 'outputs'), padding=12) as panes:
        with panes.cell('inputs'):
            ran, _, state = draw_function(expose, arguments=input_value.left, return_extras=True)
            if ran:
                input_value.right.update(state.result)
                cache.invalidate(input_value.right)
        with panes.cell('outputs'):
            draw_any(input_value.right, editable=False)


index = Comparison(diff.right, ())


@gui
def alignment(input_value: Comparison):
    with columns(('text', 'gap', 'runs'), fixed=(None, 112, None), padding=0) as panes:
        with panes.cell('text'):
            draw_editor(input_value.left, editable=False, fold_defaults=False)
        with panes.cell('runs'):
            draw_any(input_value.right, expand=2, editable=False)


def inspect(matches):
    if index.right is not matches:
        index.right = matches
        index.matches = tuple(Match(run.right, (i, 'right')) for i, run in enumerate(matches)) + tuple(
            Match(part.right, (i, 'parts', j, 'right'))
            for i, run in enumerate(matches) for j, part in enumerate(run.parts))
    alignment(index)


@os_window(name='Compare values', app_id='melty-compare-values', width=1350, height=854)
def app(page='Changes', split: list = None, cache=None, draw_state=None):
    with rows(('bar', 'content'), fixed=(38, None), padding=3) as frame:
        with frame.cell('bar'):
            _, page = draw_tabs(page, options=TABS, width=None, height=31)
            draw_state.page = page
        with frame.cell('content'):
            if page == 'Changes':
                draw_any(diff)
            elif page == 'Properties':
                with columns(('code', 'settings'), sizes=split or (756, None), padding=0) as panes:
                    with panes.cell('code'):
                        draw_editor(diff.right, name='source', fold_defaults=False)
                    with panes.cell('settings'):
                        draw_any(diff.right, expand=2)
                    draw_state.split = panes.sizes()
            elif page == 'Alignment':
                owner = cache.current
                inspect(diff.read(lambda: cache.wake(owner)))
            else:
                form(signals)
