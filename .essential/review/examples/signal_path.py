"""Ordinary MeltyGUI calls with the same number in several places."""
import os
from pathlib import Path

folder = Path(__file__).resolve().parent.parent / 'session'
for kind in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
    os.environ['XDG_' + kind + '_HOME'] = str(folder / kind.lower())

from meltygui import Source, columns, gui, imgui, os_window, rows
from meltygui.rust import draw_any, draw_editor, draw_int, draw_tabs


OLD = """GAIN = 7
DEPTH = 7
BYPASS = False

FILTER = {"mix": 7, "trim": 7}
RATES = [7, 7, 7]


class Room:
    send = 7
    dry = 7
    mute = False


def blend(value, gain=7):
    return value * gain
"""
NEW = OLD.replace('GAIN = 7', 'GAIN = 9').replace('BYPASS = False\n', '').replace(
    '    dry = 7', '    air = 4\n    dry = 7')
draft = Source(OLD, 'studio.py')
original = Source(OLD, 'room.py')
revision = Source(NEW, 'room.py')
settings = {'delay': 7, 'gain': 7, 'reverb': 7, 'unrelated': 14}
modes = ('Code', 'Reverse', 'Mirrors', 'Controls', 'Revisions')


def echo(values):
    return values['reverb']


@gui
def strip(input_value: dict):
    imgui.text('Level')
    first, input_value['gain'] = draw_int(input_value['gain'])
    imgui.text('Time')
    delay = input_value['delay']
    second, input_value['delay'] = draw_int(delay)
    imgui.text('Space')
    third, input_value['reverb'] = draw_int(echo(input_value))
    imgui.text('Sum')
    draw_int(input_value['delay'] + input_value['gain'], editable=False)
    return first or second or third, input_value


@os_window(name='Signal path', app_id='melty-proof-signal-path', width=1080, height=544)
def app(sizes: dict, mode='Code', draw_state=None):
    with rows(('mode', 'preview'), fixed=(40, None), padding=0) as frame:
        with frame.cell('mode'):
            _, draw_state.mode = draw_tabs(mode, options=modes, height=34)
        with frame.cell('preview'):
            which = draw_state.mode
            with columns(('a', 'b'), sizes=sizes.get(which) if sizes else None, key=which) as pane:
                with pane.cell('a'):
                    if which == 'Code':
                        draw_editor(draft)
                    elif which == 'Reverse':
                        draw_any(draft, expand=2)
                    elif which == 'Revisions':
                        draw_editor(original)
                    else:
                        draw_any(settings)
                with pane.cell('b'):
                    if which == 'Code':
                        draw_any(draft, expand=2)
                    elif which == 'Reverse':
                        draw_editor(draft)
                    elif which == 'Revisions':
                        draw_editor(revision)
                    elif which == 'Mirrors':
                        draw_any(settings)
                    else:
                        strip(settings)
                sizes[which] = pane.sizes()
