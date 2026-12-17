"""Feel relative styling: three presets, a second layer and the original, on the same views.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk and drag its numbers. Each is an offset from what the views wrote, so
the preview keeps its own differences while it moves. Layer puts a second style on top of the
preset, Bypass draws the views as written, Beside keeps the original next to the styled one.
Every preset keeps its own edits, also over a relaunch (style_playground.pkl beside this file).
Reset returns one look to the values below.

To add a preset, write another class in `Playground` and name it in PRESETS. A field is any
keyword of `style(...)`: a number or tuple here is one the inspector can drag.
"""
from meltygui import columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float, style_editor

# Levers: sizes in logical pixels, colours as written (the styles offset them).
PAD = 10.0
GAP = 8.0
LABEL = 76.0                        # where a control starts after its label
BAR = 44.0                          # the row of preview tabs, its padding included
ROOM = 230.0                        # width of a card's controls
ROUND = 8.0                         # a card's corners
CANVAS = (0.075, 0.105, 0.135, 1.0)
FACE = (0.13, 0.17, 0.22, 1.0)      # a card
TEXT = (0.92, 0.94, 0.96, 1.0)
PICKED = (0.0, 0.16, 0.22)          # what the chosen tab adds to a button
TABS = ('Collection', 'Cards')


class Playground:
    preset = 'Compact'
    tab = TABS[0]
    layer = False
    bypass = False
    beside = False                  # the original next to the styled scene
    split = [300, 620]
    pair = []
    collection = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Tint': (0.2, 0.55, 0.9), 'Curve': {'Lift': 0.02, 'Gain': 1.1}},
        'Takes': 3
    }
    cards = {
        'Render': {'Enabled': True, 'Quality': 0.75, 'Runs': 0},
        'Denoise': {'Enabled': False, 'Quality': 0.4, 'Runs': 0},
        'Export': {'Enabled': True, 'Quality': 1.0, 'Runs': 0}
    }

    class Compact:
        font_size = -3
        weight = -100
        background = (-0.02, -0.02, -0.02)
        radius = -3
        margin = -1

    class Glow:
        font_size = 2
        weight = 300
        background = (0.3, 0.14, -0.02)
        radius = 10
        margin = 4

    class Dusk:
        font_size = 0
        weight = -200
        background = (0.07, -0.03, 0.2)
        radius = 3
        margin = 1

    class Layer:
        font_size = 3
        weight = 0
        background = (-0.04, 0.1, 0.06)
        radius = 6
        margin = 3


PRESETS = {'Compact': Playground.Compact, 'Glow': Playground.Glow, 'Dusk': Playground.Dusk}
# Read before `save` puts the kept edits on the classes: what Reset returns to.
WRITTEN = {look: {name: value for name, value in vars(look).items() if name[0] != '_'}
           for look in (*PRESETS.values(), Playground.Layer)}
save('style_playground.pkl')(Playground)

PLAIN = style()
LOOKS = {name: style(look) for name, look in PRESETS.items()}
LAYER = style(Playground.Layer)


@gui(height=None)
def tabs(input_value: str, choices=()):
    """A row of buttons, the chosen one lifted by a style of its own."""
    value = input_value
    for at, choice in enumerate(choices):
        if at:
            imgui.same_line()
        with style(background=PICKED) if choice == input_value else PLAIN:
            pressed, _ = draw_button(choice, key=choice, width=None)
        if pressed:
            value = choice
    return value != input_value, value


@gui(width=None, height=None)
def card(input_value: dict, title=''):
    """A switch, a number and a counter on a face as large as they end up."""
    ink = imgui.get_window_draw_list()
    ink.channels_split(2)
    ink.channels_set_current(1)
    imgui.dummy(0.0, PAD + imgui.get_text_line_height())
    imgui.indent(PAD)
    switched, input_value['Enabled'] = draw_bool(input_value['Enabled'], name='enabled', width=ROOM)
    dragged, input_value['Quality'] = draw_float(input_value['Quality'], name='quality', width=ROOM)
    right = imgui.get_item_rect_max().x + PAD
    pressed, _ = draw_button(f"Run  {input_value['Runs']}", name='run', width=ROOM)
    if pressed:
        input_value['Runs'] += 1
    imgui.unindent(PAD)
    # The face goes under what is above it (channel 0) once their size is known: a margin moves them.
    bottom = imgui.get_cursor_pos_y() + PAD
    ink.add_text(PAD, PAD, TEXT, title)
    ink.channels_set_current(0)
    ink.add_rect_filled(0.0, 0.0, right, bottom, FACE, ROUND)
    ink.channels_merge()
    imgui.dummy(right, PAD)
    return switched or dragged or pressed, input_value


@gui(tint=CANVAS, scroll=True)
def deck(input_value: dict, width=0.0):
    """The cards, as many on a line as fit at the size the style gives them."""
    changed, right, wide = False, 0.0, 0.0
    for key, item in input_value.items():
        if right and right + GAP + wide <= width:
            imgui.same_line(spacing=GAP)
        edited, _ = card(item, key=key, title=key)
        right, wide = imgui.get_item_rect_max().x, imgui.get_item_rect_size().x
        changed = changed or edited
    return changed, input_value


def inspector(label, look, cache):
    """A look's fields, and the way back to what the file wrote."""
    reset, _ = draw_button(f'Reset {label}', key=label, width=None)
    if reset:
        for name, value in WRITTEN[look].items():
            setattr(look, name, value)
        cache.invalidate(look)          # written outside the editor that shows it
    style_editor(look, key=label)


@gui(scroll=True)
def controls(input_value: type, cache=None):
    """Which look is on, and its fields. Stays outside the styles it edits."""
    lab = input_value
    picked, lab.preset = tabs(lab.preset, choices=tuple(PRESETS), name='preset')
    imgui.dummy(0.0, GAP)
    inspector(lab.preset, PRESETS[lab.preset], cache)
    imgui.dummy(0.0, GAP)
    changed = picked
    for field in ('layer', 'bypass', 'beside'):
        imgui.text(field.capitalize())
        imgui.same_line(LABEL)
        flipped, value = draw_bool(getattr(lab, field), key=field, width=62)
        if flipped:
            setattr(lab, field, value)
            changed = True
    if lab.layer:
        imgui.dummy(0.0, GAP)
        inspector('Layer', lab.Layer, cache)
    return changed, lab


@gui
def stage(input_value: type, tab=TABS[0], on=True):
    """The chosen tab's views under the preset and, when on, the layer over it. `on=False` and
    Bypass leave both out: the views as written."""
    lab = input_value
    on = on and not lab.bypass
    with LOOKS[lab.preset] if on else PLAIN, LAYER if on and lab.layer else PLAIN:
        if tab == 'Cards':
            edited, _ = deck(lab.cards, name='cards')
        else:
            edited, _ = draw_any(lab.collection, name='collection', expand=3)
    return edited, lab


@os_window(name='Style playground', width=940, height=620, min_width=420, min_height=260)
def style_playground():
    lab = Playground
    with columns(('inspect', 'preview'), sizes=lab.split or None, mins=(220, 200), padding=PAD) as panes:
        with panes.cell('inspect'):
            controls(lab)
        with panes.cell('preview'):
            with rows(('tabs', 'stage'), fixed=(BAR, None), padding=PAD) as frame:
                with frame.cell('tabs'):
                    _, lab.tab = tabs(lab.tab, choices=TABS, name='tab')
                with frame.cell('stage'):
                    if lab.beside:
                        # The original and the styled stage edit the same values, side by side.
                        with columns(('original', 'styled'), key='beside', sizes=lab.pair or None, mins=120, padding=PAD) as pair:
                            with pair.cell('original'):
                                stage(lab, name='original', tab=lab.tab, on=False)
                            with pair.cell('styled'):
                                stage(lab, name='styled', tab=lab.tab)
                            lab.pair[:] = pair.sizes()
                    else:
                        stage(lab, name='styled', tab=lab.tab)
        lab.split[:] = panes.sizes()
