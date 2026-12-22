"""Hover either end, middle click to reveal and pin, left click to release.

    .venv/bin/python examples/mapped_views.py

The editors share private, in-memory buffers between tabs. The ordinary
examples/gui_editor_tree.py gets the same field links unchanged.
"""
from meltygui import Source, columns, gui, imgui, os_window, rows
from meltygui.model.comparison_model import Comparison
from meltygui.rust import draw_any, draw_bool, draw_editor, draw_float, draw_int, draw_tabs


CURRENT = '''# Film response
exposure = 1.25
contrast = 1.25
saturation = 0.90
enabled = True


class Shadows:
    lift = 0.13
    color = (0.19, 0.44, 0.84)
    radius = 24


class Highlights:
    lift = 0.13
    color = (1.30, 0.78, 0.34)
    radius = 48
    shoulder = 0.85
    bloom = True


def develop(light):
    if not enabled:
        return light

    gain = light * exposure
    mid = gain ** contrast
    if mid < Shadows.lift:
        return Shadows.lift
    return mid / (1.0 + mid)


class Grain:
    enabled = True
    strength = 0.05
    scale = 2.5
    seed = 42


class Output:
    width = 3840
    height = 2160
    fps = 120
    full_range = True
'''
ORIGINAL = (CURRENT.replace('exposure = 1.25', 'exposure = 0.75')
            .replace('saturation = 0.90', 'saturation = 0.90\nvignette = 0.30\nfeather = 0.6')
            .replace('radius = 24', 'radius = 8')
            .replace('    shoulder = 0.85\n    bloom = True\n', '')
            .replace('    gain = light * exposure', '    gain = light')
            .replace('    if mid < Shadows.lift:\n        return Shadows.lift\n', '')
            .replace('strength = 0.05', 'strength = 0.12'))
before = Source(ORIGINAL, 'original.py')
after = Source(CURRENT, 'grade.py')
changes = Comparison(before, after)
controls = {'master': 1.25, 'left': 1.25, 'right': 1.25, 'mute': False,
            'voice': {'gain': 0.4, 'pitch': 2, 'pan': -0.2},
            'music': {'gain': 0.4, 'pitch': 0, 'pan': 0.2}}
MODES = ('Source', 'Changes', 'Together', 'Controls')


@gui
def toolbar(input_value: str, width=0.):
    pressed, tab = draw_tabs(input_value, options=MODES, width=min(width, 490.), height=33)
    if width > 970 and tab in ('Changes', 'Together'):
        from meltygui.core.rendering.connections import COLORS
        dl = imgui.get_window_draw_list()
        x = (width - 276) / 2
        for kind, label in (('delete', 'Removed'), ('change', 'Edited'), ('add', 'Added')):
            dl.add_circle_filled(x, 16, 4, COLORS[kind])
            dl.add_text(x + 11, 6, (.57, .65, .73), label)
            x += 36 + imgui.calc_text_size(label).x
    if width > 860:
        hint = 'Middle click to follow'
        imgui.get_window_draw_list().add_text(width - imgui.calc_text_size(hint).x - 12, 6,
                                              (.42, .53, .62), hint)
    return pressed, tab


@gui
def mixer(input_value: dict):
    imgui.text('Master')
    master, input_value['master'] = draw_float(input_value['master'])
    imgui.text('Mute')
    mute, input_value['mute'] = draw_bool(input_value['mute'])
    imgui.text('Left channel')
    left, input_value['left'] = draw_float(input_value['left'])
    imgui.text('Right channel')
    right, input_value['right'] = draw_float(input_value['right'])
    imgui.text('Music gain')
    music, input_value['music']['gain'] = draw_float(input_value['music']['gain'])
    imgui.text('Music pitch')
    pitch, input_value['music']['pitch'] = draw_int(input_value['music']['pitch'])
    imgui.text('Voice gain')
    voice, input_value['voice']['gain'] = draw_float(input_value['voice']['gain'])
    return master or mute or left or right or music or pitch or voice, input_value


@os_window(name='Mapped views', app_id='meltygui-mapped-views', width=1370, height=830)
def app(tab: str, split: dict, draw_state=None, cache=None):
    with rows(('mode', 'views'), fixed=(46, None), padding=0) as frame:
        with frame.cell('mode'):
            _, mode = toolbar(tab or MODES[0], left=5, top=5)
            draw_state.tab = mode
        with frame.cell('views'):
            if mode == 'Controls':
                saved = split.get(mode, ())
                with columns(('direct', 'mix', 'copy'), key=mode, padding=10,
                             sizes=saved if len(saved) == 3 else None) as panes:
                    with panes.cell('direct'):
                        mixer(controls)
                    with panes.cell('mix'):
                        draw_any(controls, name='mix', expand=2)
                    with panes.cell('copy'):
                        draw_any(controls, name='copy', expand=1)
                    split[mode] = panes.sizes()
            else:
                diff = mode != 'Source'
                fields = mode != 'Changes'
                names = (('old', 'gutter') if diff else ()) + ('new',) + (('fields',) if fields else ())
                fixed = tuple(114 if key == 'gutter' else None for key in names)
                with columns(names, key=mode, fixed=fixed, sizes=split.get(mode)) as panes:
                    if diff:
                        cache.locations.compare(cache, changes)
                        with panes.cell('old'):
                            draw_editor(before, name='old')
                    with panes.cell('new'):
                        draw_editor(after, name='new')
                    if fields:
                        with panes.cell('fields'):
                            draw_any(after, name='fields', expand=2)
                    split[mode] = panes.sizes()
