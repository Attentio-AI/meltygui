"""Inspection views receive live inputs, calculations and observations from the selected view or drawing."""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_readers import Readers
from meltygui.core.styling.relative_style import style
from meltygui.model.inspect_stack_model import Group
from meltygui.model.inspect_state_model import presentation, usage_label
from meltygui.rust import draw_any
from meltygui.view.common.value_view import box


def _opening(fields, wide, tall):
    """Measure the visible stack in the popup's own style."""
    from meltygui.view.common.dict_view import ARROW, BAR, PAD, SPLIT, pitch

    shown = presentation(fields) if _renderer is draw_inspect else fields
    groups = [shown]
    width = 408.
    if isinstance(shown, Group) and shown:
        groups.append(shown[next(iter(shown))])
        if any(expression for _, _, expression in shown.index.values()):
            width = max(width, 528.)
        for entry in shown._fields.values():
            caption = entry.value.caption
            width = max(width, (imgui.core._box_text(caption).x + BAR + 6 * PAD) / (1 - SPLIT))
    for group in groups:
        for key in group:
            label = group.title(key, False) if isinstance(group, Group) else key
            size = imgui.core._box_text(label).x
            status = usage_label(group, key)
            if status:
                size += imgui.core._box_text(status).x + 2 * PAD
            width = max(width, (size + ARROW + 4 * PAD) / SPLIT)
    count = sum(map(len, groups))
    return min(wide, width, 680.), min(tall, max(144., (count + 1) * pitch(1)))


@gui
def draw_inspect(input_value: object = None):
    """Show the picked call above its callers. Value edits use the original bindings."""
    value = presentation(input_value)
    if isinstance(value, Group) and value:
        with style(margin=[0, (12, 0, 0, 0)], background=lambda parent, delta: parent + delta + -0.06006807):
            changed, _ = draw_any(value, key='stack')
    else:
        changed, _ = draw_any(value)
    return changed, input_value


_renderer = draw_inspect
_readers = Readers()


def inspect_gui(renderer):
    """Use renderer(fields) in inspection popups. None restores draw_inspect."""
    global _renderer
    if renderer is not None and not callable(renderer):
        raise TypeError('inspect_gui expects a callable or None')
    selected = draw_inspect if renderer is None else renderer
    if selected is not _renderer:
        _renderer = selected
        if _readers.found:
            _readers.wake()
    return renderer


def _current_renderer():
    # A change of renderer must wake the drawing that verifies its bindings.
    _readers.note()
    return _renderer


@gui
def _popup(input_value, event, cache, renderer, width=0., height=0.):
    inspection = cache._inspections.get(cache.graph.parent(cache.current))
    if inspection:
        # A custom renderer can write its mapping directly on any invocation.
        cache.with_callers(renderer is not draw_inspect or
                           (inspection.last_style is not None and inspection.drawing.ordinal == -1))
    event.keys()  # Keep focus inside the popup when a drag moves from a field to the background.
    box(imgui.get_window_draw_list(), width, height)
    renderer(input_value)
