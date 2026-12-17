"""Relative styling playground: three presets, an optional second layer, and a bypass.

    .venv/bin/python examples/style_playground.py

Pick a preset, drag its fields in the inspector and watch the preview tabs. Every field is an
offset from what the views wrote, so the same preset reads differently at each depth.
Each preset is its own `@save` class: its edits survive switching and relaunching (the pickles
land beside this file). Add a preset by adding a class to PRESETS.
"""
from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_dropdown, draw_float, style_editor


# Presets: offsets from the written look. background is RGB(A) added per channel.
@save
class Compact:
    font_size = -3
    weight = 0
    background = (0.0, 0.0, 0.0)
    radius = -4
    margin = -2


@save
class Glow:
    font_size = 2
    weight = 200
    background = (0.05, 0.12, 0.22)
    radius = 8
    margin = 4


@save
class Dusk:
    font_size = 0
    weight = -100
    background = (0.16, 0.04, 0.10)
    radius = 2
    margin = (8, 2, 8, 2)


@save
class Layer:
    """The second layer: applied on top of whichever preset is in force."""
    font_size = 1
    weight = 100
    background = (0.04, 0.04, 0.0)
    radius = 4
    margin = 0


PRESETS = {'Compact': Compact, 'Glow': Glow, 'Dusk': Dusk}
TABS = ('Collection', 'Cards')
PICKED = 0.12           # how much brighter the selected tab button is


@save
class Lab:
    preset = 'Glow'
    tab = 'Collection'
    layer = False
    bypass = False
    sample = {
        'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65, 'Tint': 'Warm'},
    }
    cards = {'Lamp': {'on': True, 'level': 0.6}, 'Fan': {'on': False, 'level': 0.3},
             'Heater': {'on': True, 'level': 0.85}}


@gui(width=1e8, height=None)
def card(input_value: dict, name='card', draw_state=None):
    """One interactive card: a fill the styles see, a toggle and a level."""
    x, y = imgui.get_cursor_screen_pos()
    w = imgui.get_content_region_available().x
    imgui.get_window_draw_list().add_rect_filled(x, y, x + w, y + imgui.get_text_line_height_with_spacing() + 2 * imgui.get_frame_height_with_spacing(), (0.16, 0.19, 0.24, 1.0), 8.0)
    imgui.text(name)
    imgui.same_line()
    changed, input_value['on'] = draw_bool(input_value['on'], editable=True, name='on')
    level_changed, input_value['level'] = draw_float(input_value['level'], editable=True, name='level')
    return changed or level_changed, input_value


@gui(width=1e8, height=1e8)
def preview(lab: type):
    """The tab strip and the styled content under it."""
    changed = False
    for tab in TABS:
        with style(background=PICKED if tab == lab.tab else 0):
            pressed, _ = draw_button(tab, width=None, name=tab)
        imgui.same_line()
        if pressed:
            lab.tab, changed = tab, True
    imgui.new_line()
    looks = [] if lab.bypass else [PRESETS[lab.preset]] + ([Layer] if lab.layer else [])
    pushed = [style(look) for look in looks]
    for look in pushed:
        look.push()
    try:
        if lab.tab == 'Collection':
            edited, _ = draw_any(lab.sample, name='sample', expand=3)
        else:
            edited = False
            for key, value in lab.cards.items():
                hit, _ = card(value, name=key)
                edited |= hit
    finally:
        for look in reversed(pushed):
            look.pop()
    if edited:
        lab.sample, lab.cards = lab.sample, lab.cards   # reassign so @save writes the edit
    return changed or edited, lab


@gui(width=1e8, height=1e8)
def controls(lab: type):
    """Preset, layer and bypass, then the inspectors of what is in force."""
    picked, preset = draw_dropdown(lab.preset, choices=list(PRESETS), name='preset')
    if picked:
        lab.preset = preset
    imgui.text('Second layer')
    imgui.same_line()
    layer_changed, lab.layer = draw_bool(lab.layer, editable=True, name='second layer')
    imgui.text('Bypass')
    imgui.same_line()
    bypass_changed, lab.bypass = draw_bool(lab.bypass, editable=True, name='bypass')
    imgui.text(lab.preset)
    edited, _ = style_editor(PRESETS[lab.preset], name=lab.preset)
    if lab.layer:
        imgui.text('Layer')
        layer_edited, _ = style_editor(Layer, name='layer')
        edited |= layer_edited
    return picked or layer_changed or bypass_changed or edited, lab


@os_window
def style_playground():
    with columns(('controls', 'preview'), sizes=(300, None), padding=8) as panes:
        with panes.cell('controls'):
            controls(Lab)
        with panes.cell('preview'):
            preview(Lab)
