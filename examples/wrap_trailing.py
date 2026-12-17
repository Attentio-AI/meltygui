"""Drag Width through 210 and back. Compare copied metrics above and measured controls below."""
from contextlib import nullcontext
from functools import partial

from meltygui import beside, gui, imgui, os_window, save, style
from meltygui.rust import draw_button, draw_float, draw_int, draw_str
from meltygui.view.common.value_view import PAD


def copied(field, value, action, label):
    reserve = imgui.core._box_text(label, 2).x + 2 * PAD
    edit = field(value, width=max(1., imgui.get_content_region_available_width() - reserve - 4))
    imgui.same_line(spacing=4)
    return edit, action(label, width=None)


@gui(height=None)
def controls(input_value: tuple, layout=beside, center="Center", clear="Clear"):
    pan, alias, taps = input_value
    (_, pan), (reset, _) = layout(draw_float, pan, draw_button, center)
    (_, alias), (erase, _) = layout(draw_str, alias, draw_button, clear)
    after, _ = draw_button(f"After  {taps}", width=None)
    result = (0. if reset else pan, "" if erase else alias, taps + after)
    return result != input_value, result if result != input_value else input_value


large = style(font_size=5, radius=6, background=(.09, .16, .22))
buttons = style(inside={draw_button: large})
stack = partial(beside, min_field=60.)


@save
class Trial:
    width = 300
    longer = False
    styled = False
    adaptive = False
    first = (.5, "Vox", 0)
    second = (.5, "Vox", 0)


@gui(height=None)
def board(input_value: tuple):
    width, longer, styled, adaptive, first, second = input_value
    imgui.text("Width")
    imgui.same_line()
    _, width = draw_int(width, width=72)
    for size in (150, 210, 300):
        imgui.same_line()
        if draw_button(str(size), width=None, key=size)[0]:
            width = size
    if draw_button("Short labels" if longer else "Long labels", width=None)[0]:
        longer = not longer
    imgui.same_line()
    if draw_button("Plain" if styled else "Style buttons", width=None)[0]:
        styled = not styled
    imgui.same_line()
    if draw_button("Min 1 px" if adaptive else "Min 60 px", width=None)[0]:
        adaptive = not adaptive
    width = min(370, max(38, width))
    captions = ("Center pan", "Clear name") if longer else ("Center", "Clear")
    imgui.text("Copied size")
    with buttons if styled else nullcontext():
        _, first = controls(first, copied, *captions, width=width, key="copied")
    imgui.text("Measured in place")
    with buttons if styled else nullcontext():
        _, second = controls(second, stack if adaptive else beside, *captions, width=width, key="measured")
    result = width, longer, styled, adaptive, first, second
    return result != input_value, result if result != input_value else input_value


if __name__ == "__main__":
    @os_window(name="Trailing controls", width=410, height=480, use_cache=False)
    def comparison():
        _, (Trial.width, Trial.longer, Trial.styled, Trial.adaptive, Trial.first, Trial.second) = board(
            (Trial.width, Trial.longer, Trial.styled, Trial.adaptive, Trial.first, Trial.second), left=14, top=10, width=380)
