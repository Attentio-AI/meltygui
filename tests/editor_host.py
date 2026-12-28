"""A hidden-window host for `@gui` views in tests and benchmarks: the frame
loop of gui_window_prototype.py without a surface."""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_window_prototype import _GuiWindow


class Host:
    def __init__(self, view, **arguments):
        from conftest import _ensure_gl_context
        _ensure_gl_context()
        self.io = io = imgui.get_io()
        io.mouse_pos = (-100, -100)
        for i in range(len(io.mouse_down)):
            io.mouse_down[i] = False
        for i in range(len(io.keys_down)):
            io.keys_down[i] = False
        io.key_ctrl = io.key_alt = io.key_shift = io.key_super = False
        io.mouse_wheel = io.mouse_wheel_horizontal = 0
        # The editor reads its colours from the theme: give the bare test host one.
        from meltygui.core.melty import Melty
        from meltygui.core.styling.style_core import ImGuiStyleManager
        self.style = Melty.style_manager
        if not isinstance(self.style, ImGuiStyleManager):
            Melty.style_manager = ImGuiStyleManager()
        self.window = _GuiWindow()
        self.cache = self.window.cache
        self.view, self.arguments = view, arguments
        self.result = None
        self.adopt = True          # False: a caller that keeps passing the value it started with
        self.frame()

    def frame(self, position=None, down=None, keys=(), text='', wheel=0., resizing=False, **arguments):
        """One frame: optional pointer state, key presses [(key, mods)], typed text. `resizing`: the
        window has a new size in this frame (_GuiWindow.draw)."""
        io, cache = self.io, self.cache
        self.arguments.update(arguments)
        io.delta_time = 1 / 60
        if position is not None:
            io.mouse_pos = position
        if down is not None:
            io.mouse_down[0] = down
        io.mouse_wheel = wheel
        for item in keys:
            cache.imgui_input.key(*item)
        for char in text:
            cache.imgui_input.character(ord(char))
        token = _window.set(self.window)
        self.window.native.begin_frame(scope=('test', 'editor'), width=io.display_size[0], cache=cache)
        try:
            with cache.capture_frame():
                if not cache.process_host_input(resizing=resizing):
                    cache.flush()
                with cache.frame():
                    self.result = self.view(**self.arguments)
                cache.flush()
        finally:
            self.window.native.end_frame()
            _window.reset(token)
        # As an immediate mode caller does: a returned edit is the value passed from the next frame on.
        if self.adopt and isinstance(self.result, tuple) and self.result[0] and 'input_value' in self.arguments:
            self.arguments['input_value'] = self.result[1]
        return self.result

    @property
    def top_inspection(self):
        return self.cache._inspections[self.cache.focus.stack[-1].parent]

    def field(self, view, *path):
        """Find a collection control by its keys, even when two values or labels coincide."""
        from meltygui.core.rendering._gui_native import Identities

        from meltygui.core.rendering.gui_prototype import _renderer_name
        from meltygui.view.common.dict_view import named

        key = ''
        for part in path:
            key = named(key, part)
        cache, ids = self.cache, Identities()
        for node, (_, _, func) in cache.records.items():
            if func.__name__ != view:
                continue
            parent = cache.graph.parent(node)
            if not parent or cache.records[parent][2].__name__ != 'draw_collection':
                continue
            ids.enter(cache.uniques[parent])
            unique = ids.resolve(ids.renderer(_renderer_name(func)), key=key, keyed=True)
            ids.leave(False)
            if unique == cache.uniques[node]:
                return node
        raise AssertionError(f'No {view} for {path}')

    def click(self, x, y, count=1):
        for _ in range(count):
            self.frame((x, y), True)
            self.frame((x, y), False)

    def close(self):
        from meltygui.core.melty import Melty
        Melty.style_manager = self.style
        self.window.close()
