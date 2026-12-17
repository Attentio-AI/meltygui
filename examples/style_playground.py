"""Get a feel for relative styling: three presets, a live inspector and a preview that never knows.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk and drag a number in the inspector. Each value is an offset from what
the preview's views wrote, so the same edit reaches the nested collection and the cards. Turn
Layer on to put a second style over the preset, Bypass to see the views as written and Compare
to keep the original beside the styled one while you drag. Each
preset keeps its own edits, here and between runs (style_playground.pkl beside this file).

Where things are:
- `LOOKS`: what a preset starts from and what Reset returns it to. `CHARACTER`: the part of a
  preset that is code (a face, an effect) and not dragged.
- `Playground`: the saved model. `inspector` edits it, `stage` draws under it.
- `stage`: the only place a style is applied. `outline`, `card` and `deck` are ordinary views.
"""
from copy import deepcopy

from meltygui import columns, effect, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float

# Levers: sizes in logical pixels, colours in extended sRGB.
PAD = 10.0
GAP = 8.0                           # between cards, as written
BAR = 44.0                          # the tab bar
LABEL = 96.0                        # where a switch starts beside its label
PANEL = (0.11, 0.15, 0.19, 1.0)     # the inspector and the tab bar
CANVAS = (0.075, 0.105, 0.135, 1.0)
FACE = (0.16, 0.20, 0.25, 1.0)      # a card
TEXT = (0.92, 0.94, 0.96)
PICK = (0.05, 0.20, 0.30)           # added to the chosen preset and tab
TABS = ('Collection', 'Cards', 'Both')
SWITCHES = (('layered', 'Layer'), ('bypass', 'Bypass'), ('compare', 'Compare'))
ALONE = ('styled',)
PAIR = ('styled', 'original')      # the stages Compare shows side by side

# The light a Glow fill casts around itself, in its own colour. `reach` is how far it may draw.
HALO = effect("""
    float edge = 1.0 - smoothstep(0.0, spread, shape(p));
    return vec4(color.rgb * edge * edge * strength, 0.0);
""", reach=18.0, spread=16.0, strength=0.6)

# Signed offsets from what a view wrote: the fields the inspector drags.
LOOKS = {
    'Compact': {'font_size': -2, 'weight': -100, 'background': (-0.02, -0.02, -0.01), 'radius': -4, 'margin': -2},
    'Glow': {'font_size': 1, 'weight': 100, 'background': (0.30, 0.12, -0.04), 'radius': 8, 'margin': 4},
    'Dusk': {'font_size': 3, 'weight': 300, 'background': (0.05, -0.03, 0.14), 'radius': 2, 'margin': 8}
}
LAYER = {'font_size': 2, 'weight': 0, 'background': (0.0, 0.10, 0.06), 'radius': 6, 'margin': 2}
CHARACTER = {
    'Compact': {'font': 'JetBrains Mono', 'outline': lambda: 0},
    'Glow': {'inside': {object: style(effect=HALO)}},
    'Dusk': {'outline': 1}
}


@save('style_playground.pkl')
class Playground:
    """One dict so every view of it wakes on an edit. `looks` holds each preset's own edits."""
    lab = {
        'preset': 'Compact',
        'layered': False,
        'bypass': False,
        'compare': False,
        'tab': 'Both',
        'looks': deepcopy(LOOKS),
        'layer': deepcopy(LAYER),
        'data': {
            'Scene': 'Blue hour',
            'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
            'Grade': {'Exposure': 0.65, 'Tint': (0.20, 0.55, 0.90), 'Passes': 3}
        },
        'cards': [
            {'title': 'Key light', 'on': True, 'level': 0.80, 'count': 2},
            {'title': 'Fill light', 'on': False, 'level': 0.35, 'count': 0},
            {'title': 'Rim light', 'on': True, 'level': 1.60, 'count': 5}
        ]
    }
    split = [300, 660]


def marked(chosen):
    """The look of the chosen one of a row of buttons."""
    if chosen:
        return style(background=PICK)
    return style()


# --- the inspector -----------------------------------------------------------
@gui(height=None)
def settings(input_value: dict):
    lab = input_value
    changed = False
    for at, name in enumerate(LOOKS):
        if at:
            imgui.same_line()
        with marked(name == lab['preset']):
            pressed, _ = draw_button(name, key=name, width=None)
        if pressed:
            lab['preset'] = name
            changed = True
    preset = lab['preset']

    for field, label in SWITCHES:
        imgui.dummy(0.0, 6.0)
        imgui.text(label)
        imgui.same_line(LABEL)
        flipped, lab[field] = draw_bool(lab.get(field, False), key=field, width=62.0)
        if flipped:
            changed = True

    imgui.dummy(0.0, 10.0)
    reset, _ = draw_button('Reset', name='reset', width=None)
    imgui.same_line()
    imgui.text(preset)
    if reset:
        lab['looks'][preset] = deepcopy(LOOKS[preset])
        changed = True
    edited, _ = draw_any(lab['looks'][preset], key=preset, height=None)
    if edited:
        changed = True

    if lab['layered']:
        imgui.dummy(0.0, 10.0)
        reset, _ = draw_button('Reset', name='reset layer', width=None)
        imgui.same_line()
        imgui.text('Layer')
        if reset:
            lab['layer'] = deepcopy(LAYER)
            changed = True
        edited, _ = draw_any(lab['layer'], name='layer', height=None)
        if edited:
            changed = True
    return changed, lab


@gui(tint=PANEL, scroll=True)
def inspector(input_value: dict):
    return settings(input_value, left=PAD, top=PAD)


# --- the preview: views that know nothing about the styles -------------------
@gui(tint=PANEL)
def tabs(input_value: dict):
    lab = input_value
    changed = False
    imgui.set_cursor_pos((PAD, PAD))
    for at, name in enumerate(TABS):
        if at:
            imgui.same_line()
        with marked(name == lab['tab']):
            pressed, _ = draw_button(name, key=name, width=None)
        if pressed:
            lab['tab'] = name
            changed = True
    return changed, lab


@gui(height=None)
def card(input_value: dict, width=0.0, height=0.0):
    """One light: its name over a switch, a level and a counter."""
    item = input_value
    line = imgui.get_text_line_height()
    tall = 2.0 * line + 4.0 * PAD
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, tall, FACE, 8.0)
    draw_list.add_text(PAD, PAD, TEXT, f"{item['title']}   {item['count']} takes")
    # Widths in lines of the font in force, so a larger font keeps its labels whole.
    top = line + 2.0 * PAD
    switch = 4.5 * line
    press = 3.5 * line
    flipped, item['on'] = draw_bool(item['on'], name='on', left=PAD, top=top, width=switch)
    left = PAD + switch + GAP
    more, _ = draw_button('Take', name='take', left=left, top=top, width=press)
    if more:
        item['count'] += 1
    left += press + GAP
    dragged, item['level'] = draw_float(item['level'], name='level', left=left, top=top,
                                        width=max(width - left - PAD, press))
    imgui.set_cursor_pos((0.0, 0.0))
    imgui.dummy(width, tall)
    return flipped or more or dragged, item


@gui(height=None)
def deck(input_value: list):
    changed = False
    for at, item in enumerate(input_value):
        if at:
            imgui.dummy(0.0, GAP)
        edited, _ = card(item, key=item['title'])
        if edited:
            changed = True
    return changed, input_value


@gui(height=None)
def specimen(input_value: dict):
    """What the chosen tab shows, in ordinary flow."""
    lab = input_value
    changed = False
    if lab['tab'] != 'Cards':
        changed, _ = draw_any(lab['data'], name='data', expand=3, height=None)
    if lab['tab'] == 'Both':
        imgui.dummy(0.0, GAP)
    if lab['tab'] != 'Collection':
        edited, _ = deck(lab['cards'], name='cards')
        changed = changed or edited
    return changed, lab


@gui(tint=CANVAS, scroll=True)
def stage(input_value: dict, plain=False, width=0.0):
    """The preset, then the layer over it: each `with` is one style layer. Bypass leaves both empty,
    and so does `plain`, the original that Compare shows."""
    lab = input_value
    preset = lab['preset']
    base = style()
    over = style()
    if not plain and not lab['bypass']:
        base = style(**CHARACTER[preset], **lab['looks'][preset])
        if lab['layered']:
            over = style(**lab['layer'])
    with base, over:
        return specimen(lab, left=PAD, top=PAD, width=width - 2.0 * PAD)


@os_window
def style_playground():
    lab = Playground.lab
    with columns(('inspector', 'preview'), sizes=Playground.split, mins=(260, 320), padding=0) as panes:
        with panes.cell('inspector'):
            inspector(lab)
        with panes.cell('preview'):
            with rows(('tabs', 'stage'), fixed=(BAR, None), padding=0) as frame:
                with frame.cell('tabs'):
                    tabs(lab)
                with frame.cell('stage'):
                    shown = ALONE
                    if lab.get('compare'):
                        shown = PAIR
                    with columns(shown, key='stages', mins=160, padding=0) as stages:
                        for key in shown:
                            with stages.cell(key):
                                stage(lab, key=key, plain=key == 'original')
        Playground.split = panes.sizes()
