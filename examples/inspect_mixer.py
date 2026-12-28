"""Right-click either bar. Drag gain or width to change only that channel."""
import meltygui
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_any


@save
class Mixer:
    levels = {'left': .5, 'right': .5}  # noqa: RUF012


@gui
def draw_inspect(input_value):
    return draw_any(input_value)


meltygui.inspect_gui(draw_inspect)


def bar(gain, color):
    width = gain * 400
    imgui.spacing()
    imgui.set_cursor_pos_x(12)
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + width, y + 26, color, 5)
    imgui.dummy(1, 26)


@gui
def mixer(levels):
    imgui.set_cursor_pos((12, 10))
    imgui.text('Left')
    bar(levels['left'], (.14, .76, .64))
    imgui.set_cursor_pos((12, 82))
    imgui.text('Right')
    bar(levels['right'], (0.413479905438501, 0.341916540435623, 0.310288345658686))


@os_window(width=660, height=460)
def inspect_mixer():
    mixer(Mixer.levels)
