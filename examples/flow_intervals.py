"""Run .venv/bin/python examples/flow_intervals.py and drag Gap through zero.

Two lists of the same unmodified painter (examples/overlap_rows.py): an ordinary @gui view and a
hosted ImGui guest. `style(margin=[0, (0, 0, 0, gap)])` gives every row a bottom margin. Below
zero the rows overlap: the row you see under the pointer shows the hover arrow and takes the
click, in both lists. Scroll to the end, press Reverse or Remove with the pointer still over a
shared strip, and click again.
"""
import overlap_rows as cards

from meltygui import columns, gui, gui_module, imgui, os_window, rows, save, style
from meltygui.rust import draw_button, draw_int

ordinary = gui(cards.paint)
hosted = gui_module(cards.__file__, background=False, live=False)
ALL = tuple(range(len(cards.NAMES)))


@save
class Trial:
    order = ALL
    selected = None
    gap = -4


@gui
def tools(input_value: tuple, cache=None):
    gap, order, selected = input_value
    imgui.text("Gap")
    imgui.same_line()
    _, gap = draw_int(gap, width=60)
    for label, value in (("-20", -20), ("-4", -4), ("0", 0), ("+8", 8)):
        imgui.same_line()
        if draw_button(label, width=None)[0]:
            gap = value
    imgui.same_line()
    if draw_button("Reverse", width=None)[0]:
        order = order[::-1]
    imgui.same_line()
    if draw_button("Remove", width=None)[0] and selected is not None:
        order = tuple(i for i in order if i != selected)
        selected = None
    imgui.same_line()
    if draw_button("Reset", width=None)[0]:
        gap, order, selected = -4, ALL, None
    result = gap, order, selected
    if result != input_value:
        cache.wake_next(cache.current)
    return result != input_value, result


@gui
def label(input_value: str):
    imgui.text(input_value)


if __name__ == "__main__":
    @os_window(width=560, height=340)
    def flow_intervals():
        with rows(("tools", "body"), fixed=(46, None), padding=10) as frame:
            with frame.cell("tools"):
                _, (Trial.gap, Trial.order, Trial.selected) = tools((Trial.gap, Trial.order, Trial.selected))
            with frame.cell("body"), columns(("Ordinary", "Hosted"), sizes=(260, None)) as panes:
                for mode, view in (("Ordinary", ordinary), ("Hosted", hosted)):
                    with panes.cell(mode), rows(("name", "list"), key=mode, fixed=(32, None)) as panel:
                        with panel.cell("name"):
                            name = "none" if Trial.selected is None else cards.NAMES[Trial.selected]
                            label(f"{mode}   selected {name}", key=mode)
                        with panel.cell("list"):
                            model = Trial.order, Trial.selected, 48, 48
                            with style(margin=[0, (0, 0, 0, Trial.gap)]):
                                changed, result = view(model, width=240, height=184, key=mode)
                            if changed:
                                Trial.selected = result[1]
