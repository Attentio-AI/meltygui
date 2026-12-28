"""Inspection views receive live inputs, calculations and observations from the selected view or drawing."""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_readers import Readers
from meltygui.model.inspect_state_model import presentation
from meltygui.model.source_binding_model import Bindings
from meltygui.rust import draw_any
from meltygui.view.common.value_view import box


def _expanded(fields):
    """Open the style parameters on first use. Subsequent flips belong to the collection."""
    if isinstance(fields, Bindings):
        for key in fields:
            if key == 'style' or key.startswith('style '):
                group = fields[key]
                if isinstance(group, Bindings):
                    yield (key,), len(group)
                    for name in group:
                        if name.startswith('effect') and isinstance(group[name], Bindings):
                            yield (key, name), len(group[name])


def _background(fields):
    if isinstance(fields, Bindings) and 'background' in fields._fields:
        from meltygui.model.inspect_fill_model import _Background
        for key, field in fields._fields.items():
            if isinstance(field, _Background):
                return key


@gui
def _picker(input_value: Bindings, name_of_fill='', through='', draw_state=None):
    from meltygui.rust import draw_color_picker, draw_dropdown
    from meltygui.view.common.value_view import PAD

    field = input_value._fields[name_of_fill]
    imgui.set_cursor_pos((PAD, PAD))
    imgui.text('Background')
    imgui.set_cursor_pos_x(0.)
    if len(field.choices) > 1:
        if through not in field.choices and through != 'all':
            through = field.through or 'all'
        picked, through = draw_dropdown(through, choices=field.options(), height=None)
        if picked:
            draw_state.through = through
        field.through = through
    edited, color = draw_color_picker(field.value)
    if edited:
        input_value[name_of_fill] = color
    return edited, input_value


@gui
def _adjust(input_value: Bindings, name_of_fill='', width=0., height=0.):
    # Keep the picker a single control. Changing the pane axis during a resize drops the drag.
    if width >= 520.:
        edited, _ = _picker(input_value, name_of_fill=name_of_fill, width=240.)
        imgui.same_line()
    else:
        edited, _ = _picker(input_value, name_of_fill=name_of_fill, height=height * .62)
    changed, _ = _parameters(input_value, name_of_fill)
    return changed or edited, input_value


@gui
def draw_inspect(input_value: object = None):
    """Show the inspected values and route edits through their owners."""
    key = _background(input_value)
    if key is not None and input_value._editable(key):
        return _adjust(input_value, name_of_fill=key)
    return _parameters(input_value)


def _parameters(input_value, omit=None):
    value = presentation(input_value, omit)
    paths = [path for path, _ in _expanded(value)]
    if paths:
        from meltygui.view.common.dict_view import Tree
        tree = Tree()
        tree.flipped = paths
        changed, _ = draw_any(value, initial={'tree': tree})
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


@gui
def _popup(input_value, event, cache, width=0., height=0.):
    inspection = cache._inspections.get(cache.graph.parent(cache.current))
    if inspection and inspection.last_style is not None and inspection.drawing.ordinal == -1:
        cache.with_callers()
    event.keys()  # Keep focus inside the popup when a drag moves from a field to the background.
    _readers.note()
    box(imgui.get_window_draw_list(), width, height)
    _renderer(input_value)
