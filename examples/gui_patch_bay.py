"""A patch bay: one row per port, the source patched into it and the name it goes by (`draw_alias`).

    .venv/bin/python examples/gui_patch_bay.py

What to try:
- Type in a name: the row hands each keystroke to `Bay`, so the name is kept as it is typed.
- Clear empties a name; type a new one.
- Pick another source in a row's dropdown: the patch change replaces that port's name.
- Repatch moves every cable one source on, and every name follows its new source.

`Bay` is the app's state, kept in `Bay.pkl` beside this file. `bay` is the scrolling list, `port`
one row of it, `patch_bay` the root. Levers below.
"""
from meltygui import gui, os_window, rows, save
from meltygui import imgui
from meltygui.rust import draw_alias, draw_button, draw_dropdown
from meltygui.view.common.value_view import row

SOURCES = ('Mic 1', 'Mic 2', 'Kick', 'Snare', 'Synth L', 'Synth R', 'Return A', 'Return B')
PANES = ('tools', 'ports')      # the root's rows: the toolbar and the list
PAD = 8.0                       # around the toolbar and the list
GAP = 4.0                       # between the rows, and between a row's parts
PORT = 56.0                     # width of a port's label
PATCH = 110.0                   # width of a port's source dropdown
DIM = (0.60, 0.64, 0.70)        # a port's label


@save
class Bay:
    """port -> {'source': the source patched into it, 'name': what people call it}, in order."""
    ports = {f'In {at}': {'source': source, 'name': source} for at, source in enumerate(SOURCES, 1)}


def repatch(ports):
    """Move every cable one source on. A patch change names the port after its new source."""
    for port, cable in ports.items():
        source = SOURCES[(SOURCES.index(cable['source']) + 1) % len(SOURCES)]
        ports[port] = {'source': source, 'name': source}


@gui(listen=())
def port(input_value: dict, label='', width=0.0, height=0.0):
    """One port: its label, its source and its name, edited in the dict it came from."""
    imgui.get_window_draw_list().add_text(0.0, (height - imgui.get_text_line_height()) * 0.5, DIM, label)
    patched, source = draw_dropdown(input_value['source'], name='source', choices=SOURCES, left=PORT, top=0.0,
                                    width=PATCH, height=height)
    if patched:
        input_value['source'] = source
        input_value['name'] = source
    left = PORT + PATCH + GAP
    named, input_value['name'] = draw_alias(input_value['name'], name='alias', left=left, top=0.0,
                                            width=width - left, height=height)
    return patched or named, input_value


@gui(scroll=True, listen=())
def bay(input_value: dict, width=0.0, height=0.0):
    """One `port` row per port, keyed by its name."""
    tall = row()
    changed = False
    for at, name in enumerate(input_value):
        edited, _ = port(input_value[name], key=name, label=name, left=0.0, top=at * (tall + GAP), width=width,
                         height=tall)
        if edited:
            changed = True
    return changed, input_value


@os_window(min_width=360, min_height=160, listen=())
def patch_bay(cache=None):
    with rows(PANES, fixed=(row() + 2.0 * PAD, None), padding=PAD) as frame:
        with frame.cell('tools'):
            moved, _ = draw_button('Repatch', name='repatch', width=None)
            if moved:
                repatch(Bay.ports)
                cache.invalidate(Bay.ports)         # changed in place, outside the views that show it
        with frame.cell('ports'):
            bay(Bay.ports, name='bay')
