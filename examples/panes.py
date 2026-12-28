"""Drag a divider or a tile corner. Open a second scope and adjust the signal."""
from math import cos, sin, tau

from meltygui import LiveDict, columns, gui, imgui, os_window, rows, save, tabs
from meltygui.rust import draw_button, draw_float, draw_tiles


@save
class Signal:
    values = LiveDict({"Cycles": 2.0, "Gain": 0.75})


@gui
def controls(input_value: dict):
    for name in ("Cycles", "Gain"):
        imgui.text(name)
        changed, value = draw_float(Signal.values[name], key=name)
        if changed:
            Signal.values[name] = value


@gui
def scope(input_value: dict, curve=sin, width=0., height=0.):
    cycles, gain = Signal.values["Cycles"], Signal.values["Gain"]
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0, 0, width, height, (0.02, 0.05, 0.09), 8)
    ink.add_line(0, height / 2, width, height / 2, (0.09, 0.21, 0.24))
    steps = max(1, int(width / 2))
    previous = None
    for i in range(steps + 1):
        t = i / steps
        point = width * t, height * (1 - gain * curve(tau * cycles * t)) / 2
        if previous is not None:
            ink.add_line(*previous, *point, (0.16, 1.2, 0.83), 2)
        previous = point


VIEWS = (scope, controls)


@os_window
def panes(tree: dict, detached=False, draw_state=None):
    def closed(surface):
        draw_state.detached = False

    open_scope, _ = draw_button("Open scope", width=None)
    if open_scope:
        draw_state.detached = True
    if draw_state.detached:
        scope(name="Scope", os_window=True, on_close=closed, open_requested=open_scope,
              initial={"width": 480, "height": 280})

    with tabs("Panes", "Tiles") as (fixed, tiles):
        if fixed:
            settings, plots = columns(210, ..., mins=(120, 180))
            with settings:
                controls()
            with plots:
                sine, cosine = rows(2, mins=100)
                with sine:
                    scope()
                with cosine:
                    scope(curve=cos)
        if tiles:
            draw_tiles(tree, views=VIEWS)
