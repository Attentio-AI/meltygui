"""Inspection views receive the editable Source mapping from the drawing call."""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_readers import Readers
from meltygui.model.inspect_state_model import presentation
from meltygui.rust import draw_any
from meltygui.view.common.value_view import SLATE, box, look


@gui
def draw_inspect(input_value: object = None):
    """Draw the editable inputs and calculations from derivatives()."""
    changed, _ = draw_any(presentation(input_value))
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


@gui
def _popup(input_value, cache, event, width=0., height=0.):
    cache.with_callers()
    event.keys()  # Keep focus inside the popup when a drag moves from a field to the background.
    _readers.note()
    box(imgui.get_window_draw_list(), look(SLATE), width, height)
    _renderer(input_value)
