"""Shared row spacing across live views.

Run .venv/bin/python examples/shared_rows.py. Hover a field, drag its
value, open a branch, scroll either pane. Middle-click a row to bring
its partner over, even inside a fold (amber). F6 switches between
compact and aligned spacing. Drag a Revision
title to offset one file, or right-drag in either file to resize it.
"""
import os
from pathlib import Path

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1] / '.essential' / 'shared-rows'
    for name in ('STATE', 'DATA', 'CACHE', 'CONFIG'):
        os.environ[f'XDG_{name}_HOME'] = str(root / name.lower())

from meltygui import Source, columns, os_window, rows
from meltygui.rust import draw_any, draw_color_picker, draw_editor, draw_tabs


SCENE = '''# Light studies / Blue hour

class Sky:
    exposure = 1.25
    haze = 0.18
    zenith = (0.12, 0.30, 0.85)
    horizon = (1.40, 0.56, 0.32)
    visible = True


class Water:
    exposure = 1.25
    haze = 0.18
    depth = 24
    ripples = 7
    tint = (0.04, 0.56, 0.77)


class Beacon:
    visible = True
    beam = (2.1, 0.85, 0.40)
    intensity = 8
    range = 24
    pulse = 1.25


class Camera:
    exposure = 1.25
    tilt = 7
    focus = 24
    tracking = False


class Output:
    samples = 64
    denoise = True
    width = 3840
    height = 2160
'''

DUSK = SCENE.replace('Blue hour', 'Last light').replace(
    'haze = 0.18\n    zenith = (0.12, 0.30, 0.85)',
    'haze = 0.26\n    zenith = (0.32, 0.21, 0.61)').replace(
    '    visible = True\n\n\nclass Water', '    visible = True\n    stars = 52\n    moon = 0.4\n\n\nclass Water').replace(
    '    ripples = 7\n', '').replace('intensity = 8', 'intensity = 12').replace(
    '    pulse = 1.25\n', '    pulse = 1.25\n    flare = 0.35\n')

TABS = ('Properties', 'Revision', 'Palette')
scene = Source(SCENE, 'studio.py')
old = Source(SCENE, 'light.py')
new = Source(DUSK, 'light.py')
palette = {
    'Sky': {'exposure': 1.25, 'haze': 0.18},
    'zenith': (0.12, 0.30, 0.85),
    'horizon': (1.40, 0.56, 0.32),
    'Water': {'depth': 24, 'ripples': 7},
    'tint': (0.04, 0.56, 0.77),
    'Beacon': {'intensity': 8, 'pulse': 1.25},
    'beam': (2.1, 0.85, 0.40),
}


@os_window(name='Shared rows', app_id='meltygui-shared-rows', width=1410, height=880)
def app(split: list, tab='Properties', draw_state=None, width=0., height=0., cache=None):
    with rows(('tools', 'body'), fixed=(44, None), padding=0) as frame:
        with frame.cell('tools'):
            _, draw_state.tab = draw_tabs(tab, options=TABS, height=38)
        with frame.cell('body'):
            if tab == 'Properties':
                with columns(('text', 'tree'), sizes=split or (795, None), mins=(190, 195)) as panes:
                    with panes.cell('text'):
                        draw_editor(scene)
                    with panes.cell('tree'):
                        draw_any(scene, expand=2)
                    split[:] = panes.sizes()
            elif tab == 'Revision':
                size = width * .44
                for name, source, left in [('Before', old, 12), ('After', new, width - size - 12)]:
                    draw_editor(source, name=name, melty_window=True, movable=True, resizable=True,
                                initial=dict(left=left, top=54, width=size, height=height - 120))
            else:
                with columns(('folded', 'open', 'color'), key='palette') as panes:
                    with panes.cell('folded'):
                        draw_any(palette, name='compact')
                    with panes.cell('open'):
                        draw_any(palette, name='expanded', expand=2)
                    with panes.cell('color'):
                        changed, palette['zenith'] = draw_color_picker(palette['zenith'], height=None)
                        if changed:
                            cache.invalidate(palette)
