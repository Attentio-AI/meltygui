"""Run .venv/bin/python examples/widget_comparison.py in any widget experiment.

Each group has one caller below. Publish views with stubs.py and reopen this
file to compare them. Keep the extra interaction you invent in another example.
"""
from inspect import signature
from os.path import basename

from meltygui import FILL, gui, imgui, os_window, rust, style
from meltygui.rust import (
    draw_bool,
    draw_button,
    draw_dropdown,
    draw_float,
    draw_int,
    draw_str,
)

MODES = ("Source", "Preview", "Both")
PATHS = ("src/main.py", "tests/main.py", "README.md")
TASKS = tuple(range(10_000))
SAMPLES = {
    "Empty": "", "Glyph": "Ω", "Two lines": "First line\nSecond line",
    "Long word": "uninterrupted" * 8,
    "Paragraph": "The editor and the inspector share one document. "
                 "Change a number on either side and the other follows. " * 3
}
FIELDS = {
    "String": (draw_str, "Sunrise"), "Boolean": (draw_bool, True),
    "Integer": (draw_int, 42), "Float": (draw_float, 0.75),
    "Color": (rust.draw_color, (0.15, 0.62, 1.4)), "Dropdown": (draw_dropdown, "Source")
}
WIDTHS = {"Wrap": None, "Fixed": 180, "Fill": FILL}
HEIGHTS = {"Wrap": None, "Fixed": 52, "Fill": FILL}
FIELD_NAMES = tuple(FIELDS)
SIZES = tuple(WIDTHS)
TEXT_CASES = tuple(SAMPLES)
BOUNDS = {"min_value": -2.0, "max_value": 4.0, "speed": 0.01}
STEPS = (0.0, 0.25, 0.75, 1.0)
JOBS = ("Index", "Preview", "Export")


def title(task):
    return f"Job {task // 2}"


def result(state, name, edit):
    changed, value = edit
    state[name] = value
    if changed:
        state[name + " edits"] = state.get(name + " edits", 0) + 1
    count = state.get(name + " edits", 0)
    unit = "edit" if count == 1 else "edits"
    imgui.text(f"{name}    {value!r}    {type(value).__name__}    {count} {unit}")


def sizing(state):
    _, field = draw_dropdown(state.get("field", "String"), FIELD_NAMES, width=148, name="field")
    state["field"] = field
    imgui.same_line()
    imgui.text("Width")
    imgui.same_line()
    _, w = draw_dropdown(state.get("w", "Wrap"), SIZES, width=120, name="width")
    state["w"] = w
    imgui.same_line()
    imgui.text("Height")
    imgui.same_line()
    _, h = draw_dropdown(state.get("h", "Wrap"), SIZES, width=120, name="height")
    state["h"] = h
    imgui.dummy(0.0, 14.0)
    view, default = FIELDS[field]
    args = (MODES,) if field == "Dropdown" else ()
    reset, _ = draw_button("Reset", width=None)
    imgui.same_line()
    edit = view(default if reset else state.get(field, default), *args,
                width=WIDTHS[w], height=HEIGHTS[h], key=field)
    imgui.same_line()
    pressed, _ = draw_button("After", width=None)
    if pressed:
        state["hits"] = state.get("hits", 0) + 1
    result(state, field, edit)
    imgui.text(f"After    {state.get('hits', 0)} presses")


def text(state):
    _, sample = draw_dropdown(state.get("sample", "Paragraph"), TEXT_CASES, width=180)
    state["sample"] = sample
    value = SAMPLES[sample]
    if "draw_text" in rust.VIEWS:
        rust.draw_text(value)
    else:
        imgui.text("draw_text unavailable. Input below.")
        imgui.text_wrapped(value)
    draw_button("After", width=None)


def numbers(state):
    result(state, "Float", draw_float(state.get("Float", 0.75), name="free float"))
    result(state, "Integer", draw_int(state.get("Integer", 2), name="free int"))
    for name, view, initial, bounds in (
        ("Bounded float", draw_float, 0.75, BOUNDS),
        ("Bounded integer", draw_int, 2, {"min_value": -2, "max_value": 4, "speed": 1})
    ):
        if bounds.keys() <= signature(view).parameters.keys():
            result(state, name, view(state.get(name, initial), name=name, **bounds))
        else:
            imgui.text(f"{name} unavailable")
    for name, low, high in (("draw_int_slider", -2, 4), ("draw_float_slider", -2.0, 4.0)):
        if name in rust.VIEWS:
            slider = getattr(rust, name)
            result(state, name, slider(state.get(name, low), min_value=low, max_value=high, name=name))
        else:
            imgui.text(f"{name} unavailable")


def progress(state):
    reverse, _ = draw_button("Reverse jobs", width=None)
    if reverse:
        state["reverse"] = not state.get("reverse")
    if "draw_progress" not in rust.VIEWS:
        imgui.text("draw_progress unavailable")
    for job in reversed(JOBS) if state.get("reverse") else JOBS:
        step = state.get(job, JOBS.index(job))
        advance, _ = draw_button(job, width=124, key=job)
        if advance:
            step = (step + 1) % len(STEPS)
            state[job] = step
        imgui.same_line()
        fraction = STEPS[step]
        imgui.text(f"{fraction:.0%}")
        if "draw_progress" in rust.VIEWS:
            rust.draw_progress(fraction, key=job)


def choices(state):
    _, case = draw_dropdown(state.get("case", "Paths"), ("Paths", "Mixed types"), name="case", width=165)
    state["case"] = case
    imgui.same_line()
    imgui.text("Hide first")
    imgui.same_line()
    _, hidden = draw_bool(state.get("hidden", False), width=80)
    state["hidden"] = hidden
    options, label = (PATHS, basename) if case == "Paths" else ((1, "1"), str)
    first = options[0]
    if hidden:
        options = options[1:]
    for name in ("draw_dropdown", "draw_radio", "draw_tabs"):
        if name not in rust.VIEWS:
            imgui.text(f"{name} unavailable")
            continue
        view = getattr(rust, name)
        key = case + " " + name
        value = state.get(key, first)
        if name == "draw_dropdown":
            edit = draw_dropdown(value, options, label=label, key=key)
        else:
            edit = view(value, options=options, label=label, key=key)
        result(state, key, edit)
    if "draw_tabs" in rust.VIEWS:
        key = case + " multiple"
        selected = state.setdefault(key, [first])
        edit = rust.draw_tabs(selected, options=options, label=label, key=key)
        if edit[1] is not selected:
            imgui.text("List identity changed")
        result(state, key, edit)


def scrolling(state):
    _, count = draw_dropdown(state.get("count", 10_000), (0, 1, 10_000), width=120)
    state["count"] = count
    imgui.same_line()
    _, query = draw_str(state.get("query", ""))
    state["query"] = query
    selected = state.get("selected", 0)
    if "draw_list" in rust.VIEWS:
        _, state["selected"] = rust.draw_list(selected, options=TASKS[:count], label=title,
                                               search_text=query, height=235)
        imgui.text(f"Selected    {state['selected']!r}")
    else:
        imgui.text("draw_list unavailable")
        if count:
            imgui.text(f"Last row    {title(count - 1)}    ID {count - 1}")


GROUPS = {"Sizing": sizing, "Text": text, "Numbers": numbers, "Progress": progress,
          "Choices": choices, "Scrolling": scrolling}


@gui(scroll=True)
def preview(input_value: dict, group="", large=False):
    with style(font_size=5, margin=3) if large else style():
        GROUPS[group](input_value)


@gui(height=None)
def groups(input_value: str):
    group = input_value
    for name in GROUPS:
        if name != "Sizing":
            imgui.same_line()
        with style(background=(0.03, 0.27, 0.30)) if input_value == name else style():
            pressed, _ = draw_button(name, key=name, width=None)
        if pressed:
            group = name
    return group != input_value, group


def comparison(settings: dict):
    _, group = groups(settings.get("group", "Sizing"))
    settings["group"] = group
    imgui.dummy(0.0, 6.0)
    _, settings["size"] = draw_dropdown(settings.get("size", "Default"), ("Default", "Larger"), width=143)
    imgui.same_line()
    _, settings["context"] = draw_dropdown(settings.get("context", "Nested"),
                                           ("Nested", "Floating copy"), width=168)
    imgui.dummy(0.0, 12.0)
    large = settings["size"] == "Larger"
    preview(group=group, large=large, key=group)
    if settings["context"] == "Floating copy":
        preview(group=group, large=large, key=(group, "copy"), melty_window=True,
                name=group, initial={"left": 170, "top": 170, "width": 645, "height": 285},
                movable=True, resizable=True)


if __name__ == "__main__":
    os_window(name="Widget comparison", width=840, height=520)(comparison)
