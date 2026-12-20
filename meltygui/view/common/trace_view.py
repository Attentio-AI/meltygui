"""A trace: the chosen curves over an inclusive step span, a cursor to scrub and their exact values.

    _, step = draw_trace(step, series=chosen, span=(lo, hi))

Press or drag on the curves to pick a step. Shift+press or Shift+drag places a reference step
instead: the values then show each curve's change since it. Shift+click on the reference or Escape
removes it. With the curves clicked, Left and Right move one step (Shift: JUMP), Home and End go to
the ends of the span. The field above the values takes a typed
step. The returned step is an int; a scrub keeps it inside the span, a typed one is as typed.

The curves (curves_view.py) take no step, so a scrub redraws only the cursor and the values
(readout_view.py). Levers: SIDE and MINS for the columns, the cursor's look in `scrub`.
"""
import math

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_layout_prototype import columns
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.curves_view import Plot, bounds, draw_curves, extent, ink
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.value_view import SLATE, draw_int, look

SIDE = 330.                     # starting width of the values column
MINS = (160., 140.)             # least width of the curves and the values
JUMP = 10                       # steps a Shift+arrow moves
DOT = 4.                        # radius of a curve's dot at the cursor
RING = 1.5                      # its outline, in the text colour, so it shows on its own curve
BACK = (.07, .08, .1, .9)       # behind the step label
BAND = (.5, .6, .8, .07)        # between the reference step and the cursor


class Trace:
    """What the curves are drawn from, kept by identity while the caller's content stays the same:
    a fresh dict or span tuple each frame then redraws nothing but the cursor."""

    def __init__(self):
        self.series = {}
        self.marks = ()
        self.span = (0, -1)
        self.extent = (0., 1.)

    def settle(self, series, span):
        series = series or {}
        marks = tuple((name, id(values), len(values)) for name, values in series.items())
        shown = bounds(series, span)
        if marks != self.marks:
            self.series, self.marks = dict(series), marks
        elif shown == self.span:
            return
        self.span, self.extent = shown, extent(self.series, *shown)


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('grab',))
def scrub(input_value: tuple = (0, None), series=None, span=None, extent=None, grab=None,
          width=0., height=0., event=None, draw_state=None):
    """The cursor over the curves and the gestures that move the step and the reference step.
    Returns (changed, (step, pin)); pin None is no reference."""
    pressed, dragged, typed = event.left_mouse_down(), event.left_mouse_drag(), event.keys()
    released = event.left_mouse_up()
    lo, hi = span
    plot = Plot(width, height, lo, hi, *extent)
    event.reach(plot.x0, plot.y0, plot.x1, plot.y1)     # the INSET around stays the dividers' and the window's
    step, pin = input_value
    if hi >= lo:
        if pressed:
            at = plot.step(event.x)
            grab = draw_state.grab = 'pin' if event.shift else 'step'
            if grab == 'pin':
                pin = None if at == pin else at
        if grab == 'pin' and dragged:
            pin = plot.step(event.x)
        elif grab == 'step' and (pressed or dragged):
            step = plot.step(event.x)
        if released:
            draw_state.grab = None
        for key, mods in typed:
            jump = JUMP if mods & glfw.MOD_SHIFT else 1
            if key == glfw.KEY_LEFT:
                step = max(lo, min(hi, step - jump))
            elif key == glfw.KEY_RIGHT:
                step = max(lo, min(hi, step + jump))
            elif key == glfw.KEY_HOME:
                step = lo
            elif key == glfw.KEY_END:
                step = hi
            elif key == glfw.KEY_ESCAPE:
                pin = None
    imgui.dummy(width, height)
    table = look(SLATE)
    ink_list = imgui.get_window_draw_list()
    ink_list.push_clip_rect(0., 0., width, height, True)
    if pin is not None and lo <= pin <= hi:
        p = plot.x(pin)
        if lo <= step <= hi:
            ink_list.add_rect_filled(min(p, plot.x(step)), plot.y0, max(p, plot.x(step)), plot.y1, BAND)
        ink_list.add_line(p, plot.y0, p, plot.y1, (*table.dim[:3], .5), 1.)
    if not lo <= step <= hi:
        ink_list.pop_clip_rect()
        return (step, pin) != input_value, (step, pin)
    x = plot.x(step)
    ink_list.add_line(x, plot.y0, x, plot.y1, (*table.text[:3], .55), 1.)
    for name, values in series.items():
        if step < len(values) and math.isfinite(value := float(values[step])):
            y = plot.y(value)
            ink_list.add_circle_filled(x, y, DOT, ink(name))
            ink_list.add_circle(x, y, DOT, (1., 1., 1., .9), 0, RING)
    label = str(step)
    size = imgui.core._box_text(label)
    left = x + 4. if x + 8. + size.x < width else x - 8. - size.x
    ink_list.add_rect_filled(left, 0., left + size.x + 4., size.y, BACK, 3.)
    ink_list.add_text(left + 2., 0., table.text, label)
    ink_list.pop_clip_rect()
    return (step, pin) != input_value, (step, pin)


@gui
def values(input_value: int = 0, series=None, against=None):
    """The step field over the readout: one view, since every view called in a cell takes the cell."""
    typed, step = draw_int(input_value, name='step')
    draw_readout(series, step=step, against=against, name='readout')
    return typed, step


@gui(no_save=('trace',))
def draw_trace(input_value: int = 0, series=None, span=None, pin=None, trace=None, split=None, draw_state=None):
    """Compare `series` (name -> floats) over the inclusive `span` (lo, hi), None for every step.
    `pin` is the reference step the values show the change since; omitted, Shift+press sets it.
    Returns (changed, step)."""
    if trace is None:
        trace = draw_state.trace = Trace()
    if split is None:
        split = draw_state.split = []
    trace.settle(series, span)
    step = input_value
    with columns(('curves', 'values'), sizes=split or (None, SIDE), mins=MINS, padding=0) as panes:
        with panes.cell('curves'):
            draw_curves(trace.series, span=trace.span, extent=trace.extent, name='curves', left=0., top=0.)
            _, (step, mark) = scrub((step, pin), series=trace.series, span=trace.span, extent=trace.extent,
                                    name='scrub', left=0., top=0.)
            if mark != pin:
                pin = draw_state.pin = mark
        with panes.cell('values'):
            _, step = values(step, series=trace.series, against=pin, name='values')
        split[:] = panes.sizes()
    return step != input_value, step
