"""Relative styling playground: three presets, an optional second layer and a bypass.

    .venv/bin/python examples/style_playground.py

Pick Compact, Glow or Dusk, drag its fields in the inspector and watch the preview tabs.
Each preset is its own `@save(to_code=True)` class, so a drag writes the literal into this
file and survives switching and relaunching. `Accent` is the second layer, pushed inside the
preset; `bypass` draws the preview unstyled for comparison. Add a style keyword to a class
(say `outline = 1`) and its control appears.
"""
from contextlib import nullcontext

from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_collection, draw_dropdown


# Presets: every number is an offset from the view as written (see docs/GUI_STYLING.md).
@save(to_code=True)
class Compact:
    font_size = -3
    weight = 0
    background = (-0.02, -0.02, -0.02)
    radius = -4
    margin = (-1, -2, -1, -2)


@save(to_code=True)
class Glow:
    font_size = 2
    weight = 200
    background = (0.05, 0.35, 0.55)
    radius = 8
    margin = (4, 3, 4, 3)


@save(to_code=True)
class Dusk:
    font_size = 1
    weight = -100
    background = (0.12, 0.04, 0.18)
    radius = 3
    margin = (2, 2, 2, 2)


# The second layer, composed on top of whichever preset is active.
@save(to_code=True)
class Accent:
    font_size = 0
    weight = 100
    background = (0.2, -0.05, -0.1)
    radius = 2
    margin = (0, 1, 0, 1)


PRESETS = {"Compact": Compact, "Glow": Glow, "Dusk": Dusk}
SOURCES = {name: Source(cls) for name, cls in PRESETS.items()}
ACCENT = Source(Accent)
TABS = ("Collection", "Cards")


@save
class Playground:
    view = {"preset": "Dusk", "tab": "Collection", "layer": False, "bypass": False}
    split = []
    scene = {
        "camera": {"exposure": 0.5, "aperture": 2.8, "hdr": True},
        "layers": {"albedo": {"gain": 1.0, "visible": True}, "normals": {"gain": 0.4, "visible": False}},
        "name": "shot 12",
    }
    cards = {"Render": {"runs": 0, "gain": 0.5, "live": True},
             "Bake": {"runs": 0, "gain": 0.8, "live": False},
             "Export": {"runs": 0, "gain": 0.2, "live": True}}


@gui
def cards(input_value: dict):
    """A card per entry: a button that counts its runs, then its fields."""
    changed = False
    for name, card in input_value.items():
        if draw_button(f"{name}  ({card['runs']})", key=name)[0]:
            card["runs"] += 1
            changed = True
        changed |= draw_collection(card, expand=1, height=None, key=name + " fields")[0]
    return changed, input_value


@gui
def preview(input_value: dict, scene: dict, cards_data: dict):
    """Tabs, then the active tab under the preset, the optional Accent layer, or nothing."""
    changed = False
    for name in TABS:
        if draw_button(("> " if name == input_value["tab"] else "") + name, width=None, key=name)[0]:
            input_value["tab"], changed = name, True
        imgui.same_line()
    imgui.new_line()
    look = nullcontext() if input_value["bypass"] else style(PRESETS[input_value["preset"]])
    accent = style(Accent) if input_value["layer"] and not input_value["bypass"] else nullcontext()
    with look, accent:
        if input_value["tab"] == "Collection":
            draw_collection(scene, expand=2)
        else:
            cards(cards_data)
    return changed, input_value


@gui
def inspector(input_value: dict):
    """The preset picker, the layer and bypass switches, and the live preset classes."""
    edits = [draw_dropdown(input_value["preset"], tuple(PRESETS), key="preset")]
    input_value["preset"] = edits[-1][1]
    for key, label in (("layer", "Accent layer   "), ("bypass", "Bypass styling ")):
        imgui.text(label)
        imgui.same_line()
        edits.append(draw_bool(input_value[key], key=key))
        input_value[key] = edits[-1][1]
    draw_any(SOURCES[input_value["preset"]], key=input_value["preset"], height=None)
    if input_value["layer"]:
        imgui.text("Accent")
        draw_any(ACCENT, key="accent", height=None)
    return any(edit[0] for edit in edits), input_value


@os_window
def style_playground():
    with columns(("Style", "Preview"), sizes=Playground.split or None, padding=8) as panes:
        with panes.cell("Style"):
            inspector(Playground.view)
        with panes.cell("Preview"):
            preview(Playground.view, Playground.scene, Playground.cards)
        Playground.split = panes.sizes()
