"""Hover either side. Middle-click a property or line to jump to its counterpart.

    .venv/bin/python examples/gui_compare_values.py

Keys shows the same controls as Untagged, with field keys supplied by the caller.
Their order is height, width, diameter and area.
"""
import os
from pathlib import Path

home = Path(__file__).resolve().parents[1] / '.essential' / 'compare'
for folder in ('state', 'config', 'data', 'cache'):
    os.environ[f'XDG_{folder.upper()}_HOME'] = str(home / folder)

from meltygui import Source, columns, gui, imgui, os_window, rows
from meltygui.core.rendering.gui_links import overlays, ribbons
from meltygui.model.comparison_model import changes
from meltygui.rust import draw_any, draw_editor, draw_function, draw_int, draw_tabs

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

original, revised = Source(BEFORE, 'original.py'), Source(AFTER, 'revised.py')
versions = original, revised
TABS = ('Changes', 'Properties', 'Dictionary', 'Keys', 'Untagged', 'Function', 'Alignment')


@gui(no_save=('work',))
def revisions(input_value: tuple, sizes: list, work: dict):
    with columns(('old', 'gap', 'new'), fixed=(None, 112, None), mins=(110, 0, 110),
                 sizes=sizes or None, padding=0) as pair:
        with pair.cell('old'):
            draw_editor(input_value[0], name='original', fold_defaults=False)
        with pair.cell('new'):
            draw_editor(input_value[1], name='revised', fold_defaults=False)
        sizes[:] = pair.sizes()


overlays[revisions.__wrapped__] = ribbons
data = dict(width=12, height=12, radius=6)


def identity(x):
    return x


def measure(width=12, height=12, radius=6):
    return 2 * radius, width * height


@gui
def controls(input_value: dict, tagged=True, result=None):
    def show(label, value, key):
        if tagged:
            draw_int(value, key=key, width=104, editable=False)
        else:
            draw_int(value, width=104, editable=False)
        imgui.same_line()
        imgui.text(label)

    if result is None:
        height = input_value['height']
        show('Height', height, 'height')
        show('Width', identity(input_value['width']), 'width')
        result = measure(**input_value)
    show('Diameter', result[0], 'radius')
    show('Area', result[1], ('width', 'height'))


@gui(no_save=('work',))
def alignment(input_value: tuple, work: dict, cache=None):
    owner = cache.current
    runs = changes(work, *input_value, lambda: cache.wake(owner))
    draw_any(runs, expand=2, editable=False)


@os_window(name='Compare values', app_id='melty-compare-values', width=1350, height=854)
def app(page='Changes', split: list = None, draw_state=None):
    with rows(('bar', 'content'), fixed=(38, None), padding=3) as frame:
        with frame.cell('bar'):
            _, page = draw_tabs(page, options=TABS, width=None, height=31)
            draw_state.page = page
        with frame.cell('content'):
            if page == 'Changes':
                revisions(versions)
            else:
                with columns(('left', 'right'), sizes=split or (756, None), padding=12) as panes:
                    with panes.cell('left'):
                        if page in ('Properties', 'Alignment'):
                            draw_editor(revised, fold_defaults=False, editable=page == 'Properties')
                        elif page == 'Function':
                            _, _, call = draw_function(measure, arguments=data, return_extras=True)
                        else:
                            draw_any(data)
                    with panes.cell('right'):
                        if page == 'Properties':
                            draw_any(revised, expand=2)
                        elif page == 'Alignment':
                            alignment(versions)
                        elif page == 'Function':
                            if call.result is not None:
                                controls(data, result=call.result)
                        elif page == 'Dictionary':
                            draw_any(data, editable=False)
                        else:
                            controls(data, tagged=page == 'Keys')
                    draw_state.split = panes.sizes()
