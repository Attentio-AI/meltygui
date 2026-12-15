"""A2 source and fit trial. Run examples/a2/app.py and choose a tab."""
import itertools
import os
import sys
from functools import partial
from pathlib import Path

from cases import FACES, equip, stops, submit
from cases import load as case
from origins import Inputs, load

from meltygui import gui, imgui, os_window, style
from meltygui.core.styling.content_fit import Fit
from meltygui.rust import draw_any, draw_button, draw_dropdown, draw_editor
from meltygui.state.core_undo import SetterChange, UndoManager

RESULTS = Path(__file__).resolve().parents[3] / 'melty-wave1-results' / 'A2'
ROOT = Path(os.getenv('A2_OUT') or (RESULTS / 'live' if RESULTS.is_dir() else Path(__file__).parent / '.live'))
TABS = {'source': 'Sources', '169': 'Home', '121': 'Inbox', '134': 'Notes',
        '123': 'Team', 'any': 'Dictionary', '129': 'Store', '156': 'Sales'}
MODES = ['Plain', 'Current', 'Grow', 'Fit', 'Compare']
LABELS = ['Shared A', 'Shared B', 'Independent']
COLORS = [('color',), ('color',), ('independent',)]
DATA = {'Studio': {'Lighting': {'Power': True, 'Level': 70}, 'Temperature': 21.5}, 'Hall': {'Level': 40}}
sources = [Inputs(load(ROOT, moved)) for moved in (False, True)]
scenes = {}


class Panel:
    tab = sys.argv[1] if len(sys.argv) > 1 else 'source'
    mode = 3
    moved = False
    face = 0
    selected = ('color',)
    index = 0
    pending = None
    request = None
    right = False
    last = 'Background'
    def __init__(self):
        self.local = {}
    override = False


p = Panel()


def preview(inputs, path, changed, value):
    if changed:
        if p.pending is None:
            p.pending = (inputs, path, inputs.read(path), inputs.source.file.head)
        if len(path) == 1:
            setattr(inputs.look, path[0], value)
        else:
            node = inputs.read(path[:-1])
            node[path[-1]] = value
    if p.pending and not imgui.is_mouse_down(0):
        target, key, old, head = p.pending
        p.pending = None
        if target.source.file.head != head:
            target.apply_editor()
            return
        current = target.read(key)
        if current != old:
            target.write(key, current)
            stack = UndoManager.stack
            stack.push(SetterChange(None, old, current, partial(target.write, key),
                                    label='Look.' + '.'.join(key), group_id=stack.new_group_id()))


@gui
def color_button(input_value: str, event=None):
    pressed, _ = draw_button(input_value, name='button', left=0, top=0, height=36)
    return event.right_mouse_clicked() or pressed, input_value


@gui
def geometry(input_value: object, revision=(), event=None):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, 0.0))
    try:
        input_value.observe()
    finally:
        imgui.pop_style_var()
    if event.right_mouse_clicked():
        boxes = input_value.boxes
        for i, (a, b) in enumerate(itertools.pairwise(boxes)):
            if a[3] <= event.y < b[1]:
                p.index = i
                p.selected = next((key for key, col in input_value.directions.items() if col[i]), p.selected)
                p.last = 'Gap'
                return True, input_value
    return False, input_value


def at(x, y):
    imgui.set_cursor_pos((x, y))


def chip(color):
    return style(background=lambda: color)


@gui
def number(input_value: float, label='', speed=0.125):
    imgui.set_next_item_width(154)
    return imgui.drag_float(label, input_value, speed)


@gui
def channels(input_value: tuple):
    imgui.set_next_item_width(225)
    changed, rgb = imgui.color_edit3('##rgb', *input_value)
    return changed, tuple(round(v, 3) for v in rgb)

def source(inputs, width, height):
    changed, moved = imgui.checkbox('Nested helper', p.moved)
    if changed:
        p.moved = moved
        p.last, p.selected, p.index = 'Background', ('color',), 0
        inputs = sources[moved]
    imgui.same_line()
    if imgui.button('Undo'):
        UndoManager.undo()
    imgui.same_line()
    if imgui.button('Redo'):
        UndoManager.redo()
    offset = 15
    for index, (text, key) in enumerate(zip(LABELS, COLORS)):
        color = p.local.get((p.moved, index), inputs.read(key))
        with chip(color):
            hit, _ = color_button(text, key=index, left=offset, top=100, width=148, height=36)
        offset += 156
        if hit:
            p.last, p.index, p.selected = 'Background', index, key
            p.override = (p.moved, index) in p.local
    values = vars(inputs.look)
    geometry(inputs, revision=repr([val for key, val in values.items() if not key.startswith('_')]),
             left=16, top=166, width=216, height=670, name='gaps')
    at(252, 188)
    imgui.text(p.last)
    if p.last == 'Background':
        loc = p.moved, p.index
        at(252, 222)
        _, p.override = imgui.checkbox('Local override', p.override)
        if not p.override:
            p.local.pop(loc, None)
        at(252, 256)
        desc = 'Local preview' if p.override else 'Look.' + p.selected[0]
        imgui.text(desc)
        color = inputs.read(p.selected)
        changed, rgb = channels(p.local.get(loc, color), left=252, top=260, width=230, height=26, name='color')
        if p.override:
            p.local[loc] = rgb if changed else p.local.get(loc, color)
        else:
            preview(inputs, p.selected, changed, rgb)
    else:
        y = 222
        for key, column in inputs.directions.items():
            if key not in inputs.contributors[p.index] and key != p.selected:
                continue
            at(252, y)
            if imgui.radio_button('Look.' + '.'.join(key), key == p.selected):
                p.selected = key
            at(252, y+26)
            imgui.text_disabled('Rates   ' + '   '.join(f'{v:g}' for v in column))
            y += 60
        key = p.selected
        changed, value = number(float(inputs.read(key)), label='Input', left=252, top=y-22,
                                width=240, height=25, name='input')
        preview(inputs, key, changed, round(value, 3))
        at(252, y+48)
        gap = inputs.gaps[p.index]
        slope = inputs.directions.get(key, (0, 0, 0))[p.index]
        # Keep the starting response across a clamp, including when the gap vanishes.
        if slope or p.request:
            start, rate, origin, request = p.request or (gap, slope, inputs.read(key), gap)
            changed, value = number(request, label='Result', speed=0.5, left=252, top=y+18,
                                    width=240, height=25, name='result')
            if changed:
                p.request = start, rate, origin, value
                preview(inputs, key, True, round(origin + (value-start)/rate, 3))
            if not imgui.is_mouse_down(0):
                p.request = None
        else:
            imgui.text_disabled('Flat response')
        at(252, y+92)
        imgui.text('Gaps   ' + '   '.join(f'{v:g}' for v in inputs.gaps))
    split = max(510, min(640, width * 0.42))
    draw_any(inputs.source.tree, name=f'fields{p.moved}', expand=4, left=250, top=490,
             width=split-265, height=max(120, height-500))
    draw_editor(inputs.source.file, name=f'literals{p.moved}', path=inputs.source.file.path,
                left=split, top=60, width=max(300, width-split-8), height=max(190, height-70), fold_defaults=False)


@gui
def dial(input_value: float, width=0.0):
    imgui.set_next_item_width(width - 20)
    return imgui.slider_float('k', input_value, 0.78, 1.22, '%.3f')


@gui
def column(input_value: object, size=(), offsets=None, face='', right=False, width=0.0):
    x = min(0, width - size[0]) if right else 0
    submit(input_value, size, offsets, face, left=x, top=0, name='content')

def show(inputs, width, height):
    _, mode = draw_dropdown(MODES[p.mode], choices=MODES, left=14, top=21, width=138, name='mode')
    _, face = draw_dropdown(FACES[p.face], choices=FACES, left=162, top=21, width=179, name='font')
    p.mode, p.face = MODES.index(mode), FACES.index(face)
    span = min(480, max(150, width - 550))
    changed, k = dial(inputs.look.k, left=348, top=24, width=span, height=25, name='type')
    at(352 + span, 54)
    if imgui.button('Reset'):
        changed, k = True, 1.0
    preview(inputs, ('k',), changed, round(k, 3))
    if p.mode == 4:
        imgui.same_line()
        _, p.right = imgui.checkbox('Right edge', p.right)
    face = FACES[p.face]
    for i, mode in enumerate((0, 1, 3) if p.mode == 4 else (p.mode,)):
        offsets = None if mode == 0 else stops(inputs.look.k)
        left = 10 + i * (width / 3 if p.mode == 4 else 0)
        at(left, 94)
        imgui.text(MODES[mode])
        tag = f'{p.tab}-{i}'
        if p.tab == 'any':
            if offsets is None:
                draw_any(DATA, expand=4, name=tag, left=left, top=124, width=410, height=None)
            else:
                with style(font_size=offsets, font=[face]*4):
                    draw_any(DATA, expand=4, name=tag, left=left, top=124, width=410, height=None)
            continue
        if tag not in scenes:
            module = case(int(p.tab))
            scenes[tag] = module, [module.draw, module.draw, Fit(module.draw, True), Fit(module.draw)]
        module, draws = scenes[tag]
        equip(module)
        if p.mode == 4:
            column(draws[mode], size=module.SIZE, offsets=offsets, face=face, right=p.right,
                   width=width/3 - 18, height=module.SIZE[1], left=left, top=124, name=tag + 'column')
        else:
            submit(draws[mode], module.SIZE, offsets, face, left=left, top=124, name=tag)


@os_window(name='A2  Content fit', app_id='melty-a2-fit', width=1440, height=910, use_cache=False)
def app(width=0.0, height=0.0):
    inputs = sources[p.moved]
    inputs.apply_editor()
    at(14, 10)
    for i, (key, name) in enumerate(TABS.items()):
        if i:
            imgui.same_line()
        if imgui.button(name, 100, 30):
            p.tab = key
    at(14, 54)
    if p.tab == 'source':
        source(inputs, width, height)
    else:
        show(inputs, width, height)
