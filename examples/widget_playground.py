"""Compare @gui widgets with the same caller in each framework checkout.

    .venv/bin/python examples/widget_playground.py

Add a public view and its inputs to WIDGETS. The tile selectors can put the
implementation editor in any pane. Source edits go straight to that checkout.
"""
from copy import deepcopy

from meltygui import FILL, Source, gui, imgui, os_window, rows, save, style
from meltygui.core.rendering.gui_layout_prototype import anchor
from meltygui.rust import (
    draw_any,
    draw_bool,
    draw_button,
    draw_color,
    draw_dropdown,
    draw_editor,
    draw_float,
    draw_int,
    draw_str,
    draw_tabs,
    draw_texture,
    draw_tiles,
)

# Each entry supplies the view, two starting values and shared keyword arguments.
WIDGETS = {
    'draw_button': (draw_button, 'Apply', 'Cancel', {}),
    'draw_dropdown': (draw_dropdown, 'North', 'East', {'choices': ['North', 'East', 'South', 'West']}),
    'draw_tabs': (draw_tabs, 'North', 'East', {'options': ['North', 'East', 'South', 'West']}),
    'draw_str': (draw_str, 'Sunrise', 'Sunset', {'editable': True}),
    'draw_int': (draw_int, 42, -12, {'editable': True}),
    'draw_float': (draw_float, 0.75, -0.25, {'editable': True}),
    'draw_bool': (draw_bool, True, False, {'editable': True})
}
NAMES = tuple(WIDGETS)
MODES = ('Wrap', 'Fill', 'Fixed')
CONTEXTS = {'Nested': 'Single', 'Nested pair': 'Pair', 'Floating B': 'Floating B'}
OFFSETS = {'font': 0, 'margin': 0, 'radius': 0, 'color': (0.02, 0.23, 0.29)}
FLOAT = {'left': 60, 'top': 240, 'width': 280, 'height': 54}
PANEL = (0.11, 0.15, 0.19, 1.0)
CANVAS = (0.075, 0.105, 0.135, 1.0)
DOTS = (0.50, 0.70, 0.85, 0.22)


def sample(name, preset='Default'):
    a, b, arguments = deepcopy(WIDGETS[name][1:])
    choices = 'options' if 'options' in arguments else 'choices'
    if preset == 'Empty':
        a = type(a)()
        b = type(b)()
        if choices in arguments:
            arguments[choices] = []
    if preset == 'Extreme':
        if isinstance(a, str):
            a = 'A very long label / ' * 12
            b = 'B' * 200
        elif isinstance(a, bool):
            a = b = True
        elif type(a) in (int, float):
            a = type(a)(10**9)
            b = -a
        if choices in arguments:
            arguments[choices] = [a, b] + [f'Choice {i}' for i in range(3, 31)]
    return {'A': a, 'B': b, 'args': arguments, 'changes': {'A': 0, 'B': 0}}


def layout():
    # Split tiles carry the same lab. Returning an edit to it wakes its other views.
    lab = {'widget': NAMES[0], 'context': 'Pair', 'samples': {}, 'width': 'Fixed', 'height': 'Wrap',
           'pixels': {'width': 220, 'height': 48}, 'styled': True, **OFFSETS}
    return {'sizes': [290, 555, 435], 'cells': [
        {'view': 'inputs', 'lab': lab},
        {'view': 'preview', 'lab': lab},
        {'sizes': [225, 150, 425], 'cells': [
            {'view': 'appearance', 'lab': lab},
            {'view': 'returns', 'lab': lab},
            {'view': 'implementation', 'lab': lab}
        ]}
    ]}


@save
class Playground:
    tree = layout()


def current(lab):
    name = lab['widget']
    if name not in lab['samples']:
        lab['samples'][name] = sample(name)
    data = lab['samples'][name]
    data.setdefault('returns', {})
    return data


def dimension(lab, axis):
    mode = lab[axis]
    if mode == 'Wrap':
        return None
    if mode == 'Fill':
        return FILL
    return lab['pixels'][axis]


@gui(height=None)
def configure(input_value: dict):
    lab = input_value
    changed, lab['widget'] = draw_dropdown(lab['widget'], choices=NAMES)
    imgui.dummy(0.0, 4.0)
    picked, lab['context'] = draw_dropdown(lab['context'], choices=CONTEXTS)
    changed = changed or picked
    name = lab['widget']
    imgui.dummy(0.0, 7.0)
    for preset in ('Default', 'Empty', 'Extreme'):
        if preset != 'Default':
            imgui.same_line()
        pressed, _ = draw_button(preset, key=preset, width=None)
        if pressed:
            lab['samples'][name] = sample(name, preset)
            changed = True

    data = current(lab)
    for slot in ('A', 'B'):
        if slot == 'B' and lab['context'] == 'Single':
            continue
        imgui.dummy(0.0, 7.0)
        imgui.text(f'Value {slot}')
        edited, data[slot] = draw_any(data[slot], key=(name, slot), height=None)
        if edited:
            changed = True
    if data['args']:
        imgui.dummy(0.0, 7.0)
        imgui.text('Arguments')
        edited, _ = draw_any(data['args'], key=name, expand=2, height=None, max_height=190)
        if edited:
            changed = True

    for axis in ('width', 'height'):
        imgui.dummy(0.0, 7.0)
        imgui.text(axis.capitalize())
        picked, lab[axis] = draw_dropdown(lab[axis], choices=MODES, key=axis)
        if picked:
            changed = True
        if lab[axis] == 'Fixed':
            edited, lab['pixels'][axis] = draw_int(lab['pixels'][axis], key=axis)
            if edited:
                changed = True
    return changed, lab


@gui(height=None)
def styling(input_value: dict):
    lab = input_value
    imgui.text('Apply offsets')
    imgui.same_line(120)
    changed, lab['styled'] = draw_bool(lab['styled'], width=62)
    imgui.same_line()
    reset, _ = draw_button('Reset', width=None)
    if reset:
        lab.update(OFFSETS)
        changed = True
    for field, label in (('font', 'Font size'), ('margin', 'Margin'), ('radius', 'Radius')):
        imgui.dummy(0.0, 7.0)
        imgui.text(label)
        imgui.same_line(120)
        edited, lab[field] = draw_int(lab[field], key=field)
        if edited:
            changed = True
    imgui.dummy(0.0, 7.0)
    imgui.text('Background')
    imgui.same_line(120)
    edited, lab['color'] = draw_color(lab['color'])
    return changed or edited, lab


@gui(tint=CANVAS)
def specimen(input_value: dict, slot='A'):
    draw_texture('points', left=0.0, top=0.0, color=DOTS, scale=18.0, size=2.0)
    caller(input_value, slot=slot, left=16.0, top=16.0)


@gui
def caller(input_value: dict, slot='A', cache=None):
    lab = input_value
    name = lab['widget']
    imgui.text(f'{slot}    {name}')
    imgui.dummy(0.0, 7.0)
    look = style()
    if lab['styled']:
        look = style(font_size=lab['font'], margin=lab['margin'], radius=lab['radius'], background=lab['color'])
    with look:
        changed = invoke(lab, slot, cache, width=dimension(lab, 'width'), height=dimension(lab, 'height'))
        if lab['context'] == 'Floating B':
            second = invoke(lab, 'B', cache, melty_window=True, initial=FLOAT)
            changed = changed or second
    return changed, lab


def invoke(lab, slot, cache, **placement):
    name = lab['widget']
    widget = WIDGETS[name][0]
    data = current(lab)
    changed, value = widget(data[slot], key=(name, slot), **placement, **data['args'])
    if changed:
        data[slot] = value
        data['changes'][slot] += 1
    # A new reading only wakes the return tile. Widget edits also reach the input fields.
    result = changed, value
    if changed or data['returns'].get(slot) != result:
        data['returns'][slot] = result
        cache.invalidate(data['returns'])
    return changed


@gui
def stage(input_value: dict):
    lab = input_value
    if lab['context'] == 'Pair':
        anchor()
        with rows(('A', 'B'), padding=8) as split:
            for slot in ('A', 'B'):
                with split.cell(slot):
                    specimen(lab, key=slot, slot=slot)
    else:
        specimen(lab, name='single')


@gui(height=None)
def results(input_value: dict):
    data = current(input_value)
    readings(data['returns'], changes=data['changes'], context=input_value['context'])


@gui(height=None)
def readings(input_value: dict, changes: dict, context='Pair'):
    for slot in ('A', 'B'):
        if slot == 'B':
            if context == 'Single':
                break
            imgui.dummy(0.0, 7.0)
        count = changes[slot]
        result = input_value.get(slot)
        unit = 'change' if count == 1 else 'changes'
        imgui.text(f'{slot}    {count} {unit}')
        imgui.text_wrapped(repr(result) if result else 'Pending')


@gui(no_save=('sources',))
def code(input_value: dict, sources: dict):
    name = input_value['widget']
    if name not in sources:
        sources[name] = Source(WIDGETS[name][0])
    draw_editor(sources[name], key=name, search=f'def {name}(')


@gui(tint=PANEL, scroll=True)
def inputs(input_value: dict):
    configure(input_value['lab'], left=10.0, top=10.0)


@gui(tint=PANEL, scroll=True)
def appearance(input_value: dict):
    styling(input_value['lab'], left=10.0, top=10.0)


@gui(tint=PANEL)
def preview(input_value: dict):
    stage(input_value['lab'])


@gui(tint=PANEL, scroll=True)
def returns(input_value: dict):
    results(input_value['lab'], left=10.0, top=10.0)


@gui
def implementation(input_value: dict):
    code(input_value['lab'])


VIEWS = (inputs, preview, appearance, returns, implementation)


@os_window(name='Widget playground')
def widget_playground():
    draw_tiles(Playground.tree, views=VIEWS)
