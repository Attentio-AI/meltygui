"""A list: pick one of `options`, or several, from a scrolling column of rows.

    changed, job = draw_list(job, options=JOBS, label=title, search_text=query)
    changed, job = draw_list(job, options=JOBS, label=title, item=job_row)
    changed, jobs = draw_list([], options=JOBS)                     # a list: several, Shift-click toggles

The list owns the selection, scrolling, the keyboard (Up, Down, Page Up, Page Down, Home, End) and
which rows exist. A row is any `@gui` view `item(option, selected=False)` that returns
`(pressed, option)`; it is also passed `label=`, which it may ignore. Only the rows in sight are
declared, so 10,000 options cost what 20 do. Every row is as tall as the first one in sight
measures: wrap its height (`@gui(height=None)`). A control inside a row (a favorite star) takes its
own press, since a press goes to the innermost view that asks for it.

Identity: a row's key is its option's index in `options`, so filtering keeps each row's state and two
options with the same label stay apart. Keep `options` and `label` module constants: a tuple or
lambda built in the caller's body is a new argument on every run and filters again.

Levers: `BAR` (the scroll thumb's lane), the colours of `look(TINT)` (value_view.py).
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

TINT = SLATE                    # the tint the rows and the thumb are made from
BAR = 8.0                       # width of the scroll thumb's lane, right of the rows
STEPS = {glfw.KEY_DOWN: 1, glfw.KEY_UP: -1}


class Found:
    """Which options pass `search_text`, as indices into `options`: filtered again only when the
    options, the label or the text change."""

    def __init__(self):
        self.options = self.label = self.text = None
        self.labels = []
        self.shown = []

    def filter(self, options, label, text):
        """True when the shown rows changed, except on the first call: a launch keeps its saved scroll."""
        first = self.options is None
        if options is not self.options or label is not self.label:
            self.options, self.label, self.text = options, label, None
            self.labels = [label(option).casefold() for option in options]
        if text == self.text:
            return False
        self.text = text
        words = text.casefold().split()
        self.shown = [at for at, name in enumerate(self.labels) if all(word in name for word in words)]
        return not first


def select(value, choice, shift=False):
    """(changed, value) after a press on `choice`: a single value is replaced, a list is edited in
    place (a press replaces its members, Shift toggles one)."""
    if not isinstance(value, list):
        return choice != value, choice
    if shift:
        if choice in value:
            value.remove(choice)
        else:
            value.append(choice)
    elif value == [choice]:
        return False, value
    else:
        value[:] = [choice]
    return True, value


@gui(cursor=mouse_cursor.HAND, height=None, no_save=('shift',))
def draw_list_item(input_value: object, selected=False, label=str, shift=False,
                   width=0.0, height=0.0, canvas=None, draw_state=None, event=None):
    """The default row: its label, filled when selected. Returns (True, option) on a press."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)
    table = look(TINT)
    ink = imgui.get_window_draw_list()
    if selected:
        ink.add_rect_filled(0.0, 0.0, width, height, table.select, ROUND)
    elif event.is_hovered():
        ink.add_rect_filled(0.0, 0.0, width, height, table.field, ROUND)
    text = label(input_value)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_text(PAD, (height - imgui.core._box_text(text).y) * 0.5, table.text, text)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(scroll=True, no_save=('found', 'pitch'))
def draw_list(input_value: object, found: Found, options=(), label=str, search_text='', item=draw_list_item,
              pitch=0.0, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), draw_state=None, cache=None, event=None):
    """Returns (True, selection) in the run a row press or a key changes it. A single selection
    that is filtered out stays as it is."""
    # Asked on every run: a scroll declares the rows that came into sight, a key moves the selection.
    event.scrolled()
    keys = event.keys()
    multiple = isinstance(input_value, list)
    refiltered = found.filter(options, label, search_text)
    shown = found.shown
    pitch = pitch or box_row()
    lane = width - BAR
    top = scroll_offset[1]

    def chosen(option):
        return option in input_value if multiple else option == input_value

    # The keyboard moves from the selected row (the last member of a list) among the shown ones.
    changed, value = False, input_value
    if keys and shown:
        current = value[-1] if multiple and value else value
        at = next((n for n, index in enumerate(shown) if options[index] == current), -1)
        page = max(int(height // pitch) - 1, 1)
        for key, _ in keys:
            if key in STEPS:
                at = min(max(at + STEPS[key], 0), len(shown) - 1)
            elif key == glfw.KEY_PAGE_DOWN:
                at = min(at + page, len(shown) - 1)
            elif key == glfw.KEY_PAGE_UP:
                at = max(at - page, 0)
            elif key == glfw.KEY_HOME:
                at = 0
            elif key == glfw.KEY_END:
                at = len(shown) - 1
        if at >= 0:
            changed, value = select(value, options[shown[at]])
            # Scrolled so the row is in sight.
            if at * pitch < top:
                top = at * pitch
            elif (at + 1) * pitch > top + height:
                top = (at + 1) * pitch - height
    elif refiltered:
        # A new search starts at its top, or at the selection when it is among the results.
        at = next((n for n, index in enumerate(shown) if chosen(options[index])), 0)
        top = max(min(at * pitch, len(shown) * pitch - height), 0.0)
    if top != scroll_offset[1]:
        draw_state.scroll_offset = (scroll_offset[0], top)

    # The rows in sight, keyed by their index in `options`. The first one measures the pitch.
    first = int(top // pitch)
    for at in range(first, min(first + int(height // pitch) + 2, len(shown))):
        option = options[shown[at]]
        pressed, _, row = item(option, key=shown[at], selected=chosen(option), label=label,
                               left=0.0, top=at * pitch, width=lane, height=None, return_extras=True)
        if at == first and row.height and row.height != pitch:
            draw_state.pitch = row.height
            cache.wake_next(cache.current)
        if pressed:
            edited, value = select(value, option, getattr(row, 'shift', False))
            changed = changed or edited
    if shown:
        end(None, name='end', left=0.0, top=(len(shown) - 1) * pitch, width=1.0, height=pitch)

    # The thumb: where the rows in sight are among all of them. Drawn by the viewport, so it stays put.
    reach = len(shown) * pitch - height
    if reach > 0:
        size = max(height * height / (reach + height), 24.0)
        at = (height - size) * min(top / reach, 1.0)
        imgui.get_window_draw_list().add_rect_filled(width - BAR + 2.0, at, width - 2.0, at + size, look(TINT).outline, 3.0)
    return changed, value


@gui(listen=())
def end(input_value):
    """Nothing: its place is the last row, which gives the list its scroll range."""
