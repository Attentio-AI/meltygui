"""Run .venv/bin/python examples/flow_contours.py and drag Gap below zero.

Two lists of the same unchanged painter (overlap_rows.py): an ordinary @gui and a gui_module
guest. A negative gap pulls each row over the one before it. Rest the pointer on a seam: the
white arrow marks one row, the one painted on top, and a click selects that row. Reverse,
Remove and the wheel keep it so, and the list scrolls exactly as far as its rows advance.
Lead opens a top margin under the child's upper edge before the first row.
Levers: `Trial` (what is kept between runs), `lane` (the margin the rows take).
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
    lead = 0


def lane(view, model, **kwargs):
    """The rows are boxes one stop in: `lead` above each, `gap` below it."""
    with style(margin=[0, (0, Trial.lead, 0, Trial.gap)]):
        return view(model, width=240, height=184, **kwargs)


@gui
def tools(input_value: tuple, cache=None):
    gap, lead, order, selected = input_value
    imgui.text("Gap")
    imgui.same_line()
    _, gap = draw_int(gap, width=60)
    imgui.same_line()
    imgui.text("Lead")
    imgui.same_line()
    _, lead = draw_int(lead, width=60)
    for label, value in (("-4", -4), ("0", 0), ("+8", 8)):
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
        gap, lead, order, selected = -4, 0, ALL, None
    result = gap, lead, order, selected
    if result != input_value:
        cache.wake_next(cache.current)
    return result != input_value, result


@gui
def label(input_value: str):
    imgui.text(input_value)


@gui
def picked(input_value: tuple):
    selected, gap, lead, count = input_value
    pitch = max(0, 48 + lead + gap)
    extent = max(0, lead) + (count - 1) * pitch + max(0, 48 + gap) if count else 0
    name = "Select a row" if selected is None else f"{selected}   {cards.NAMES[selected]}"
    imgui.text(f"{name}      pitch {pitch} px      extent {extent} px")


if __name__ == "__main__":
    @os_window(width=560, height=400)
    def flow_contours():
        with rows(("tools", "picked", "body"), fixed=(46, 44, None), padding=10) as frame:
            with frame.cell("tools"):
                state = Trial.gap, Trial.lead, Trial.order, Trial.selected
                _, (Trial.gap, Trial.lead, Trial.order, Trial.selected) = tools(state)
            with frame.cell("picked"):
                picked((Trial.selected, Trial.gap, Trial.lead, len(Trial.order)))
            with frame.cell("body"), columns(("Ordinary", "Hosted"), sizes=(260, None)) as panes:
                for mode, view in (("Ordinary", ordinary), ("Hosted", hosted)):
                    with panes.cell(mode), rows(("name", "list"), key=mode, fixed=(28, None)) as panel:
                        with panel.cell("name"):
                            label(mode, key=mode)
                        with panel.cell("list"):
                            changed, result = lane(view, (Trial.order, Trial.selected, 48, 48), key=mode)
                            if changed:
                                Trial.selected = result[1]
