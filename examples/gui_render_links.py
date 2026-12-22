"""Run .venv/bin/python examples/gui_render_links.py.

Hover a path, middle-click it to edit a property in place, or hold Shift over any view.
A hollow dot means the code is out of sight. Middle-click the field to jump there.
"""
import os
from pathlib import Path

# This worktree owns the whole experiment, including the desktop session.
home = Path(__file__).resolve().parents[1] / '.essential'
for kind in ('config', 'data', 'cache', 'state'):
    os.environ[f'XDG_{kind.upper()}_HOME'] = str(home / kind)

from meltygui import Source, columns, os_window, rows
from meltygui.rust import draw_any, draw_editor, draw_tabs

SETTINGS = """class Exposure:
    gain = 0.75
    offset = 0.25
    auto = True


class Bloom:
    radius = 12
    strength = 0.75
    threshold = 1.5
    enabled = True


class Lens:
    aperture = 2.8
    samples = 12
    scatter = 0.25
    focus = 3.5


class Output:
    scale = 1.5
    width = 2048
    height = 1152
    dither = True


class Motion:
    samples = 12
    shutter = 0.5
    blur = True
"""
BEFORE = """from math import cos, sin


class Orbit:
    radius = 12
    speed = 0.25
    phase = 0.0

    def sample(self, t):
        angle = self.speed * t
        x = self.radius * cos(angle)
        y = self.radius * sin(angle)
        return x, y


def trail(orbit, count):
    debug = True
    print(count)
    points = []
    for frame in range(count):
        points.append(orbit.sample(frame))
    return points


def render():
    orbit = Orbit()
    return trail(orbit, 96)
"""
AFTER = (BEFORE.replace('radius = 12', 'radius = 18')
         .replace('speed = 0.25', 'speed = 0.5')
         .replace('    phase', '    tilt = 0.35\n    decay = 0.98\n    phase')
         .replace('speed * t', 'speed * t + self.phase')
         .replace('    debug = True\n    print(count)\n', '')
         .replace('    points = []', '    points = []\n    step = 1 / count')
         .replace('sample(frame)', 'sample(frame * step)')
         .replace('orbit, 96', 'orbit, 128'))

settings = Source(SETTINGS, 'settings.py')
before, after = Source(BEFORE, 'before.py'), Source(AFTER, 'after.py')
shared = {
    'Scene': 'Eclipse',
    'Camera': {'Aperture': 2.8, 'Shutter': 0.5, 'ISO': 200},
    'Lights': 3,
    'Ambient': 0.25,
    'Fog': True,
    'Particles': {'Count': 2048, 'Radius': 12, 'Scatter': 0.25},
    'Bloom': True,
    'Intensity': 0.75,
    'Samples': 12,
    'Resolution': {'Width': 2048, 'Height': 1152},
    'Dither': True,
}
TABS = ('Properties', 'Changes', 'Shared values')


@os_window(name='Render links', app_id='melty-render-links-astra', width=1280, height=800)
def app(split: list, tab='Properties', draw_state=None):
    with rows(('modes', 'workspace'), fixed=(42, None), padding=0) as frame:
        with frame.cell('modes'):
            _, tab = draw_tabs(tab, options=TABS)
            draw_state.tab = tab
        with frame.cell('workspace'):
            with columns(('left', 'right'), sizes=split or None, mins=(180, 180)) as panes:
                with panes.cell('left'):
                    if tab == 'Properties':
                        draw_editor(settings, name='settings')
                    elif tab == 'Changes':
                        draw_editor(before, name='before')
                    else:
                        draw_any(shared, name='expanded', expand=2)
                with panes.cell('right'):
                    if tab == 'Properties':
                        draw_any(settings, name='fields', expand=2)
                    elif tab == 'Changes':
                        draw_editor(after, name='after')
                    else:
                        draw_any(shared, name='compact')
                split[:] = panes.sizes()
