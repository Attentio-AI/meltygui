"""Tabs for the open documents: press one to switch, press the cross after the current one to close it.

    _, Notes.current = draw_switcher(Notes.current, options=Notes.open, label=title)

`options` is the caller's list of IDs and closing removes the current one from it in place, so the
IDs, not their captions, tell tabs apart: two notes may share a title. The look is draw_tab's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.tabs_view import GAP, INSET, draw_tab

CLOSE = f''        # Font Awesome "times"


def span(text):
    return imgui.core._box_text(text).x + 2 * INSET


@gui(height=None)
def draw_switcher(input_value: object = None, options=(), label=str, width=0.0, cache=None):
    """Switch between the IDs in `options` and close the current one. Returns (changed, current).
    `label` names an ID. Closing removes it from the `options` list in place and selects its
    right neighbour, or the left one at the end, or None when none is left."""
    changed, value = False, input_value
    closing = False
    for i, (text, choice) in enumerate(entries(options, label)):
        current = choice == input_value
        need = span(text) + (span(CLOSE) if current else 0.0)
        if i and need <= width - imgui.get_item_rect_max().x - GAP:
            imgui.same_line(spacing=GAP)
        key = choice if type(choice) in (str, int) else i
        pressed, _ = draw_tab(text, selected=current, key=key)
        if pressed and not current:
            changed, value = True, choice
        if current:
            imgui.same_line(spacing=0.0)
            closing, _ = draw_tab(CLOSE, selected=True, name='close')
    if closing:
        at = options.index(input_value)
        del options[at]
        value = options[min(at, len(options) - 1)] if options else None
        cache.invalidate(options)       # the caller's other readers of the list
        changed = True
    return changed, value
