"""Run .venv/bin/python examples/gui_wrap_fields.py from the checkout.

Each row is a field between two buttons, all three with width=None: the field is as wide as its
content. Type into the text, drag the numbers, pick a longer choice and watch "After" follow.
"""
from meltygui import gui, imgui, os_window
from meltygui.rust import draw_bool, draw_button, draw_color, draw_dropdown, draw_float, draw_int, draw_str

MODES = ("Source", "Preview", "Side by side")
FIELDS = {
    "String": (draw_str, "Sunrise", ()),
    "Boolean": (draw_bool, True, ()),
    "Integer": (draw_int, 42, ()),
    "Float": (draw_float, 0.75, ()),
    "Color": (draw_color, (0.15, 0.62, 1.4), ()),
    "Dropdown": (draw_dropdown, "Source", (MODES,)),
}


@gui(height=None)
def line(input_value: dict, name=""):
    view, start, args = FIELDS[name]
    reset, _ = draw_button("Reset", width=None)
    imgui.same_line()
    changed, value = view(start if reset else input_value.get(name, start), *args, width=None, key=name)
    imgui.same_line()
    after, _ = draw_button("After", width=None)
    input_value[name] = value
    if after:
        input_value["presses"] = input_value.get("presses", 0) + 1
    return changed or reset or after, input_value


def wrap_fields(state: dict):
    for name in FIELDS:
        line(state, name=name, key=name)
    imgui.text(f"After pressed {state.get('presses', 0)} times")


if __name__ == "__main__":
    os_window(wrap_fields)
