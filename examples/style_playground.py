"""Get a feel for relative styling: three presets, a second layer and the original.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk and drag its numbers. Each preset keeps its own edits
in StylePlayground.pkl beside this file. Layer stacks ACCENT's offsets on top of
the preset. Original draws the same views with no style at all. `per_level` applies
a preset's offsets again at every nested fill instead of once.
Levers: PRESETS and ACCENT are the first-launch values, `look` turns one into a style.
"""
from contextlib import ExitStack
from copy import deepcopy

from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float

SIDES = ('left', 'top', 'right', 'bottom')


def offsets(font_size, weight, background, radius, margin, per_level=False):
    return {'font_size': font_size, 'weight': weight, 'background': background, 'radius': radius,
            'margin': dict(zip(SIDES, margin)), 'per_level': per_level}


# What a first launch and Reset start from. Every number is an offset from the view as written.
PRESETS = {
    'Compact': offsets(-2.0, -100, (-0.03, -0.03, -0.03), -4.0, (0.0, -1.0, 0.0, -1.0)),
    'Glow': offsets(1.0, 100, (0.30, 0.16, 0.02), 10.0, (2.0, 2.0, 2.0, 2.0)),
    'Dusk': offsets(0.0, 200, (0.05, -0.02, 0.16), 3.0, (4.0, 0.0, 4.0, 0.0)),
}
ACCENT = offsets(2.0, 200, (0.0, 0.08, 0.10), 6.0, (0.0, 3.0, 0.0, 3.0))
TABS = ('Collection', 'Cards', 'Both')

PANEL = (0.11, 0.15, 0.19, 1.0)
GROUND = (0.075, 0.105, 0.135, 1.0)
FACE = (0.16, 0.20, 0.25)
TRACK = (0.10, 0.13, 0.17)
FILL = (0.20, 0.45, 0.62)
PICKED = (0.10, 0.22, 0.30)     # added to the selected tab
DIM = (0.60, 0.66, 0.72)
PAD = 12.0


def start():
    return {
        'preset': 'Compact', 'tab': 'Both', 'layer': False, 'original': False,
        'presets': deepcopy(PRESETS), 'accent': deepcopy(ACCENT),
        'sample': {
            'Scene': 'Blue hour',
            'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
            'Grade': {'Exposure': 0.65, 'Tint': (0.9, 0.55, 0.2)},
            'Takes': [12, 14, 15]
        },
        'cards': {
            'queue': {'title': 'Render queue', 'note': 'Three shots waiting', 'done': 0.35, 'pinned': True, 'votes': 2},
            'review': {'title': 'Review', 'note': 'Notes from the grade', 'done': 0.8, 'pinned': False, 'votes': 0},
            'export': {'title': 'Export', 'note': 'Rec. 2020 master', 'done': 0.1, 'pinned': False, 'votes': 5}
        }
    }


@save
class StylePlayground:
    lab = start()
    split = [300.0, 660.0]


def step(offset):
    """The offset again at every nested level: each child keeps its difference and moves on from its parent."""
    return lambda parent, delta: parent + delta + offset


def look(values):
    """One layer: the inspector's dict as a relative style. `per_level` compounds the offsets with depth."""
    rule = step if values.get('per_level') else lambda offset: offset
    return style(font_size=rule(values['font_size']), weight=rule(values['weight']), radius=rule(values['radius']),
                 background=rule(tuple(values['background'])),
                 margin=tuple(values['margin'][side] for side in SIDES))


@gui(height=None)
def tabs(input_value: str, choices=()):
    value = input_value
    for i, choice in enumerate(choices):
        if i:
            imgui.same_line()
        with style(background=PICKED) if choice == input_value else style():
            pressed, _ = draw_button(choice, key=choice, width=None)
        if pressed:
            value = choice
    return value != input_value, value


@gui(height=None)
def switches(input_value: dict):
    lab = input_value
    changed = False
    for field, label in (('layer', 'Layer'), ('original', 'Original')):
        imgui.text(label)
        imgui.same_line(90)
        flipped, lab[field] = draw_bool(lab[field], key=field, width=70)
        changed = changed or flipped
    return changed, lab


@gui(tint=PANEL, scroll=True)
def controls(input_value: dict):
    lab = input_value
    imgui.set_cursor_pos((PAD, PAD))
    with imgui.begin_group():
        changed, lab['preset'] = tabs(lab['preset'], choices=tuple(PRESETS), name='preset')
        imgui.dummy(0.0, 6.0)
        flipped, _ = switches(lab, name='switches')
        imgui.dummy(0.0, 6.0)
        name = lab['preset']
        reset, _ = draw_button(f'Reset {name}', name='reset', width=None)
        if reset:
            lab['presets'][name] = deepcopy(PRESETS[name])
        edited, _ = draw_any(lab['presets'][name], key=name, expand=2, height=None)
        tuned = False
        if lab['layer']:
            imgui.dummy(0.0, 10.0)
            imgui.text('Layer')
            tuned, _ = draw_any(lab['accent'], name='accent', expand=2, height=None)
    return changed or flipped or reset or edited or tuned, lab


@gui(height=None)
def card(input_value: dict, tall=0.0, width=0.0, draw_state=None, cache=None):
    """`tall` is the height the content took last run, so the face follows styled text and margins."""
    item = input_value
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0.0, 0.0, width, tall, FACE, 8.0)
    imgui.set_cursor_pos((PAD, PAD))
    with imgui.begin_group():
        imgui.text(item['title'])
        imgui.text_colored(item['note'], *DIM)
        imgui.dummy(0.0, 6.0)
        x, y = imgui.get_cursor_pos()
        span = width - 2.0 * PAD
        ink.add_rect_filled(x, y, x + span, y + 8.0, TRACK, 4.0)
        ink.add_rect_filled(x, y, x + span * min(max(item['done'], 0.0), 1.0), y + 8.0, FILL, 4.0)
        imgui.dummy(span, 8.0)
        voted, _ = draw_button(f"Vote  {item['votes']}", name='vote', width=None)
        if voted:
            item['votes'] += 1
        imgui.same_line()
        pinned, item['pinned'] = draw_bool(item['pinned'], name='pinned', width=70)
        imgui.same_line()
        moved, item['done'] = draw_float(item['done'], name='done', width=PAD + span - imgui.get_cursor_pos_x())
    bottom = imgui.get_cursor_pos_y() + PAD
    if abs(bottom - tall) > 0.5:
        draw_state.tall = bottom
        cache.wake_next(cache.current)      # draw the face at the new height
    imgui.set_cursor_pos((0.0, bottom))
    imgui.dummy(width, 0.0)
    return voted or pinned or moved, item


@gui(tint=GROUND, scroll=True)
def stage(input_value: dict, width=0.0):
    lab = input_value
    changed = False
    imgui.set_cursor_pos((PAD, PAD))
    with imgui.begin_group():
        span = min(width - 2.0 * PAD, 520.0)
        if lab['tab'] != 'Cards':
            changed, _ = draw_any(lab['sample'], name='sample', expand=3, width=span, height=None)
        if lab['tab'] != 'Collection':
            for key, item in lab['cards'].items():
                imgui.dummy(0.0, 8.0)
                edited, _ = card(item, key=key, width=span)
                changed = changed or edited
    return changed, lab


@gui(tint=GROUND)
def preview(input_value: dict, width=0.0, height=0.0):
    lab = input_value
    imgui.set_cursor_pos((PAD, PAD))
    changed, lab['tab'] = tabs(lab['tab'], choices=TABS, name='tab')
    top = imgui.get_cursor_pos_y() + 4.0
    layers = []
    if not lab['original']:
        layers.append(look(lab['presets'][lab['preset']]))
        if lab['layer']:
            layers.append(look(lab['accent']))
    with ExitStack() as stack:
        for layer in layers:
            stack.enter_context(layer)
        edited, _ = stage(lab, name='stage', left=0.0, top=top, width=width, height=height - top)
    return changed or edited, lab


@os_window(name='Style playground', min_width=640, min_height=360)
def style_playground():
    with columns(('controls', 'preview'), sizes=StylePlayground.split or None, mins=(240, 320), padding=0) as panes:
        with panes.cell('controls'):
            controls(StylePlayground.lab)
        with panes.cell('preview'):
            preview(StylePlayground.lab)
        StylePlayground.split[:] = panes.sizes()
