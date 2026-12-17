"""Relative styling playground: three presets, an optional second layer and a bypass.

    .venv/bin/python examples/style_playground.py

Each preset is its own @save(to_code=True) class: a drag in the inspector writes
the literal below, so every preset keeps its edits across switches and relaunches.
Add a field to a preset class to add its control. PRESETS orders the switcher.
"""
from meltygui import Source, columns, gui, rows, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float, draw_str


@save(to_code=True)
class Compact:
    font_size = -2
    weight = 0
    background = (0.0, 0.0, 0.0)
    radius = -4
    margin = -2


@save(to_code=True)
class Glow:
    font_size = 2
    weight = 200
    background = (0.05, 0.35, 0.55)
    radius = 32
    margin = 4


@save(to_code=True)
class Dusk:
    font_size = 0
    weight = -100
    background = (0.12, 0.04, 0.18)
    radius = 2
    margin = 2


# The second layer adds on top of whichever preset is active.
@save(to_code=True)
class Layer:
    font_size = 1
    weight = 100
    background = (-0.03, 0.06, 0.0)
    radius = 3
    margin = 1


PRESETS = {'Compact': Compact, 'Glow': Glow, 'Dusk': Dusk}
SOURCES = {name: Source(preset) for name, preset in PRESETS.items()}
layer = Source(Layer)
TABS = ('Collection', 'Cards')
ACTIVE = (0.03, 0.27, 0.30)


@save
class StylePlayground:
    preset = 'Glow'
    tab = 'Collection'
    layered = False
    bypass = False
    sizes = []
    shot = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Notes': ['warm', 'soft']},
    }
    cards = {'Gain': 0.5, 'Muted': False, 'Label': 'Lead', 'Presses': 0}


@gui(height=None)
def switcher(input_value: str, choices=()):
    picked = input_value
    for index, name in enumerate(choices):
        if index:
            imgui.same_line()
        with style(background=ACTIVE) if name == input_value else style():
            pressed, _ = draw_button(name, key=name, width=None)
        if pressed:
            picked = name
    return picked != input_value, picked


@gui(height=None)
def cards(input_value: dict):
    data = input_value
    changed = False
    for title in ('Gain', 'Muted', 'Label'):
        with style(background=(0.04, 0.04, 0.04)):
            imgui.text(title)
            value = data[title]
            edit = {float: draw_float, bool: draw_bool, str: draw_str}[type(value)]
            moved, data[title] = edit(value, key=title, width=1e8)
            changed = changed or moved
        imgui.dummy(0.0, 6.0)
    pressed, _ = draw_button(f"Pressed {data['Presses']} times", width=None)
    if pressed:
        data['Presses'] += 1
    return changed or pressed, data


@gui(scroll=True)
def preview(input_value: dict):
    if StylePlayground.tab == 'Collection':
        return draw_any(input_value['shot'], name='shot', expand=3)
    return cards(input_value['cards'])


def styled(state):
    # Bypass shows the views as written; the layer stacks inside the preset.
    if state.bypass:
        return preview({'shot': state.shot, 'cards': state.cards})
    with style(PRESETS[state.preset]), style(Layer) if state.layered else style():
        return preview({'shot': state.shot, 'cards': state.cards})


@gui(height=None)
def toggles(input_value: dict):
    # Lit buttons are on. Click to flip.
    flags = input_value
    changed = False
    for index, name in enumerate(flags):
        if index:
            imgui.same_line()
        with style(background=ACTIVE) if flags[name] else style():
            pressed, _ = draw_button(name, key=name, width=None)
        if pressed:
            flags[name] = not flags[name]
            changed = True
    return changed, flags


@gui
def inspector(input_value: tuple):
    preset, layered = input_value
    draw_any(SOURCES[preset], key=preset, height=None)
    if layered:
        imgui.dummy(0.0, 8.0)
        imgui.text('Second layer')
        draw_any(layer, key='layer', height=None)


@os_window
def style_playground():
    state = StylePlayground
    with columns(('inspector', 'preview'), sizes=state.sizes or None, padding=8) as panes:
        with panes.cell('inspector'):
            with rows(('bar', 'fields'), fixed=(76, None), padding=0, key='left') as split:
                with split.cell('bar'):
                    changed, picked = bar({'preset': state.preset,
                                           'flags': {'Second layer': state.layered, 'Bypass': state.bypass}})
                    if changed:
                        state.preset = picked['preset']
                        state.layered, state.bypass = picked['flags'].values()
                with split.cell('fields'):
                    inspector((state.preset, state.layered))
        with panes.cell('preview'):
            with rows(('tabs', 'body'), fixed=(40, None), padding=0, key='right') as split:
                with split.cell('tabs'):
                    _, state.tab = switcher(state.tab, choices=TABS, key='tabs')
                with split.cell('body'):
                    styled(state)
        state.sizes = panes.sizes()


@gui
def bar(input_value: dict):
    # Preset switcher above the layer and bypass toggles. Returns the edited choices.
    choices = input_value
    picked, choices['preset'] = switcher(choices['preset'], choices=tuple(PRESETS), key='presets')
    imgui.dummy(0.0, 6.0)
    flipped, _ = toggles(choices['flags'], key='flags')
    return picked or flipped, choices
