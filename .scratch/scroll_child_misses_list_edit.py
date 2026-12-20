"""Repro: a view that wraps its height inside a scroll=True view misses an in-place list edit
while it is 0 high. Prints the body runs of the inner view after one append.

    .venv/bin/python .scratch/scroll_child_misses_list_edit.py
"""
import sys
sys.path.insert(0, 'tests')
from editor_host import Host
from meltygui import gui, imgui

RUNS = {}


@gui(height=40)
def adder(input_value: list, event=None):
    imgui.dummy(100, 40)
    if event.left_mouse_down():
        input_value.append(len(input_value))
        return True, input_value
    return False, input_value


@gui(height=None)              # wraps: 0 high while the list is empty
def inner(input_value: list, tag=''):
    RUNS[tag] = RUNS.get(tag, 0) + 1
    imgui.dummy(10, 10 * len(input_value))


@gui(scroll=True)
def box(input_value: list, tag=''):
    inner(input_value, name='inner', tag=tag, left=0.0, top=0.0, width=50.0)


@gui
def app(input_value: list, start=0.0):
    changed, _ = adder(input_value, name='adder', left=0.0, top=0.0, width=100.0)
    # `seen` starts in sight, `hidden` starts below the 200 high app and moves in after the edit.
    box(input_value, name='seen', tag='seen', left=0.0, top=50.0, width=100.0, height=40.0)
    top = 100.0 if input_value else 300.0
    box(input_value, name='hidden', tag='hidden', left=120.0, top=top, width=100.0, height=40.0)
    return changed, input_value


items = []
host = Host(app, input_value=items, left=0.0, top=0.0, width=300.0, height=200.0)
host.frame()
before = dict(RUNS)
host.frame((20, 20), True)
host.frame((20, 20), False)
host.frame()
host.frame()
print('items', items, 'inner body runs after the edit:', {k: RUNS.get(k, 0) - before.get(k, 0) for k in ('seen', 'hidden')})
host.close()
