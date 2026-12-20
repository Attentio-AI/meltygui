"""Smallest example: a child that edits its list in place and returns (True, list), as the view guide
asks, makes its parent run again on the next frame, though the parent already ran with the edited
list in the frame the edit was made. A child that returns a press without a list does not.

    cd tests && ../.venv/bin/python repro_in_place_rerun.py

Prints the views that ran on the press, release and idle frames. The release frame runs `toggle`
for the release itself, which it asked about. Expected beyond that: nothing. Seen: `parent` runs
again (retained_gui_prototype.py `_propagate` invalidates the list for every view that receives it).
"""
from collections import Counter

from editor_host import Host
from meltygui import gui, imgui


@gui(width=60., height=20.)
def toggle(input_value: list, event=None):
    imgui.dummy(60., 20.)
    if event.left_mouse_down():
        input_value.append(len(input_value))
        return True, input_value
    return False, input_value


@gui(width=200., height=100.)
def parent(input_value: list):
    return toggle(input_value, name='toggle', left=0., top=0.)


host = Host(parent, input_value=[], left=0., top=0.)
host.frame()
executor, cache = host.cache.executor, host.cache
for label, args in (('press', ((10., 10.), True)), ('release', ((10., 10.), False)), ('idle', ())):
    before = executor.runs
    host.frame(*args)
    print(label, dict(Counter(r[2].__name__ for n, r in cache.records.items() if executor.ran_since(n, before))))
host.close()
