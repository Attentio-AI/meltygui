"""A hidden GL window that runs one @gui view a frame at a time, as tests/editor_host.py does for
the framework's own tests. Needs a desktop session (run on a reserved desktop)."""
import gc

import meltygui_imgui as imgui
import pytest

_gl = None


def gl():
    global _gl
    if _gl is None:
        import glfw
        from meltygui_imgui.integrations.glfw import GlfwRenderer
        from meltygui.core.windowing.glfw_utils import apply_opengl_context_hints
        if not glfw.init():
            pytest.skip('no desktop session for a GL window')
        glfw.window_hint(glfw.VISIBLE, False)
        apply_opengl_context_hints()
        window = glfw.create_window(800, 600, 'codex_chat test', None, None)
        glfw.make_context_current(window)
        imgui.set_current_context(imgui.create_context())
        _gl = window, GlfwRenderer(window)
        io = imgui.get_io()
        io.display_size = (800, 600)
    return _gl


class Host:
    def __init__(self, view, **arguments):
        gl()
        from meltygui.core.melty import Melty
        from meltygui.core.rendering.gui_window_prototype import _GuiWindow
        from meltygui.core.styling.style_core import ImGuiStyleManager
        self.io = io = imgui.get_io()
        io.mouse_pos = (-100, -100)
        for i in range(len(io.mouse_down)):
            io.mouse_down[i] = False
        self.style = Melty.style_manager
        if not isinstance(self.style, ImGuiStyleManager):
            Melty.style_manager = ImGuiStyleManager()
        self.window = _GuiWindow()
        self.cache = self.window.cache
        self.view, self.arguments, self.result = view, arguments, None
        self.frame()

    def frame(self, position=None, down=None, keys=(), text='', wheel=0., **arguments):
        from meltygui.core.rendering.gui_prototype import _window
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
        self.window.native.begin_frame(scope=('test', 'codex_chat'), width=io.display_size[0], cache=cache)
        try:
            with cache.capture_frame():
                if not cache.process_host_input():
                    cache.flush()
                with cache.frame():
                    self.result = self.view(**self.arguments)
                cache.flush()
        finally:
            self.window.native.end_frame()
            _window.reset(token)
        if isinstance(self.result, tuple) and self.result[0] and 'input_value' in self.arguments:
            self.arguments['input_value'] = self.result[1]
        return self.result

    def click(self, x, y):
        self.frame((x, y), True)
        self.frame((x, y), False)

    def close(self):
        from meltygui.core.melty import Melty
        Melty.style_manager = self.style
        self.window.close()
        self.window = self.cache = None
        gc.collect()        # here, not in a later collection on a framework thread (native state is unsendable)
