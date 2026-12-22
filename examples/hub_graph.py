"""Hub's chats as live Python objects: `draw_any(hub)`, and the chat you open as text beside it.

    .venv/bin/python examples/hub_graph.py                 # the real Hub, read only (GET alone)
    .venv/bin/python examples/hub_graph.py sample          # made up chats, offline: something changes every 3 s
    .venv/bin/python examples/hub_graph.py sample still    # the same, changing only on Step

Graph is the comparison: `draw_any(hub)` and nothing else. Open chats, a chat, its messages.
Read is the same graph beside `draw_editor(chat.source)`: press a chat's row and its conversation
is the text on the right, following it as it grows. Before a press it is the newest chat.
Rows keep their place and their open branches through new messages, renames and a restart.
"""
import os
from pathlib import Path
import sys

# Keep the live and sample inspectors' sessions inside this experiment.
if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'hub-graph'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

from meltygui import Hub, columns, os_window, rows
from meltygui.rust import draw_any, draw_button, draw_editor, draw_tabs

SAMPLE = 'sample' in sys.argv[1:]
TABS = ('Graph', 'Read')

if SAMPLE:
    from meltygui.model.hub_sample import Sample
    hub = Hub(Sample(live=0. if 'still' in sys.argv[1:] else 3., delay=.4))
else:
    hub = Hub(cache=False)


@os_window(name='Hub', app_id='hub-graph-sample' if SAMPLE else 'hub-graph', width=1180, height=760)
def main(split: list, tab='Read', chat='', draw_state=None):
    with rows(('bar', 'body'), fixed=(40, None), padding=0) as frame:
        with frame.cell('bar'), columns(('tabs', 'step'), fixed=(None, 70 if SAMPLE else 0), key='bar', padding=0) as bar:
            with bar.cell('tabs'):
                picked, tab = draw_tabs(tab, options=TABS, height=32)
                if picked:
                    draw_state.tab = tab
            with bar.cell('step'):
                if SAMPLE and draw_button('Step', height=32)[0]:
                    hub.link.tick()
        with frame.cell('body'):
            if tab == 'Graph':
                draw_any(hub, name='graph')
                return
            with columns(('graph', 'read'), sizes=split or None, padding=0) as panes:
                with panes.cell('graph'):
                    draw_any(hub, name='beside', expand=2)
                with panes.cell('read'):
                    # The chat last pressed; after a restart the one read before; else the newest.
                    reading = hub.opened or (hub.chats.get(chat) if chat else None) or hub.chats.get(0)
                    if reading is not None:
                        if reading.id != chat:
                            draw_state.chat = reading.id
                        draw_editor(reading.source, editable=False, language='markdown')
                split[:] = panes.sizes()
