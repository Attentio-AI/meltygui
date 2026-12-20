"""The idea after examples/search_box.py: Clear inside the field, so the keyboard stays.

    .venv/bin/python examples/search_box_keep_typing.py

In search_box.py Clear is a button of its own: pressing it takes the keyboard from the field,
and the next search needs another click. Here one view draws the field and Clear at its right end:
press Clear and type the next search straight away. Saved searches load as before.
Kept in KeepTyping.pkl beside this file.
"""
import meltygui_imgui as imgui

from meltygui import columns, gui, os_window, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button
from meltygui.view.common.value_view import PAD, ROUND, SLATE, Field, box, high, look, warm

CLEAR = 'Clear'
NAMES = tuple(f'encoder.layer.{layer}.{part}.{kind}'
              for layer in range(6)
              for part in ('attention.query', 'attention.key', 'attention.value', 'attention.output', 'mlp.up', 'mlp.down')
              for kind in ('weight', 'bias'))
SAVED = ('attention', 'mlp', 'layer.3', 'bias')


@save
class KeepTyping:
    queries = {'left': '', 'right': 'value'}
    split = []


@gui(cursor=mouse_cursor.TEXT, no_save=('field',), height=None)
def search_box(input_value: str, field=None, width=0.0, height=0.0, canvas=None, draw_state=None, cache=None,
               event=None):
    """draw_str with Clear at its right end: a press there empties the text and keeps typing."""
    warm()
    height = high(height, canvas)
    value, was = input_value, field
    if field is not None and field.node != cache.current:
        field = None
    elif field is not None and value != field.gave:
        field.load(value)
    pressed, text = event.keys(), event.text()
    end = width - imgui.core._box_text(CLEAR).x - 2.0 * PAD      # where Clear starts
    if event.focus_lost():
        field = None
    if event.left_mouse_down() and event.x >= end:
        value = type(input_value)()
        field = field or Field(value, cache.current, whole=False)
        field.load(value)
    elif field is None and event.left_mouse_down():
        field = Field(value, cache.current, whole=False)
        field.pointer(event)
    elif field is not None and (event.left_mouse_down() or event.left_mouse_drag()):
        field.pointer(event)
    if field is not None and (pressed or text):
        done = field.typed(pressed, text)
        value = type(input_value)(field.first if done == 'drop' else field.text)
        field.gave = value
        if done is not None:
            field = None
    if field is not was:
        draw_state.field = field
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if field is not None:
        field.paint(draw_list, table, end, height, y)
    else:
        draw_list.push_clip_rect(0.0, 0.0, end - PAD, height, True)
        draw_list.add_text(PAD, y, table.text, value)
        draw_list.pop_clip_rect()
    draw_list.add_rect_filled(end, 0.0, width, height, table.on, ROUND)
    draw_list.add_text(end + PAD, y, table.text if value else table.dim, CLEAR)
    return value != input_value, value


@gui(listen=())
def matches(input_value: str):
    needle = input_value.lower()
    found = [name for name in NAMES if needle in name]
    imgui.text(f'{len(found)} of {len(NAMES)}')
    for name in found:
        imgui.text(name)


@gui
def pane(input_value: str):
    _, query = search_box(input_value, name='search')
    for text in SAVED:
        loaded, _ = draw_button(text, key=text, width=None)
        imgui.same_line()
        if loaded:
            query = text
    imgui.new_line()
    matches(query, name='matches', scroll=True)
    return query != input_value, query


@os_window
def search_box_keep_typing():
    with columns(tuple(KeepTyping.queries), sizes=KeepTyping.split or None, mins=200, padding=8) as panes:
        for side in KeepTyping.queries:
            with panes.cell(side):
                _, KeepTyping.queries[side] = pane(KeepTyping.queries[side], key=side)
        KeepTyping.split[:] = panes.sizes()
