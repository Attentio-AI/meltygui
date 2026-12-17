"""Run .venv/bin/python examples/style_playground.py. Edit the offsets in DEFAULTS or in the inspector."""
from contextlib import nullcontext

from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button


def offsets(size, weight, background, radius, margin):
    return dict(font_size=size, weight=weight, background=background, radius=radius, margin=margin)


DEFAULTS = {
    "Compact": offsets(-2, -100, (-0.04, 0.02, 0.01), -5, -1),
    "Glow": offsets(4, 250, (-0.04, 0.22, 0.25), 14, 4),
    "Dusk": offsets(1, 100, (0.19, 0.04, 0.13), 5, 2)
}
SUNLIGHT = style(background=(0.22, 0.09, -0.04), weight=150, radius=6)
ACTIVE = style(background=(0.0, 0.16, 0.24), weight=200)


@save
class Playground:
    preset = "Glow"
    looks = {name: values.copy() for name, values in DEFAULTS.items()}
    sunlight = False
    bypass = False
    tab = "Collection"
    tracks = {
        "Rain": {"Playing": True, "Level": 0.72, "Echo": {"Delay": 120, "Mix": 0.25}},
        "Waves": {"Playing": False, "Level": 0.45, "Echo": {"Delay": 260, "Mix": 0.38}},
        "Wind": {"Playing": True, "Level": 0.32, "Echo": {"Delay": 480, "Mix": 0.12}}
    }


@gui(height=None)
def tabs(input_value: str, choices=()):
    selected = input_value
    for index, label in enumerate(choices):
        if index:
            imgui.same_line()
        with ACTIVE if label == selected else nullcontext():
            pressed, _ = draw_button(label, width=None, key=label)
        if pressed:
            selected = label
    return selected != input_value, selected


@gui(height=None)
def card(input_value: dict, title=""):
    playing = input_value["Playing"]
    with style(weight=150, font_size=2):
        imgui.text(title)
    pressed, _ = draw_button("Mute" if playing else "Play", width=None)
    if pressed:
        input_value["Playing"] = not playing
    imgui.same_line()
    changed, input_value["Level"] = draw_any(input_value["Level"], name="Level")
    edited, _ = draw_any(input_value["Echo"], name="Echo", height=None)
    return pressed or changed or edited, input_value


@gui(scroll=True)
def controls(input_value: dict):
    selected, Playground.preset = tabs(Playground.preset, choices=tuple(DEFAULTS))
    preset = Playground.preset
    look = input_value[preset]
    imgui.dummy(0.0, 10.0)
    changed, _ = draw_any(look, name="Offsets", key=preset, expand=2, height=None)
    if draw_button(f"Reset {preset}", width=None)[0]:
        look = DEFAULTS[preset].copy()
        input_value[preset] = look
        changed = True
    imgui.dummy(0.0, 14.0)
    with ACTIVE if Playground.sunlight else nullcontext():
        if draw_button("Sunlight layer", width=None)[0]:
            Playground.sunlight = not Playground.sunlight
            changed = True
    imgui.same_line()
    with ACTIVE if Playground.bypass else nullcontext():
        if draw_button("Bypass", width=None)[0]:
            Playground.bypass = not Playground.bypass
            changed = True
    return selected or changed, input_value


@gui(scroll=True)
def preview(input_value: tuple, sunlight=False, bypass=False):
    _, Playground.tab = tabs(Playground.tab, choices=("Collection", "Cards"))
    imgui.dummy(0.0, 10.0)
    base = nullcontext() if bypass else style(**dict(input_value))
    overlay = sunlight and not bypass
    with base, SUNLIGHT if overlay else nullcontext():
        if Playground.tab == "Collection":
            draw_any(Playground.tracks, name="Soundscape", expand=3, height=None)
        else:
            for title, track in Playground.tracks.items():
                card(track, title=title, key=title)
                imgui.dummy(0.0, 12.0)
    return False, input_value


@os_window(width=920, height=580)
def style_playground(split: list):
    with columns(("Style", "Preview"), sizes=split or [350, 570], padding=12) as panes:
        with panes.cell("Style"):
            controls(Playground.looks)
        with panes.cell("Preview"):
            look = Playground.looks[Playground.preset]
            preview(tuple(look.items()), sunlight=Playground.sunlight, bypass=Playground.bypass)
        split[:] = panes.sizes()
