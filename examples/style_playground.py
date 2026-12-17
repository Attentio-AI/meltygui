"""Relative styling: three presets, an optional layer on top, and a bypass to compare.

    .venv/bin/python examples/style_playground.py

Pick a preset, drag its fields in the inspector and watch the preview tabs. Each preset is its
own `@save(to_code=True)` class, so a drag writes the literal below and survives a switch or a
relaunch. Every number is an offset from what the views wrote; `Layer` adds on top of the preset.
Add a style field (`outline`, `font`, `level`) to a class and its control appears.
"""
from contextlib import nullcontext
from enum import Enum

from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_enum, draw_float


@save(to_code=True)
class Compact:
    font_size = -2
    weight = 0
    background = (0.0, 0.0, 0.0)
    radius = -4
    margin = (0, 0, 0, 0)


@save(to_code=True)
class Glow:
    font_size = 2
    weight = 200
    background = (0.05, 0.25, 0.45)
    radius = 10
    margin = (4, 3, 4, 3)


@save(to_code=True)
class Dusk:
    font_size = 0
    weight = -100
    background = (0.12, 0.02, 0.18)
    radius = 4
    margin = (2, 2, 2, 2)


@save(to_code=True)
class Layer:
    """Stacked on any preset. A list is one stop per nesting level, so deeper boxes step further."""
    font_size = [2, 0, -2]
    background = (0.2, 0.0, -0.1)
    radius = [0, 4, 8]


class Preset(Enum):
    COMPACT = Compact
    GLOW = Glow
    DUSK = Dusk


class Tab(Enum):
    COLLECTION = 'collection'
    CARDS = 'cards'


SOURCES = {preset: Source(preset.value) for preset in Preset}    # one Source each, made once
layer = Source(Layer)


@save
class Playground:
    preset = Preset.DUSK
    tab = Tab.COLLECTION
    layered = False
    bypass = False
    scene = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Tint': (1.4, 0.9, 0.6)},
    }
    cards = {'Render': [0, 0.5, True], 'Export': [0, 0.25, False], 'Share': [0, 1.0, True]}


CARD = (0.13, 0.15, 0.19, 1.0)    # a card's surface, before any style


@gui(height=None, tint=CARD)
def card(input_value: list, title=''):
    """One card: a counter button, a slider and a switch. Edits `input_value` in place."""
    imgui.text(title)
    pressed, _ = draw_button(f'Run {input_value[0]}', name='run', width=96)
    imgui.same_line()
    slid, input_value[1] = draw_float(input_value[1], name='amount')
    switched, input_value[2] = draw_bool(input_value[2], name='on')
    if pressed:
        input_value[0] += 1
    return pressed or slid or switched, input_value


@gui
def inspector(input_value: Preset, layered=False, bypass=False):
    """The switches and the chosen preset's fields. Returns the switches for the root to keep."""
    picked, preset = draw_enum(input_value, name='preset')
    flipped, layered = draw_bool(layered, name='layered', width=64)
    imgui.same_line()
    imgui.text('Layer on top')
    toggled, bypass = draw_bool(bypass, name='bypass', width=64)
    imgui.same_line()
    imgui.text('Bypass styling')
    draw_any(SOURCES[preset], key=preset.name, height=None)
    if layered:
        imgui.text('Layer')
        draw_any(layer, name='layer', height=None)
    return picked or flipped or toggled, (preset, layered, bypass)


@gui
def preview(input_value: Tab, preset=Preset.DUSK, layered=False, bypass=False):
    """The tabs, drawn under the preset and the layer unless bypassed."""
    changed, tab = draw_enum(input_value, name='tab')
    outer = nullcontext() if bypass else style(preset.value)
    inner = style(Layer) if layered and not bypass else nullcontext()
    with outer, inner:
        if tab is Tab.COLLECTION:
            draw_any(Playground.scene, name='scene', expand=3)
        else:
            for title, values in Playground.cards.items():
                card(values, title=title, key=title)
    return changed, tab


@os_window
def style_playground():
    with columns(('Inspector', 'Preview'), mins=220) as panes:
        with panes.cell('Inspector'):
            changed, switches = inspector(Playground.preset, Playground.layered, Playground.bypass)
            if changed:
                Playground.preset, Playground.layered, Playground.bypass = switches
        with panes.cell('Preview'):
            changed, tab = preview(Playground.tab, Playground.preset, Playground.layered, Playground.bypass)
            if changed:
                Playground.tab = tab

