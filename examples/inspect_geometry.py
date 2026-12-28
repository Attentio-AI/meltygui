"""Standalone ImGui picking demo. Right-click to see this file's frames and read-only locals.
For editable inputs in an ordinary @gui view, see examples/inspect_mixer.py.
"""
from pathlib import Path

import glfw
import meltygui_imgui as imgui
from drawing_inspector import Inspector
from meltygui_imgui.integrations.glfw import GlfwRenderer
from OpenGL import GL


def draw_inspector(operation, caller):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (10, 5))
    imgui.text_colored(operation + '()', .42, .88, .79)
    imgui.dummy(226, 0)
    frame = caller
    while frame.f_code.co_filename == __file__:
        imgui.separator()
        imgui.text(frame.f_code.co_name + '()')
        imgui.same_line()
        imgui.text_disabled(f'line {frame.f_lineno}')
        for key, value in frame.f_locals.items():
            if key != '_' and type(value) in (float, int, str, bool):
                imgui.text_disabled(key)
                imgui.same_line(136)
                imgui.text(f'{value:.6g}' if type(value) is float else str(value))
        frame = frame.f_back
    imgui.pop_style_var()


inspection = Inspector(imgui, draw_inspector)


def meter(channel, gain, tint):
    imgui.push_id(channel)
    imgui.align_text_to_frame_padding()
    imgui.text(channel)
    imgui.same_line(imgui.get_window_width() - 132)
    imgui.push_item_width(104)
    _, gain = imgui.drag_float('##gain', gain, .005, 0., 1., '%.3f')
    imgui.pop_item_width()

    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    length = imgui.get_content_region_available()[0]
    width = gain * length
    draw.add_rect_filled(x, y, x + length, y + 36, 0xff3c3029, 6)
    draw.add_rect_filled(x, y, x + width, y + 36, imgui.get_color_u32_rgba(*tint), 6)
    draw.add_line(x + length / 2, y, x + length / 2, y + 36, 0xff16110e, 3)
    draw.add_circle(x + width, y + 18, 12, 0xffffffff, 32, 4)
    imgui.dummy(length, 36)
    imgui.pop_id()
    return gain


def mixer(levels):
    imgui.align_text_to_frame_padding()
    imgui.text('Channel levels')
    imgui.same_line(imgui.get_window_width() - 132)
    if imgui.button('Reset', 104):
        levels.update(Left=.5, Right=.5)
    imgui.text_disabled('Right-click to inspect a drawing.')
    imgui.spacing()
    imgui.separator()
    imgui.spacing()
    levels['Left'] = meter('Left', levels['Left'], (.28, .8, .72, 1.))
    imgui.spacing()
    levels['Right'] = meter('Right', levels['Right'], (.96, .58, .35, 1.))


def main():
    if not glfw.init():
        raise RuntimeError('GLFW initialization failed')
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint_string(glfw.WAYLAND_APP_ID, 'inspect-geometry')
    glfw.window_hint_string(glfw.X11_CLASS_NAME, 'inspect-geometry')
    window = glfw.create_window(650, 390, 'Inspect drawing calls', None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError('OpenGL window creation failed')
    glfw.make_context_current(window)
    glfw.swap_interval(1)
    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.config_flags |= imgui.CONFIG_NAV_ENABLE_KEYBOARD
    font = Path(__file__).resolve().parents[1] / 'meltygui/resources/JetBrainsMono-Regular.ttf'
    io.fonts.add_font_from_file_ttf(str(font), 17)
    style = imgui.get_style()
    style.window_padding = 28, 24
    style.item_spacing = 10, 10
    style.frame_padding = 10, 6
    style.frame_rounding = style.popup_rounding = 6
    style.colors[imgui.COLOR_WINDOW_BACKGROUND] = (.065, .08, .10, 1.)
    style.colors[imgui.COLOR_POPUP_BACKGROUND] = (.105, .13, .16, 1.)
    style.colors[imgui.COLOR_TEXT_DISABLED] = (.62, .68, .74, 1.)
    style.colors[imgui.COLOR_FRAME_BACKGROUND] = (.15, .19, .24, 1.)
    style.colors[imgui.COLOR_BUTTON] = (.19, .25, .32, 1.)
    renderer = GlfwRenderer(window)
    levels = {'Left': .5, 'Right': .5}
    settle = 1
    try:
        while not glfw.window_should_close(window):
            renderer.process_inputs()
            imgui.new_frame()
            imgui.set_next_window_position(0, 0)
            imgui.set_next_window_size(*io.display_size)
            with imgui.begin('Mixer', flags=imgui.WINDOW_NO_DECORATION | imgui.WINDOW_NO_MOVE):
                inspection.inspect(mixer, levels)
            imgui.render()
            GL.glClear(GL.GL_COLOR_BUFFER_BIT)
            renderer.render(imgui.get_draw_data())
            glfw.swap_buffers(window)
            # ImGui measures a new popup on its first frame and displays it on the next.
            if inspection.opening:
                settle = 2
            if settle:
                settle -= 1
                glfw.poll_events()
            else:
                glfw.wait_events()
                settle = 1
    finally:
        renderer.shutdown()
        imgui.destroy_context(context)
        glfw.destroy_window(window)
        glfw.terminate()


if __name__ == '__main__':
    main()
