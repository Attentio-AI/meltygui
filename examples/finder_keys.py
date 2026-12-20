"""Experiment: walk the matches from the search field with Up and Down, never leaving the keys.

    .venv/bin/python examples/finder_keys.py

Type `ana`, press Down a few times and watch the record follow; keep typing to narrow, Up to go
back. Same people as examples/finder.py, which stays the comparison. Everything new is in this
file: `steer` is draw_str's field with Up and Down taken out, `keyed_finder` is draw_finder
composed from finder_view's own parts with the nudge applied.
"""
import random

import meltygui.core.windowing.window_constants as glfw
from meltygui import columns, gui, imgui, os_window, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_any
from meltygui.view.common.finder_view import GAP, Index, counted, matches, tally
from meltygui.view.common.value_view import PAD, SLATE, Field, box, high, look

FIRST = ('Ana', 'Ben', 'Chloe', 'Dmitri', 'Eun-ji', 'Farah', 'Gus', 'Hana', 'Ivo', 'June', 'Kofi', 'Lena')
LAST = ('Silva', 'Okafor', 'Novak', 'Tanaka', 'Haddad', 'Berg', 'Moreau', 'Kowalski')
CITIES = ('Lisbon', 'Lagos', 'Prague', 'Osaka', 'Beirut', 'Oslo', 'Lyon', 'Krakow')
draw = random.Random(7)
PEOPLE = {f'p{n:04}': {'name': f'{draw.choice(FIRST)} {draw.choice(LAST)}', 'city': draw.choice(CITIES),
                       'born': draw.randint(1940, 2010)} for n in range(5000)}


def name(person):
    return person['name']


STEPS = {glfw.KEY_DOWN: 1, glfw.KEY_UP: -1}


@gui(cursor=mouse_cursor.TEXT, no_save=('field',), height=None)
def steer(input_value: str, field=None, nudge=0, width=0.0, height=0.0, canvas=None, draw_state=None,
          cache=None, event=None):
    """A search field. Returns (changed, query); `nudge` counts the Down presses less the Up ones."""
    height = high(height, canvas)
    value, was, moved = input_value, field, nudge
    pressed, text = event.keys(), event.text()
    if event.focus_lost() or field is not None and field.node != cache.current:
        field = None
    elif field is not None and value != field.gave:
        field.load(value)
    if field is None and event.left_mouse_down():
        field = Field(value, cache.current, whole=False)
    if field is not None:
        field.pointer(event)
        nudge += sum(STEPS.get(key, 0) for key, _ in pressed)
        rest = [(key, mods) for key, mods in pressed if key not in STEPS]
        if rest or text:
            done = field.typed(rest, text)
            value = field.gave = field.first if done == 'drop' else field.text
            if done == 'drop':
                field = None
    if field is not was or nudge != moved:
        draw_state.field, draw_state.nudge = field, nudge
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    y = box(ink, table, width, height)
    if field is not None:
        field.paint(ink, table, width, height, y)
    else:
        ink.push_clip_rect(0.0, 0.0, width - PAD, height, True)
        ink.add_text(PAD, y, table.text, value)
        ink.pop_clip_rect()
    return value != input_value or nudge != moved, value


@gui(no_save=('index',))
def keyed_finder(input_value=None, options=(), label=str, query='', seen=0, index=None, width=0.0,
                 height=0.0, canvas=None, draw_state=None):
    if index is None or index.stale(options, label):
        index = draw_state.index = Index(options, label)
    total = len(index.rows)
    room = imgui.core._box_text(counted(total, total, True)).x + PAD
    _, typed, field = steer(query, name='query', width=max(width - room - GAP, 1.0), return_extras=True)
    shown = index.search(typed)
    value, step = input_value, field.nudge - seen
    if step and len(shown):
        at = index.where(shown, value)
        at = min(max(at + step if at >= 0 else 0, 0), len(shown) - 1)
        value = index.rows[shown[at]][0]
    if (typed, field.nudge) != (query, seen):
        query = draw_state.query = typed
        draw_state.seen = field.nudge
    imgui.same_line(spacing=GAP)
    tally(counted(len(shown), total, query), width=room)
    imgui.dummy(0.0, GAP)
    _, value = matches(value, index=index, shown=shown, query=query,
                             height=None if canvas.height is None else 1e8)
    return value != input_value, value


@save
class Steered:
    id = None


@os_window(name='Finder keys', app_id='meltygui-finder-keys', width=760, height=560)
def finder_keys(split: list):
    with columns(('find', 'record'), sizes=split or (360, None)) as panes:
        with panes.cell('find'):
            _, Steered.id = keyed_finder(Steered.id, options=PEOPLE, label=name)
        with panes.cell('record'):
            draw_any(PEOPLE.get(Steered.id, {}), name='record')
        split[:] = panes.sizes()
