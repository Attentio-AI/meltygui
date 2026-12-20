"""A compact inspector: wrapped value controls beside their labels and a long dropdown in a short window.

    .venv/bin/python examples/compact_inspector.py

Each control wraps (`width=None`) and takes its own size. The palette list is longer than the
window: wheel down it and pick the last one. LABEL is the column the controls start at.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

PALETTES = tuple(f'Palette {i:02}' for i in range(1, 41))
LABEL = 76.0


@save
class Probe:
    name = 'attention.k'
    live = True
    step = 128
    gain = 0.75
    palette = PALETTES[0]


@gui(height=None)
def inspector(input_value: Probe):
    probe = input_value
    changed = False
    for field, view, extra in (('name', draw_str, {}), ('live', draw_bool, {}), ('step', draw_int, {}),
                               ('gain', draw_float, {}), ('palette', draw_dropdown, {'choices': PALETTES})):
        imgui.text(field)
        imgui.same_line(LABEL)
        edited, value = view(getattr(probe, field), key=field, width=None, **extra)
        if edited:
            setattr(probe, field, value)
            changed = True
    return changed, probe


@os_window(name='Compact inspector', width=300, height=200)
def compact_inspector():
    inspector(Probe, left=10.0, top=10.0)

