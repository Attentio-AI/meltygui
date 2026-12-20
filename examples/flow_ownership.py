"""Run .venv/bin/python examples/flow_ownership.py and drag Gap through zero.

The editor uses the selected row's height in a disposable file. Ctrl+Z undoes
a source edit. Row 9 has its own height even when the numbers match.
Stack and Peel expose earlier rows without changing their order or the gap.
"""
import os
from contextlib import nullcontext
from pathlib import Path

HOME = Path(__file__).resolve().parents[1] / ".essential" / "flow-ownership"
if __name__ == "__main__":
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR"):
        folder = HOME / key
        folder.mkdir(exist_ok=True, parents=True)
        os.environ[key] = str(folder)
    os.environ["MELTY_GLOBAL"] = str(HOME / "global.json")

import overlap_rows as cards

from meltygui import (
    Source,
    columns,
    gui,
    gui_module,
    imgui,
    os_window,
    rows,
    save,
    style,
)
from meltygui.rust import draw_button, draw_editor, draw_int

ordinary = gui(cards.paint)
hosted = gui_module(cards.__file__, background=False, live=False)
ALL = tuple(range(len(cards.NAMES)))


@save(HOME / "state.pkl")
class Trial:
    order = ALL
    selected = None
    lifted = False
    offset = None
    gap = 0
    peeled = None


@gui(height=None)
def caption(input_value: str):
    imgui.text(f"{input_value}   {imgui.get_font_size():g} pt")


@gui
def title(input_value: tuple):
    lifted, offset = input_value
    lift = style(font_size=[lambda: 26, lambda parent, delta: parent + delta])
    with style(font_size=[lambda: 24, lambda: 16]), lift if lifted else nullcontext():
        imgui.text(f"Field notes   {imgui.get_font_size():g} pt")
        with style(font_size=offset) if offset is not None else nullcontext():
            caption("Caption", name="local")
        caption("Sibling", name="sibling")


def lane(view, model, gap, **kwargs):
    with style(margin=[0, (0, 0, 0, gap)]):
        return view(model, width=240, height=184, **kwargs)


@gui
def tools(input_value: tuple, cache=None):
    lifted, offset, gap, order, selected, peeled = input_value
    _, lifted = imgui.checkbox("Lift", lifted)
    for label, value in (("Zero", 0), ("+2", 2), ("Off", None)):
        imgui.same_line()
        if draw_button(label, width=None)[0]:
            offset = value
    imgui.same_line()
    imgui.text("Gap")
    imgui.same_line()
    changed, gap = draw_int(gap, width=50)
    if changed:
        peeled = None
    imgui.same_line()
    if draw_button("-4", width=None)[0]:
        gap, peeled = -4, None
    imgui.same_line()
    if draw_button("Reverse", width=None)[0]:
        order = order[::-1]
    imgui.same_line()
    if draw_button("Remove", width=None)[0] and selected is not None:
        order = tuple(i for i in order if i != selected)
        selected = None
    imgui.same_line()
    if draw_button("Reset", width=None)[0]:
        lifted, offset, gap, order, selected, peeled = False, None, 0, ALL, None, None
    if order:
        imgui.same_line()
        if draw_button("Stack" if peeled is None else "Unstack", width=None)[0]:
            peeled = 0 if peeled is None else None
        if peeled is not None:
            imgui.same_line()
            if draw_button("Peel", width=None)[0]:
                peeled += 1
            imgui.same_line()
            if draw_button("Back", width=None)[0]:
                peeled -= 1
            peeled = min(len(order) - 1, max(0, peeled))
            imgui.same_line()
            imgui.text(f"{len(order) - peeled} left")
    else:
        peeled = None
    result = lifted, offset, gap, order, selected, peeled
    if result != input_value:
        cache.wake_next(cache.current)
    return result != input_value, result


@gui
def selection(input_value: tuple):
    selected, shared, proof = input_value
    if selected is None:
        imgui.text("Select a row")
    else:
        field = "proof" if selected == 9 else "shared"
        imgui.text(f"{selected}   {cards.NAMES[selected]}    /    {field}")
    imgui.text(f"Shared  {shared} px      Proof  {proof} px")


def scratch():
    path = HOME / "row_heights.py"
    if not path.exists():
        path.write_text("shared = 48\nproof = 48\n")
    return Source(path)


def height_of(source, field):
    value = source.tree.get(field)
    return value if isinstance(value, int) and value > 0 else 48


def workspace(source, split, place=lane, views=(ordinary, hosted)):
    with rows(("tools", "type", "body"), fixed=(46, 106, None), padding=10) as frame:
        with frame.cell("tools"):
            state = Trial.lifted, Trial.offset, Trial.gap, Trial.order, Trial.selected, Trial.peeled
            _, result = tools(state)
            Trial.lifted, Trial.offset, Trial.gap, Trial.order, Trial.selected, Trial.peeled = result
        with frame.cell("type"):
            title((Trial.lifted, Trial.offset))
        sizes = split or (260, 260, None)
        modes = ("Ordinary", "Hosted", "Row height")
        with frame.cell("body"), columns(modes, sizes=sizes) as panes:
            shared, proof = (height_of(source, field) for field in ("shared", "proof"))
            order, gap = Trial.order, Trial.gap
            if Trial.peeled is not None:
                order = order[:len(order) - Trial.peeled]
                gap = -max(shared, proof)
            for mode, view in zip(modes, views):
                with panes.cell(mode), rows(("name", "list"), key=mode, fixed=(32, None)) as panel:
                    with panel.cell("name"):
                        label(mode, key=mode)
                    with panel.cell("list"):
                        model = order, Trial.selected, shared, proof
                        changed, result = place(view, model, gap, key=mode)
                        if changed:
                            Trial.selected = result[1]
                            source.jump(2 if Trial.selected == 9 else 1)
            with panes.cell("Row height"), rows(("id", "file"), key="side", fixed=(64, None)) as side:
                with side.cell("id"):
                    selection((Trial.selected, shared, proof))
                with side.cell("file"):
                    draw_editor(source, widgets=False)
            split[:] = panes.sizes()


@gui
def label(input_value: str):
    imgui.text(input_value)


if __name__ == "__main__":
    source = scratch()

    @os_window(width=880, height=438)
    def flow_ownership(split: list):
        workspace(source, split)
