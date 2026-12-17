"""Compare the untouched submissions. Run .venv/bin/python examples/row_order.py."""
from contextlib import nullcontext
from importlib import import_module

from supplied_bus import draw_bus

from meltygui import columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_button, draw_int

ARMS = ("prior", "preference", "worked", "repo")
NAMES = {"prior": "Earlier docs", "preference": "New preference", "worked": "With example",
         "repo": "Repository access", "matched": "Follow-up"}
FIELDS = ("exposure", "query", "count")
DEFAULTS = (0.5, "Studio", 7, 0.75)
OTHER = (-0.75, "Archive", -2)
LARGE = style(inside={draw_button: style(font_size=5)})
SELECTED = style(background=(0.0, 0.32, 0.34))
TITLE = style(font_size=4, weight=200)


@save
class Trial:
    span = 150
    larger = True
    sample = 1
    source = 0
    values = {}  # noqa: RUF012 - @save stores the rows on the class.


@gui(height=None)
def toolbar(input_value: tuple):
    span, larger, sample, source = input_value
    imgui.text("Width")
    for size in (150, 210, 300):
        imgui.same_line()
        with SELECTED if span == size else nullcontext():
            if draw_button(str(size), width=None, key=size)[0]:
                span = size
    imgui.same_line()
    _, span = draw_int(span, name="pixels", width=60)
    imgui.same_line(spacing=20)
    with SELECTED if larger else nullcontext():
        if draw_button("Larger buttons", width=None, name="size")[0]:
            larger = not larger
    imgui.same_line(spacing=24)
    imgui.text("Trial")
    for i in (1, 2, 3):
        imgui.same_line()
        with SELECTED if i == sample else nullcontext():
            if draw_button(str(i), width=None, key=("trial",i))[0]:
                sample = i
    imgui.same_line(spacing=24)
    imgui.text("Fourth column")
    for i, label in enumerate(("Follow-up", "Panel", "Strip")):
        imgui.same_line()
        with SELECTED if i == source else nullcontext():
            if draw_button(label, width=None, key=("repo",i))[0]:
                source = i
    result = max(1, span), larger, sample, source
    return result != input_value, result


@gui(scroll=True)
def group(input_value: tuple, variant="", sample=1, span=150, larger=False):
    name = variant
    prefix = f"{name}_{sample}"
    values = list(input_value)
    with TITLE:
        imgui.text(NAMES[name])
    imgui.dummy(0, 9)
    for i, task in enumerate(FIELDS):
        view = getattr(import_module(f"row_samples.{prefix}_{task}"), "draw_"+task)
        imgui.text(task.capitalize())
        with LARGE if larger else nullcontext():
            changed, value = view(values[i], key=task, width=span)
        if changed:
            values[i] = value
        imgui.dummy(0, 10)
    if draw_button("Load values", width=None, name="load")[0]:
        values[:3] = OTHER
    imgui.same_line()
    if draw_button("Reset", width=None, name="reset")[0]:
        values[:] = DEFAULTS
    imgui.dummy(0, 14)
    imgui.separator()
    imgui.dummy(0, 9)
    imgui.text("Supplied row" if name == "repo" else "Styled row")
    view = draw_bus if name == "repo" else import_module(f"row_samples.{prefix}_booth").draw_booth
    changed, value = view(values[3], name="mix", width=210, height=40)
    if changed:
        values[3] = value
    result = tuple(values)
    return result != input_value, result if result != input_value else input_value


def compare(split: list):
    with rows(("tools","arms"), fixed=(55,None), padding=10) as page:
        with page.cell("tools"):
            _, (Trial.span, Trial.larger, Trial.sample, Trial.source) = toolbar(
                (Trial.span, Trial.larger, Trial.sample, Trial.source))
        with page.cell("arms"), columns(ARMS, sizes=split or None, padding=10) as panes:
            for name in ARMS:
                with panes.cell(name):
                    variant = "matched" if name == "repo" and Trial.source == 0 else name
                    number = Trial.source if variant == "repo" else Trial.sample
                    key = variant, number
                    _, Trial.values[key] = group(Trial.values.get(key, DEFAULTS), variant=variant, sample=number,
                                                 span=Trial.span, larger=Trial.larger, key=key)
            split[:] = panes.sizes()


if __name__ == "__main__":
    os_window(name="Row order", width=1380, height=457)(compare)
