"""Follow a value, a change, or the same color in two views.

    .venv/bin/python examples/gui_follow_values.py

Hover either end, middle-click to pin or reveal, middle-drag to pair two views.
Middle-drag a change across to apply it, Ctrl+Z to undo.
"""
import os
from pathlib import Path

root = Path(__file__).resolve().parents[1] / '.essential' / 'follow'
for area in ('config', 'state', 'data', 'cache'):
    (root / area).mkdir(parents=True, exist_ok=True)
    os.environ[f'XDG_{area.upper()}_HOME'] = str(root / area)

from meltygui import Source, columns, gui, os_window, rows
from meltygui.rust import draw_any, draw_color_picker, draw_editor, draw_tabs


scene = Source("""class Dawn:
    sky = (0.17, 0.53, 0.96)
    light = 0.65
    haze = 0.25
    wind = 12
    rain = False


class Dusk:
    sky = (1.0, 0.46, 0.23)
    light = 0.25
    haze = 0.25
    wind = 4
    rain = True


class Night:
    sky = (0.18, 0.12, 0.49)
    light = 0.08
    haze = 0.25
    wind = 12
    rain = False


class Storm:
    sky = (0.22, 0.31, 0.45)
    light = 0.25
    haze = 0.72
    wind = 30
    rain = True
""", 'sky.py')

before = """from math import sin, tau


class Tide:
    period = 12.4
    height = 1.5
    phase = 0.0
    offset = 0.25
    speed = 1.0

    def sample(self, time):
        t = time * self.speed
        angle = tau * t / self.period
        wave = sin(angle + self.phase)
        return self.height * wave + self.offset

    def average(self, start, count):
        total = 0
        for step in range(count):
            total += self.sample(start + step)
        return total / count

    def trace(self, start, count):
        return [
            self.sample(start + step)
            for step in range(count)
        ]
"""
after = before.replace('12.4', '12.42').replace('1.5', '2.1').replace('    speed = 1.0\n', '').replace(
    '        t = time * self.speed\n        angle = tau * t', '        angle = tau * time').replace(
    '        total = 0','        if not count:\n            return 0.0\n        total = 0').replace(
    'start + step)', 'start + step / 2)')
old, new = Source(before, 'before.py'), Source(after, 'after.py')
palette = {'Dawn': (.17, .53, .96), 'Dusk': (1., .46, .23), 'Night': (.18, .12, .49)}
modes = ('Properties', 'Changes', 'Palette')


@gui
def pickers(input_value: dict):
    changed = False
    with rows(tuple(reversed(input_value)), padding=4) as colors:
        for name in input_value:
            with colors.cell(name):
                edited, input_value[name] = draw_color_picker(input_value[name], key=name)
                changed |= edited
    return changed, input_value

@os_window(name='Follow', app_id='melty-follow', width=1370, height=808)
def app(tab='Properties', split: list = None, draw_state=None):
    with rows(('tools', 'body'), fixed=(42, None), padding=0) as outer:
        with outer.cell('tools'):
            _, tab = draw_tabs(tab, options=modes, width=None, height=36)
            draw_state.tab = tab
        with outer.cell('body'):
            with columns(('left', 'right'), sizes=split or None, padding=6) as pair:
                with pair.cell('left'):
                    if tab == 'Properties':
                        draw_editor(scene, name='scene')
                    elif tab == 'Changes':
                        draw_editor(old, name='old')
                    else:
                        draw_any(palette, name='swatches')
                with pair.cell('right'):
                    if tab == 'Properties':
                        draw_any(scene, name='fields', expand=2)
                    elif tab == 'Changes':
                        draw_editor(new, name='new')
                    else:
                        pickers(palette)
                sizes = pair.sizes()
                if sizes != split:
                    draw_state.split = sizes
