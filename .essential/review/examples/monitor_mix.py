"""The speaker keeps its own key when the patch changes."""
from pathlib import Path
import os

home = Path(__file__).resolve().parent.parent / 'speakers'
for part in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
    os.environ['XDG_' + part + '_HOME'] = str(home / part.lower())

from meltygui import columns, gui, imgui, os_window, rows
from meltygui.rust import draw_any, draw_int, draw_tabs


levels = {'Left': 7, 'Right': 7}
channels = tuple(levels)


@gui
def speakers(input_value: dict, crossed=False):
    changed = False
    for index, speaker in enumerate(channels):
        source = channels[1 - index if crossed else index]
        imgui.text(speaker + ' speaker')
        edited, input_value[source] = draw_int(input_value[source], key=speaker)
        changed = changed or edited
    return changed, input_value


@os_window(name='Monitor mix', app_id='melty-proof-monitor', width=820, height=246)
def mixer(sizes: list, patch='Straight', draw_state=None):
    with rows(('patch', 'signals'), fixed=(42, None), padding=0) as frame:
        with frame.cell('patch'):
            _, draw_state.patch = draw_tabs(patch, options=('Straight', 'Crossed'), height=34)
        with frame.cell('signals'), columns(('inputs', 'speakers'), sizes=sizes or None) as pair:
            with pair.cell('inputs'):
                draw_any(levels)
            with pair.cell('speakers'):
                speakers(levels, crossed=draw_state.patch == 'Crossed')
            sizes[:] = pair.sizes()
