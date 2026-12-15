"""Requested sizes. Launch with examples/a5.sh, or A5_STOCK=1 examples/a5.sh."""
import atexit
import json
import os
import time
from contextlib import nullcontext
from pathlib import Path

from a5_look import Look

from meltygui import gui, imgui, os_window, style
from meltygui.core.windowing import window_api

STOCK = os.getenv('A5_STOCK') == '1'
TRACE = bool(os.getenv('A5_TRACE'))
TITLE = 'A5   /   Requested size' if not STOCK else 'Stock   /   Direct control'
TEXT = 'A longer label should wrap as the inspector gets narrower.'
INK, TEAL = (.88, .92, .97), (.34, .86, .77)
PANEL, BOX = (.10, .13, .18), (.14, .34, .39)
METRICS, HITS, SAMPLES = {}, [0, 0, 0], []
HISTORY = [(160, 128), None]
MODES = ('Off', 'Fixed', 'Wrap', 'Fill', 'Follow', 'Both')


def report():
    if TRACE:
        Path('frames.json').write_text(json.dumps(SAMPLES, indent=1))


atexit.register(report)


def label(x, y, title, colour=INK):
    imgui.set_cursor_pos((x, y))
    imgui.text_colored(title, *colour)


def button(x, y, title, width=96):
    imgui.set_cursor_pos((x, y))
    return imgui.button(title, width, 32)


@gui
def scrub(input_value: int, field='', lower=0, upper=400, width=0., event=None):
    if event.left_mouse_down() and field == 'width':
        HISTORY[:] = [(Look.width, Look.minimum), None]
    value = input_value
    if event.left_mouse_down() or event.left_mouse_drag() or event.left_mouse_up():
        value = round(lower + (upper - lower) * min(1., max(0., event.x / width)))
    imgui.push_style_color(imgui.COLOR_PLOT_HISTOGRAM, *BOX, 1.)
    imgui.progress_bar((value - lower) / (upper - lower), (width, 25), f'{value} px')
    imgui.pop_style_color()
    return value != input_value, value


def slider(x, y, name, value, lower, upper, wide):
    _, result = scrub(value, name=name, field=name, lower=lower, upper=upper,
                      left=x, top=y-30, width=wide, height=26)
    return result


def follow(parent, delta):
    return parent + delta


def requested(mode):
    if mode == 'Follow':
        return style(width=follow, height=None)
    if mode == 'Both':
        return style(width=1e8, height=1e8)
    if mode == 'Fill':
        return style(width=1e8, height=None)
    if mode == 'Wrap':
        return style(width=None, height=None)
    return style()


@gui(tint=BOX)
def inspector(input_value: bool, width=0.):
    if input_value:
        imgui.push_text_wrap_pos(width)
        imgui.text_unformatted(TEXT)
        imgui.pop_text_wrap_pos()
    else:
        imgui.get_window_draw_list().add_text(6, 2, INK, 'Inspector')
        imgui.dummy(96, 24)


@gui(tint=PANEL)
def panel(input_value: int, mode='', offset=0, text=False, width=0.):
    lane = input_value
    outer = inner = nullcontext()
    wide, tall = 120, 36
    if mode != 'Off':
        if lane == 1:
            outer = style(margin=(0, 0, -offset, 0))
        if lane == 2 and not STOCK:
            outer = requested(mode)
            inner = style(width=offset, height=-4 if mode == 'Fixed' and offset else 0)
        if lane == 2 and STOCK:
            wide = {'Fixed': 120 + offset, 'Wrap': None, 'Fill': width - 40 + offset,
                    'Both': width - 40 + offset, 'Follow': width - 200 + offset}[mode]
            tall = 1e8 if mode == 'Both' else (36 - (4 if offset else 0) if mode == 'Fixed' else None)
    with outer, inner:
        _, _, box = inspector(text, left=40, top=20, width=wide, height=tall, return_extras=True)
    METRICS[lane] = (box.width, box.height)
    imgui.set_cursor_pos_x(40)
    if imgui.button('Next', 84, 30):
        HITS[lane] += 1


@gui(tint=BOX)
def column():
    imgui.text_unformatted('Column')


def controls():
    label(24, 9, TITLE, TEAL)
    for i, mode in enumerate(MODES):
        if button(24 + 100*i, 54, mode, 92):
            Look.mode, Look.offset = mode, 0
    if button(642, 54, 'Text' if not Look.text else 'Block'):
        Look.text = not Look.text
    if button(748, 54, 'Parent +40' if not Look.grow else 'Parent +0', 142):
        Look.grow = not Look.grow
    if button(900, 54, 'Reset'):
        Look.mode, Look.offset, Look.parent, Look.grow, Look.text = 'Fixed', 0, 320, False, False
    if button(1012, 54, '-12', 72):
        Look.offset = -12
    if button(1092, 54, '+12', 72):
        Look.offset = 12
    label(24, 110, 'Offset')
    Look.offset = slider(114, 106, 'offset', Look.offset, -340, 240, 496)
    label(644, 110, 'Parent')
    Look.parent = slider(734, 106, 'parent', Look.parent, 96, 400, 334)
    label(1100, 110, Look.mode, TEAL)


def limits():
    label(24, 444, 'First limit', TEAL)
    if button(24, 490, 'Dangerous' if Look.dangerous else 'Ordinary', 140):
        Look.dangerous = not Look.dangerous
    if button(630, 490, 'Redo' if HISTORY[1] else 'Undo'):
        if HISTORY[1]:
            Look.width, Look.minimum = HISTORY[1]
            HISTORY[1] = None
        else:
            HISTORY[1] = Look.width, Look.minimum
            Look.width, Look.minimum = HISTORY[0]
    if button(738, 490, '160 / 128', 118):
        Look.width, Look.minimum = 160, 128
        HISTORY[:] = [(160, 128), None]
    width = slider(188, 494, 'width', Look.width, 32, 240, 416)
    if width != Look.width:
        Look.width = width
        if Look.dangerous:
            Look.minimum = min(HISTORY[0][1], width)
    with style(width=lambda: Look.width) if not STOCK else nullcontext():
        _, _, box = column(left=24, top=548, height=32, width=160 if not STOCK else max(Look.minimum, Look.width),
                           min_width=Look.minimum, return_extras=True)
    label(298, 582, f'Look.width = {Look.width}      Look.minimum = {Look.minimum}      Drawn {box.width:g} px')
    label(24, 634, 'a5_look.py    /    Saved on close', TEAL)


@os_window(name=TITLE, width=1416, height=710, use_cache=False, app_id='melty-a5')
def app(width=0.):
    start = time.perf_counter()
    controls()
    headings = ('Plain', 'Stock margin', 'Direct request' if STOCK else 'A5')
    for lane, title in enumerate(headings):
        x = 24 + (width - 32) * lane / 3
        grow = Look.grow and lane == 2
        with style(width=40) if grow and not STOCK else nullcontext():
            panel(lane, name=title, mode=Look.mode, offset=Look.offset, text=Look.text, left=x, top=162,
                  width=Look.parent + (40 if grow and STOCK else 0), height=200)
        w, h = METRICS.get(lane, (0, 0))
        label(x, 156, f'{title}     {w:g} × {h:g}     Next {HITS[lane]}', TEAL if lane == 2 else INK)
    limits()
    if TRACE:
        SAMPLES.append([start, Look.mode, Look.offset, Look.parent, Look.grow, Look.text,
                        Look.width, Look.minimum, HITS[:], *METRICS.values(),
                        window_api.presentation_latency_ms(), (time.perf_counter() - start)*1000])
