"""Relative styling playground: three presets, an optional second layer and a bypass.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk. Drag a number in the inspector on the left: each preset is a class
whose fields are relative offsets (font points, weight, RGB added to fills, corner and margin
pixels). Turn on Layer to stack a second style over the preset, Bypass to see the unstyled views,
Compare to see the original and the styled views side by side.
Every preset keeps its own edits across switches and relaunches (`StyleLab.pkl` beside this file).
Add a preset by adding a class to `Presets`; add a preview tab by adding a view to `TABS`.
"""
from meltygui import columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float, style_editor

PANEL = (0.10, 0.12, 0.15, 1.0)
CARD = (0.16, 0.19, 0.24, 1.0)
PICKED = (0.10, 0.20, 0.30)   # background offset of the selected tab and preset button


@save
class Presets:
    # Offsets from whatever each view draws. Zero leaves that property as written.
    class Compact:
        font_size = -3
        weight = 0
        background = (0.0, 0.0, 0.0)
        radius = -4
        margin = -1

    class Glow:
        font_size = 2
        weight = 300
        background = (0.05, 0.25, 0.55)
        radius = 10
        margin = 4

    class Dusk:
        font_size = 1
        weight = -100
        background = (0.18, -0.04, 0.12)
        radius = 3
        margin = 1

    # Stacked on top of the preset when Layer is on: its offsets add to the preset's.
    class Layer:
        font_size = 0
        weight = 0
        background = (0.0, 0.08, 0.0)
        radius = 6
        margin = 0


@save
class StyleLab:
    preset = 'Compact'
    layered = False
    bypass = False
    compare = False
    compare_split = []  # noqa: RUF012 - @save keeps the divider here.
    tab = 'Collection'
    split = []  # noqa: RUF012 - @save keeps the divider here.
    sample = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Tint': (0.2, 0.55, 0.9)},
    }
    cards = {'Render': {'runs': 0, 'quality': 0.75, 'live': True},
             'Export': {'runs': 0, 'quality': 0.4, 'live': False},
             'Share': {'runs': 0, 'quality': 0.9, 'live': True}}


PRESETS = ('Compact', 'Glow', 'Dusk')


FIELDS = ('font_size', 'weight', 'background', 'radius', 'margin')


def fields(preset):
    return tuple(getattr(preset, field) for field in FIELDS)


def switches():
    """Everything the preview depends on, as one value: a change to it redraws the preview."""
    return (StyleLab.preset, StyleLab.tab, StyleLab.layered, StyleLab.bypass, StyleLab.compare,
            fields(getattr(Presets, StyleLab.preset)), fields(Presets.Layer))


def look():
    """The style in force over the preview. Each layer adds its offsets to the one below."""
    if StyleLab.bypass:
        return [style()]
    # A snapshot of the fields, not the live class: a cached child redraws only for a new style value.
    layers = [style(**dict(zip(FIELDS, fields(getattr(Presets, StyleLab.preset)))))]
    if StyleLab.layered:
        layers.append(style(**dict(zip(FIELDS, fields(Presets.Layer)))))
    return layers


@gui(height=None)
def tabs(input_value: str, choices=()):
    """A row of wrapped buttons; the selected one is tinted."""
    changed, value = False, input_value
    for i, choice in enumerate(choices):
        if i:
            imgui.same_line()
        with style(background=PICKED if choice == input_value else (0.0, 0.0, 0.0)):
            pressed, _ = draw_button(choice, key=choice, width=None)
        if pressed and choice != input_value:
            changed, value = True, choice
    return changed, value


@gui(tint=PANEL, scroll=True)
def inspector(input_value: tuple):
    imgui.text('Preset')
    picked, StyleLab.preset = tabs(StyleLab.preset, choices=PRESETS, name='preset')
    imgui.dummy(0.0, 6.0)
    edited, _ = style_editor(getattr(Presets, StyleLab.preset), key=StyleLab.preset)
    imgui.dummy(0.0, 10.0)
    imgui.text('Layer')
    imgui.same_line(80)
    layered, StyleLab.layered = draw_bool(StyleLab.layered, name='layered', width=70)
    if StyleLab.layered:
        layer, _ = style_editor(Presets.Layer, name='layer')
        edited = edited or layer
    imgui.dummy(0.0, 10.0)
    imgui.text('Bypass')
    imgui.same_line(80)
    bypass, StyleLab.bypass = draw_bool(StyleLab.bypass, name='bypass', width=70)
    imgui.dummy(0.0, 10.0)
    imgui.text('Compare')
    imgui.same_line(80)
    compare, StyleLab.compare = draw_bool(StyleLab.compare, name='compare', width=70)
    return picked or edited or layered or bypass or compare, switches()


@gui(tint=CARD, width=1e8, height=None)
def card(input_value: dict, title=''):
    imgui.text(title)
    pressed, _ = draw_button(f'Run {title}', width=None)
    imgui.same_line()
    imgui.text(f'{input_value["runs"]} runs')
    _, input_value['live'] = draw_bool(input_value['live'], width=70)
    imgui.same_line()
    edited, input_value['quality'] = draw_float(input_value['quality'])
    if pressed:
        input_value['runs'] += 1
    return pressed or edited, input_value


@gui(width=1e8, height=None)
def deck(input_value: dict):
    changed = False
    for title, data in input_value.items():
        edited, _ = card(data, key=title, title=title)
        changed = changed or edited
        imgui.dummy(0.0, 8.0)
    return changed, input_value


@gui
def collection(input_value: dict):
    return draw_any(input_value, name='sample', expand=3)


@gui
def both(input_value: dict):
    collection(StyleLab.sample, height=None)
    imgui.dummy(0.0, 10.0)
    deck(StyleLab.cards)


TABS = {'Collection': lambda: collection(StyleLab.sample),
        'Cards': lambda: deck(StyleLab.cards),
        'Both': lambda: both({})}


@gui(scroll=True)
def stage(input_value: tuple, styled=True):
    """The current tab under the style in force, or under none when not styled."""
    layers = look() if styled else []
    for layer in layers:
        layer.push()
    try:
        TABS[StyleLab.tab]()
    finally:
        for layer in reversed(layers):
            layer.pop()


@gui
def body(input_value: tuple):
    if not StyleLab.compare:
        return stage(input_value, styled=not StyleLab.bypass)
    # Compare: the original on the left, the styled views on the right, one divider between them.
    with columns(('original', 'styled'), sizes=StyleLab.compare_split or None, mins=160, padding=4) as halves:
        for key in ('original', 'styled'):
            with halves.cell(key):
                stage(input_value, key=key, styled=key == 'styled')
        StyleLab.compare_split = halves.sizes()
    return False, input_value


@gui(tint=PANEL)
def preview(input_value: tuple):
    with rows(('tabs', 'body'), fixed=(36, None), padding=0) as frame:
        with frame.cell('tabs'):
            _, StyleLab.tab = tabs(StyleLab.tab, choices=tuple(TABS), name='tab')
        with frame.cell('body'):
            body(switches())
    return False, input_value


@os_window
def style_playground():
    with columns(('inspector', 'preview'), sizes=StyleLab.split or (300, 520), mins=220) as panes:
        with panes.cell('inspector'):
            inspector(switches())
        with panes.cell('preview'):
            preview(switches())
        StyleLab.split = panes.sizes()
