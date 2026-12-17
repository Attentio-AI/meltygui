"""Feel relative styling: three presets, a second layer and a bypass over the same views.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk, then drag its fields on the left. Every number is an offset
from what the preview views wrote, so the same edit lands differently at each depth.
Turn Layer on to style the styled result once more, and Bypass to see the views as written.

Where the parts are:
- `Compact`, `Glow`, `Dusk`, `Layer`: one `@save(to_code=True)` class per look. A drag writes
  the literal in this file, so each look keeps its edits over switches and relaunches.
  Add a style keyword to a class and its control appears.
- `Playground`: what is not a look (the choices, the sample data), kept in Playground.pkl.
- `stage`: the only place a style is applied. `collection` and `cards` know nothing of it.
"""
from enum import Enum

from meltygui import Source, columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_editor, draw_enum, draw_float, draw_str

# Levers: sizes in logical pixels, the colours the cards are written with.
BAR = 44.0
ROW = 12.0                      # room a card's controls have above and below their text
PAD = 10.0
PANES = (360, None)             # the style column's first width
SIDES = (3, 2)                  # fields to code, the first split of the style column
PANEL = (0.11, 0.13, 0.16, 1.0)
CANVAS = (0.07, 0.08, 0.10, 1.0)
CARD = (0.15, 0.17, 0.21, 1.0)
WELL = (0.20, 0.23, 0.28, 1.0)


@save(to_code=True)
class Compact:
    font_size = -2
    weight = -100
    background = (-0.03, -0.03, -0.03)
    radius = -4
    margin = -2


@save(to_code=True)
class Glow:
    font_size = 1
    weight = 200
    background = (0.16, 0.09, -0.02)
    radius = 10
    margin = 3


@save(to_code=True)
class Dusk:
    font_size = 3
    weight = -200
    background = (0.07, 0.0, 0.14)
    radius = 2
    margin = 6


@save(to_code=True)
class Layer:
    font_size = 2
    weight = 100
    background = (0.0, 0.05, 0.05)
    radius = 4
    margin = 2


compact = Source(Compact)
glow = Source(Glow)
dusk = Source(Dusk)
layer = Source(Layer)


class Preset(Enum):
    COMPACT = 'Compact'
    GLOW = 'Glow'
    DUSK = 'Dusk'


class Tab(Enum):
    COLLECTION = 'Collection'
    CARDS = 'Cards'


LOOKS = {Preset.COMPACT: (Compact, compact), Preset.GLOW: (Glow, glow), Preset.DUSK: (Dusk, dusk)}


@save
class Playground:
    choice = {'preset': Preset.DUSK, 'tab': Tab.COLLECTION, 'layer': False, 'bypass': False}
    panes = []
    sides = []
    shot = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Tint': (0.9, 0.45, 0.2)}
    }
    cards = [
        {'title': 'Key light', 'on': True, 'level': 0.8, 'presses': 0},
        {'title': 'Fill light', 'on': False, 'level': 0.35, 'presses': 0},
        {'title': 'Rim light', 'on': True, 'level': 0.5, 'presses': 0}
    ]


@gui(tint=PANEL)
def toolbar(input_value: dict):
    choice = input_value
    imgui.set_cursor_pos((PAD, PAD - 2.0))
    changed, choice['preset'] = draw_enum(choice['preset'], name='preset', width=None)
    for field in ('layer', 'bypass'):
        imgui.same_line(spacing=18.0)
        imgui.text(field.capitalize())
        imgui.same_line()
        flipped, choice[field] = draw_bool(choice[field], name=field, width=62.0)
        changed = changed or flipped
    return changed, choice


@gui(tint=PANEL, scroll=True)
def inspector(input_value: dict):
    """The active look's fields, and the layer's while it is on."""
    choice = input_value
    preset = choice['preset']
    imgui.dummy(0.0, 2.0)
    imgui.indent(PAD)
    imgui.text(preset.value)
    imgui.unindent(PAD)
    draw_any(LOOKS[preset][1], key=preset.name, height=None)
    if choice['layer']:
        imgui.dummy(0.0, PAD)
        imgui.indent(PAD)
        imgui.text('Layer')
        imgui.unindent(PAD)
        draw_any(layer, name='layer', height=None)


@gui(height=None)
def card(input_value: dict, width=0.0):
    """One light: written with its own colours and corners, which a style offsets."""
    item = input_value
    row = imgui.get_text_line_height() + ROW        # the styled font's line, so a larger font grows the card
    tall = 2.0 * row + 4.0 * PAD
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0.0, 0.0, width, tall, CARD, 8.0)
    ink.add_rect_filled(PAD, row + 2.0 * PAD, width - PAD, tall - PAD, WELL, 6.0)
    imgui.set_cursor_pos((PAD, PAD))
    flipped, item['on'] = draw_bool(item['on'], name='on', width=62.0)
    imgui.same_line()
    pressed, _ = draw_button(f"Flash {item['presses']}", name='flash', width=None)
    if pressed:
        item['presses'] += 1
    imgui.same_line()
    room = imgui.get_content_region_available().x - PAD
    typed, item['title'] = draw_str(item['title'], name='title', width=room)
    imgui.set_cursor_pos((2.0 * PAD, row + 2.5 * PAD))
    dragged, item['level'] = draw_float(item['level'], name='level', width=width - 4.0 * PAD)
    imgui.set_cursor_pos((0.0, tall))
    return typed or flipped or pressed or dragged, item


@gui(scroll=True)
def cards(input_value: list):
    changed = False
    for at, item in enumerate(input_value):
        edited, _ = card(item, key=at)
        changed = changed or edited
        imgui.dummy(0.0, 8.0)
    return changed, input_value


@gui
def collection(input_value: dict):
    return draw_any(input_value, name='shot', expand=3)


@gui(tint=CANVAS)
def stage(input_value: dict, shot: dict, lights: list):
    """Preset, then layer, around whichever tab is open. Bypass applies neither."""
    choice = input_value
    imgui.set_cursor_pos((PAD, PAD))
    changed, choice['tab'] = draw_enum(choice['tab'], name='tab', width=None)
    imgui.dummy(0.0, 4.0)
    look = style()
    over = style()
    if not choice['bypass']:
        look = style(LOOKS[choice['preset']][0])
        if choice['layer']:
            over = style(Layer)
    with look, over:
        if choice['tab'] is Tab.COLLECTION:
            edited, _ = collection(shot, name='collection')
        else:
            edited, _ = cards(lights, name='cards')
    return changed or edited, choice


@os_window(name='Style playground')
def style_playground():
    choice = Playground.choice
    preset = choice['preset']
    with rows(('tools', 'body'), fixed=(BAR, None), padding=0) as frame:
        with frame.cell('tools'):
            toolbar(choice)
        with frame.cell('body'):
            with columns(('style', 'preview'), sizes=Playground.panes or PANES, padding=0) as panes:
                with panes.cell('style'):
                    with rows(('fields', 'code'), key='sides', sizes=Playground.sides or SIDES, padding=0) as sides:
                        with sides.cell('fields'):
                            inspector(choice)
                        with sides.cell('code'):
                            draw_editor(LOOKS[preset][1], key=preset.name, search=f'class {preset.value}:')
                        Playground.sides[:] = sides.sizes()
                with panes.cell('preview'):
                    stage(choice, shot=Playground.shot, lights=Playground.cards)
                Playground.panes[:] = panes.sizes()
