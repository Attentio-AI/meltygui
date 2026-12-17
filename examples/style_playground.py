"""Get a feel for relative styling: three presets, a second layer and a bypass.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk and drag its fields. The preview on the right is
plain views that know nothing about styles. Turn on Layer to apply a second
style inside the preset, Bypass to see the views as written and Split to
see both side by side. An edit on either side reaches the other.

Each preset is a `@save(to_code=True)` class: a drag writes its literal below,
so every preset keeps its own edits. `Playground` keeps the choices and the
preview data in a pickle beside this file. Start at style_playground() for the caller.
"""
from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.core.rendering.gui_layout_prototype import anchor
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float

# Every number is an offset from the view as written. Add a style keyword to
# a class to get its control.


@save(to_code=True)
class Compact:
    font_size = -2
    weight = -100
    background = (-0.02, -0.02, -0.02)
    radius = -3
    margin = -2


@save(to_code=True)
class Glow:
    font_size = 1
    weight = 200
    background = (0.3, 0.16, -0.04)
    radius = 8
    margin = 3


@save(to_code=True)
class Dusk:
    font_size = 3
    weight = -200
    background = (0.1, -0.02, 0.2)
    radius = 14
    margin = 6


@save(to_code=True)
class Layer:
    font_size = 2
    weight = 300
    background = (0.0, 0.1, 0.08)
    radius = -4
    margin = 2


PRESETS = {"Compact": Compact, "Glow": Glow, "Dusk": Dusk}
SOURCES = {cls: Source(cls) for cls in (Compact, Glow, Dusk, Layer)}
LOOKS = {cls: style(cls) for cls in SOURCES}
PLAIN = style()
PICKED = style(background=0.14)
TABS = ("Collection", "Cards")
PAD = 10.0
ROUND = 6.0
GAP = 8.0
CARD = (0.16, 0.18, 0.23, 1.0)


@save
class Playground:
    # Both panes get the same lab. Returning an edit to it wakes the other pane.
    lab = {
        "preset": "Compact",
        "layer": False,
        "bypass": False,
        "split": False,
        "tab": "Collection",
        "shot": {
            "Scene": "Blue hour",
            "Camera": {"Aperture": 2.8, "Focus": {"Tracking": True, "Distance": 4.25}},
            "Grade": {"Exposure": 0.65, "Tint": (0.9, 0.5, 1.4)}
        },
        "cards": {
            "Key light": {"level": 0.8, "on": True, "presses": 0},
            "Fill light": {"level": 0.35, "on": True, "presses": 0},
            "Rim light": {"level": 1.6, "on": False, "presses": 0}
        }
    }


@gui(height=None)
def tabs(input_value: str, options=()):
    value = input_value
    for i, option in enumerate(options):
        if i:
            imgui.same_line()
        look = PLAIN
        if option == input_value:
            look = PICKED
        with look:
            pressed, _ = draw_button(option, key=option, width=None)
        if pressed:
            value = option
    return value != input_value, value


@gui(height=None)
def card(input_value: dict, title="", width=0.0):
    light = input_value
    # The fill is drawn last, once the contents have a height, and sits beneath them.
    ink = imgui.get_window_draw_list()
    ink.channels_split(2)
    ink.channels_set_current(1)
    imgui.dummy(0.0, PAD - 4.0)
    imgui.indent(PAD)
    imgui.text(title)
    boosted, _ = draw_button(f"Boost {light['presses']}", width=None)
    imgui.same_line()
    edited, level = draw_float(light["level"], width=width - imgui.get_cursor_pos_x() - PAD)
    if boosted:
        level += 0.1
        light["presses"] += 1
    light["level"] = level
    flipped, light["on"] = draw_bool(light["on"], width=62)
    imgui.unindent(PAD)
    imgui.dummy(0.0, PAD - 4.0)
    ink.channels_set_current(0)
    ink.add_rect_filled(0.0, 0.0, width, imgui.get_cursor_pos_y(), CARD, ROUND)
    ink.channels_merge()
    return boosted or edited or flipped, light


@gui(scroll=True)
def cards(input_value: dict):
    changed = False
    for i, (title, light) in enumerate(input_value.items()):
        if i:
            imgui.dummy(0.0, GAP)
        edited, _ = card(light, key=title, title=title)
        if edited:
            changed = True
    return changed, input_value


@gui(scroll=True)
def inspector(input_value: dict):
    lab = input_value
    picked, lab["preset"] = tabs(lab["preset"], options=tuple(PRESETS), name="preset")
    draw_any(SOURCES[PRESETS[lab["preset"]]], key=lab["preset"], height=None)
    imgui.text("Layer")
    imgui.same_line()
    layered, lab["layer"] = draw_bool(lab["layer"], name="layer", width=62)
    imgui.same_line()
    imgui.text("Bypass")
    imgui.same_line()
    bypassed, lab["bypass"] = draw_bool(lab["bypass"], name="bypass", width=62)
    imgui.same_line()
    imgui.text("Split")
    imgui.same_line()
    split, lab["split"] = draw_bool(lab["split"], name="split", width=62)
    if lab["layer"]:
        draw_any(SOURCES[Layer], name="layer fields", height=None)
    return picked or layered or bypassed or split, lab


@gui
def specimen(input_value: dict, styled=True):
    lab = input_value
    outer = PLAIN
    inner = PLAIN
    if styled:
        outer = LOOKS[PRESETS[lab["preset"]]]
        if lab["layer"]:
            inner = LOOKS[Layer]
    with outer, inner:
        if lab["tab"] == "Cards":
            edited, _ = cards(lab["cards"])
        else:
            edited, _ = draw_any(lab["shot"], name="shot", expand=3)
    return edited, lab


@gui
def stage(input_value: dict, split: list):
    lab = input_value
    if not lab["split"]:
        return specimen(lab, name="single", styled=not lab["bypass"])
    anchor()
    with columns(("Original", "Styled"), sizes=split or None, padding=0) as sides:
        with sides.cell("Original"):
            left, _ = specimen(lab, key="original", styled=False)
        with sides.cell("Styled"):
            right, _ = specimen(lab, key="styled")
        split[:] = sides.sizes()
    return left or right, lab


@gui
def preview(input_value: dict):
    lab = input_value
    picked, lab["tab"] = tabs(lab["tab"], options=TABS, name="tab")
    edited, _ = stage(lab)
    return picked or edited, lab


@os_window
def style_playground(split: list):
    with columns(("Style", "Preview"), sizes=split or None, mins=260, padding=PAD) as panes:
        with panes.cell("Style"):
            inspector(Playground.lab)
        with panes.cell("Preview"):
            preview(Playground.lab)
        split[:] = panes.sizes()
