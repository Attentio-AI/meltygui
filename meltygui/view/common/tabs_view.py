"""Pages with local selection and a tab strip for editing a caller's selection."""
from contextlib import ExitStack, contextmanager
from functools import lru_cache

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_layout_prototype import _page, columns
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, ROUND, box_row

GAP = 2.0
INSET = 1.5 * PAD
EXTRA_HEIGHT = 6.0


@gui(width=None, height=None, cursor=mouse_cursor.HAND, no_save=('shift',))
def draw_tab(input_value: str, selected=False, width=0.0, height=0.0, canvas=None, event=None,
             draw_state=None, shift=False):
    """One tab in draw_tabs. Returns (pressed, label). Style it with the (draw_tabs, draw_tab) selector."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift

    text = imgui.core._box_text(input_value)
    if canvas.width is None:
        width = min(width, text.x + 2 * INSET)
    if canvas.height is None:
        height = min(height, box_row() + EXTRA_HEIGHT)
    imgui.dummy(width, height)

    label = (-0.470364195882861, 0.962515999033724, 1.63533368624495, 1.)
    ink = imgui.get_window_draw_list()
    fill = (.026244, .037908, .0486, 1.) if event.is_hovered() else (.013396, .022372, .0306, 1.)
    if selected:
        fill = (.19734667, .40742667, .6, .4)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, width, height, fill, ROUND, imgui.DRAW_ROUND_CORNERS_TOP)
    ink.add_text(max(INSET, (width - text.x) * 0.5), (height - text.y) * 0.5, label, input_value)
    ink.pop_clip_rect()
    return pressed, input_value


def fit(choices, width):
    """In a single fixed row, leave short tabs intact and divide the remaining space among long ones."""
    widths = [imgui.core._box_text(text).x + 2 * INSET for text, _ in choices]
    room = width - GAP * (len(widths) - 1)
    if sum(widths) <= room:
        return None
    for i, size in enumerate(sorted(widths)):
        share = room / (len(widths) - i)
        if size > share:
            return [max(1.0, min(w, share)) for w in widths]
        room -= size


class _Pages(tuple):
    """A page strip always shows one of the available pages."""

    def current(self, selected):
        if not self:
            return selected
        if not isinstance(selected, list):
            return [selected if selected in self else self[0]]
        if selected and all(label in self for label in selected):
            return selected
        return [label for label in selected if label in self] or [self[0]]


@gui(height=None)
def draw_tabs(input_value: object = None, options=(), label=str, width=0.0, height=0.0, canvas=None):
    """Pick a value from a sequence or a {caption: value} mapping. Returns (changed, selection).
    Use label= to name sequence items. A list selection is edited in place. Shift-click toggles one item.
    A missing selection stays unchanged until a press. Use width=None to wrap the strip.
    Tabs flow onto new rows as needed. A fixed height keeps them on one row."""
    choices = entries(options, label)
    current = options.current(input_value) if isinstance(options, _Pages) else input_value
    multiple = isinstance(current, list)
    changed, value = current is not input_value, current
    tall = height if canvas.height is not None else None
    widths = fit(choices, width) if tall is not None else None
    seen = {}
    for i, (text, choice) in enumerate(choices):
        selected = choice in current if multiple else choice == current
        # Rebuilding equal options must keep the tab that received the press.
        key = choice if type(choice) in (str, int) else text
        count = seen.get(key, 0)
        seen[key] = count + 1

        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            if tall is not None or imgui.core._box_text(text).x + 2 * INSET <= room:
                imgui.same_line(spacing=GAP)
        wide = widths[i] if widths else None
        pressed, _, tab = draw_tab(text, selected=selected, key=(key, count),
                                   width=wide, height=tall, return_extras=True)
        if not pressed:
            continue
        if not multiple:
            if selected:
                continue
            value = choice
        elif not tab.shift:
            if selected and len(value) == 1:
                continue
            value[:] = [choice]
        elif selected:
            if len(value) == 1 and isinstance(options, _Pages):
                continue
            value.remove(choice)
        else:
            value.append(choice)
        changed = True
    return changed, value


@lru_cache
def _pages(labels):
    """Keep the strip's input stable while the page changes."""
    if len(set(labels)) != len(labels):
        raise ValueError('tab labels must be unique')
    return _Pages(labels)


class _PageColumn:
    """Testing a selected flag starts its branch in the matching column."""

    def __init__(self, active, pane, strip, label):
        self.active = active
        self.pane = pane
        self.strip = strip
        self.label = label

    def __bool__(self):
        self.active.close()
        self.active.enter_context(self.pane)
        self.active.enter_context(_page(self.strip, self.label))
        return True


@contextmanager
def tabs(*labels: str, key=None):
    """Test each page with its own if. Shift-click to compare pages in resizable columns.

    with tabs("Edit", "Preview") as (edit, preview):
        if edit:
            draw_editor(source)
        if preview:
            draw_preview(source)
    """
    identity = {} if key is None else {'key': key}
    _, selected, strip = draw_tabs(options=_pages(labels), return_extras=True, **identity)

    if not labels or len(selected) == 1:
        current = selected[0] if labels else None
        with _page(strip, current):
            yield tuple(label == current for label in labels)
        return

    visible = tuple(label for label in labels if label in selected)
    panes = columns(visible, key=('tabs', strip._peek('unique'), visible))
    with ExitStack() as active:
        pages = {label: _PageColumn(active, pane, strip, label) for label, pane in zip(visible, panes)}
        yield tuple(pages.get(label, False) for label in labels)
