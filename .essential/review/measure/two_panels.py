"""Two instances of one panel reuse both the value object and local key."""
from collections import Counter
import json
import sys

from editor_host import Host
from meltygui import gui
case = sys.argv[1]
if case == 'F13':
    from meltygui.core.rendering.gui_parts import where
else:
    from meltygui.core.rendering.gui_shown import shown
counts = Counter()
data = {"temperature": 23}
observations = {}


@gui
def thermometer(input_value):
    counts["subject"] += 1


@gui
def label(input_value, side=''):
    counts[side] += 1
    if case == "F13":
        coords = [(item.x, item.y) for item in where(input_value, thermometer)]
    elif case == "F14":
        try:
            item = shown(thermometer, "same")
            coords = [tuple(item.rect[:2])] if item else []
        except Exception as ex:
            observations[side] = f"{type(ex).__name__} {ex}"
            raise
    else:
        coords = [(item.left, item.top) for item in shown(input_value, thermometer)]
    observations[side] = coords


@gui
def panel(input_value, side='', x=25.):
    thermometer(input_value, key="same", left=x, top=6., width=72., height=50.)
    label(input_value, side, name="caption", left=150., top=6., width=80., height=50.)


@gui
def page(input_value, second=True, first=True, shift=0.):
    if first:
        panel(data, "top", key="A", left=0., top=0., width=300., height=80.)
    if second:
        panel(data, "bottom", x=25.+shift, key="B", left=0., top=100., width=300., height=80.)


h = Host(page, input_value=None, name="page", left=0., top=0., width=500., height=300.)
out = {}
try:
    for name, args in [("both", {}), ("move second", dict(shift=20.)), ("remove first",dict(first=False)), ("restore",dict(first=True))]:
        for _ in range(4):
            h.frame(**args)
        out[name] = {k:v for k,v in observations.items() if k!="top" or args.get("first", True)}
    n = sum(counts.values())
    for _ in range(12):
        h.frame()
    out["idle"] = sum(counts.values())-n
    out["bodies"] = counts
    print(json.dumps(out))
finally:
    h.close()
