"""Hover either side. Hold Shift for all visible links.

Shared and Copy start pixel-identical. Edit one and compare.
Blind and Declared run the same functions. Swap routes while inputs are equal.
In Revisions, switch which identical line was deleted. The texts never change.
"""
from difflib import SequenceMatcher

from meltygui import Source, columns, gui, imgui, os_window, rows
from meltygui.core.rendering.relations import Ribbon
from meltygui.rust import draw_any, draw_button, draw_editor, draw_tabs
from meltygui.state.editor_state import EditorState


TABS = ('Fields', 'Shared', 'Copy', 'Blind', 'Declared', 'Revisions')
VALUES = {'east': 7, 'west': 7}
COPY = VALUES.copy()
CODE = Source('''east = 7
west = 7

class Lens:
    east = 7
    west = 7
    tint = (0.2, 0.4, 0.9)

    def aperture(self, radius=7):
        return radius * 2

''' + ''.join(f'channel_{n} = 7\n' for n in range(40)), 'fields.py')


def route(data, reverse):
    a, b = data['east'], data['west']
    return (b, a) if reverse else (a, b)


@gui(listen=())
def readout(input_value: int, label='', owner=None, keys=(), width=0., height=0., cache=None):
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(0, 0, width, height, (.08, .12, .17), 5.)
    dl.add_text(12, 9, (.65, .77, .88), label)
    dl.add_text(width - 78, 9, (.3, .9, 1.1), str(input_value))
    cache.relate(owner, lambda paths: {path: None for path in paths if path[0] in keys})


@gui
def outputs(input_value: dict, reverse=False, declared=False):
    first, second = route(input_value, reverse)
    a, b = ('west', 'east') if reverse else ('east', 'west')
    for label, value, origins in (
        ('First', first, (a,)),
        ('Second', second, (b,)),
        ('Double first', first * 2, (a,)),
        ('Sum', first + second, (a, b)),
    ):
        readout(value, label=label, key=label, height=38,
                owner=input_value if declared else None, keys=origins if declared else ())


BEFORE = '''def mix(signal, gain=0.4):
    signal = signal[1:]
    signal = signal[1:]
    peak = max(signal)
    gain *= 0.8
    return gain * peak
'''
AFTER = '''def mix(signal, gain=0.4):
    signal = signal[1:]
    peak = max(signal)
    gain *= 0.5
    return gain * peak

def trim(signal):
    return signal[:1024]
'''
VERSIONS = Source(BEFORE, 'before.py'), Source(AFTER, 'after.py')
COLORS = {'insert': (.15, 1., .5), 'delete': (1., .24, .18), 'replace': (.3, .6, 1.2)}


def diff(before, after, direction):
    a, b = before.splitlines(), after.splitlines()
    for tag, i, j, k, l in SequenceMatcher(None, a[::direction], b[::direction]).get_opcodes():
        if tag == 'equal':
            continue
        if direction < 0:
            i, j, k, l = len(a) - j, len(a) - i, len(b) - l, len(b) - k
        yield Ribbon((i, j), (k, l), COLORS[tag])


CHANGES, ALTERNATE = (tuple(diff(BEFORE, AFTER, step)) for step in (1, -1))


@gui
def revision(input_value: Source, state: EditorState = None, side=0, changes=(), width=0., cache=None):
    draw_editor(input_value, state=state, editable=False, fold_defaults=False)

    def boxes(_):
        pane = state.pane
        result = {}
        for change in changes:
            start, end = change[side]
            y = pane.y(start + 1)
            if y is None or pane.line(pane.row(start + 1)) != start + 1:
                continue
            bottom = y + 2 if start == end else pane.y(end) + pane.line_height
            result[change] = 0., y, width, bottom
        return result
    cache.relate(changes, boxes)


@os_window(name='Field witnesses', app_id='meltygui-field-witnesses', width=1120, height=620)
def witnesses(settings: dict):
    tab = settings.get('tab', TABS[0])
    with rows(('tools', 'content'), fixed=(44, None), padding=0) as frame:
        with frame.cell('tools'), columns(('mode', 'action'), key='bar', fixed=(None, 220)) as bar:
            with bar.cell('mode'):
                _, tab = draw_tabs(tab, options=TABS, height=32)
                settings['tab'] = tab
            with bar.cell('action'):
                if tab in ('Blind', 'Declared', 'Revisions'):
                    option = 'history' if tab == 'Revisions' else 'reverse'
                    label = 'Swap deletion' if tab == 'Revisions' else 'Swap routes'
                    if draw_button(label, height=32)[0]:
                        settings[option] = not settings.get(option)
        with frame.cell('content'), columns(('left', 'right'), key='panes', padding=12) as panes:
            changes = ALTERNATE if settings.get('history') else CHANGES
            with panes.cell('left'):
                if tab == 'Fields':
                    draw_editor(CODE)
                elif tab == 'Revisions':
                    revision(VERSIONS[0], side=0, changes=changes)
                else:
                    draw_any(VALUES, name='inputs')
            with panes.cell('right'):
                if tab == 'Fields':
                    draw_any(CODE, name='tree', expand=2)
                elif tab == 'Revisions':
                    revision(VERSIONS[1], side=1, changes=changes)
                elif tab in ('Shared', 'Copy'):
                    draw_any(VALUES if tab == 'Shared' else COPY, name='other')
                else:
                    outputs(VALUES, declared=tab == 'Declared', reverse=settings.get('reverse', False))
