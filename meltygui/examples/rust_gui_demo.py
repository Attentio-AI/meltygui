"""The four @gui bodies the prototype benchmarks bind to a native runtime.

tests/benchmark_gui_prototype.py, tests/benchmark_gui_full_app.py and
tests/test_gui_prototype_rendering.py call `make_views(decorate, counts)` with
`partial(_bind_native, runtime)` or `gui`, and feed them `sample_data(rows)`.
"""
from collections.abc import MutableMapping

import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.runtime.toggles import Tint


class ButtonState(DictConversion):
    def __init__(self):
        super().__init__()
        self.clicks = 0


def make_views(decorate, counts):
    """The same bodies, layout and work for every host the benchmarks compare."""
    gui = decorate
    views = {}

    @gui(height=26, events=('left_mouse_clicked',))
    def flat_button(input_value: str, draw_state=None, button_state: ButtonState = None,
                    left_mouse_clicked=None, mouse_pos=(-1, -1), **kwargs):
        counts[0] += 1
        left, top = imgui.get_cursor_screen_pos()
        width, height = draw_state.content_width, 26
        hovered = left <= mouse_pos[0] < left + width and top <= mouse_pos[1] < top + height
        dl = imgui.get_window_draw_list()
        color = Tint.checkbox_bg_hovered() if hovered else Tint.checkbox_bg()
        dl.add_rect_filled(left, top, left + width, top + height, color, 4)
        # Submit text through the current ImGui font/style stack, just like the
        # numeric labels. Keep the button's layout and event rectangle fixed.
        imgui.set_cursor_screen_pos((left + 9, top + 4))
        imgui.text(str(input_value))
        imgui.set_cursor_screen_pos((left, top))
        imgui.dummy(width, height)
        clicked = bool(left_mouse_clicked)
        if clicked:
            button_state.clicks += 1
        return clicked, input_value

    @gui(height=25)
    def draw_int(input_value: int, draw_state=None, label='', speed=1.0,
                 min_value=-100000, max_value=100000, editable=True, **kwargs):
        counts[0] += 1
        imgui.text(label)
        imgui.same_line(position=max(80, draw_state.content_width * .45))
        if not editable:
            imgui.text(str(input_value))
            return False, input_value
        imgui.push_item_width(max(50, draw_state.content_width * .5))
        try:
            changed, value = imgui.drag_int('##value', int(input_value), change_speed=speed,
                                           min_value=min_value, max_value=max_value)
            return changed, type(input_value)(value) if changed else input_value
        finally:
            imgui.pop_item_width()

    @gui(height=25)
    def draw_float(input_value: float, draw_state=None, label='', speed=.05,
                   min_value=-100000., max_value=100000., precision=3, editable=True, **kwargs):
        counts[0] += 1
        imgui.text(label)
        imgui.same_line(position=max(80, draw_state.content_width * .45))
        if not editable:
            imgui.text(str(input_value))
            return False, input_value
        imgui.push_item_width(max(50, draw_state.content_width * .5))
        try:
            changed, value = imgui.drag_float('##value', float(input_value), change_speed=speed,
                                             min_value=min_value, max_value=max_value,
                                             format=f'%.{precision}f')
            return changed, type(input_value)(value) if changed else input_value
        finally:
            imgui.pop_item_width()

    @gui()
    def draw_collection(input_value: object, draw_state=None, name='Values', expanded=True,
                        child_kwargs=None, mouse_pos=(-1, -1), **kwargs):
        counts[0] += 1
        child_kwargs = dict(child_kwargs or {})
        width = max(80, draw_state.content_width - 12)
        opened = getattr(draw_state, 'expanded', expanded)
        clicked, _ = views['flat_button'](
            f'{"▾" if opened else "▸"} {name} ({len(input_value)})', key='header',
            name=f'{name} header', width=width, mouse_pos=mouse_pos)
        if clicked:
            opened = not opened
            draw_state.expanded = opened
        if not opened:
            return False, input_value
        changed = False
        mutable = isinstance(input_value, (MutableMapping, list))
        items = input_value.items() if isinstance(input_value, MutableMapping) else enumerate(input_value)
        output = list(input_value) if isinstance(input_value, tuple) else input_value
        imgui.indent(10)
        try:
            for key, value in items:
                arguments = {**child_kwargs, 'key': key, 'name': str(key), 'label': str(key),
                             'width': width, 'mouse_pos': mouse_pos}
                if isinstance(value, (MutableMapping, list, tuple)):
                    child_changed, result = views['draw_collection'](value, **arguments)
                elif isinstance(value, int) and not isinstance(value, bool):
                    child_changed, result = views['draw_int'](value, **arguments)
                elif isinstance(value, float):
                    child_changed, result = views['draw_float'](value, **arguments)
                else:
                    imgui.text(f'{key}: {value}')
                    child_changed, result = False, value
                if child_changed:
                    output[key] = result
                    changed = True
        finally:
            imgui.unindent(10)
        if changed and not mutable and isinstance(input_value, tuple):
            output = type(input_value)(output)
        return changed, output if changed else input_value

    views.update(flat_button=flat_button, draw_int=draw_int, draw_float=draw_float,
                 draw_collection=draw_collection)
    return views


def sample_data(rows):
    return {f'Row {index:04d}': {'count': index, 'gain': index / 10.0} for index in range(rows)}
