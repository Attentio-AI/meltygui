"""Tune relative styles on two views of the same mix."""

from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_float


@save(to_code=True)
class Compact:
    font_size = -1
    weight = -100
    background = (0.01, 0.05, 0.04)
    radius = -3
    margin = -1


@save(to_code=True)
class Glow:
    font_size = 3
    weight = 200
    background = (0.01, 0.21, 0.25)
    radius = 12
    margin = 4


@save(to_code=True)
class Dusk:
    font_size = 1
    weight = 100
    background = (0.16, 0.04, 0.13)
    radius = 5
    margin = 2


@save(to_code=True)
class Warm:
    font_size = 2
    weight = 100
    background = (0.16, 0.05, -0.03)
    radius = 2
    margin = 1


warm = Source(Warm)
PRESETS = {preset.__name__: (preset, Source(preset)) for preset in (Compact, Glow, Dusk)}


@save
class Studio:
    preset = "Dusk"
    tab = "Cards"
    warm = False
    bypass = False
    mix = {  # noqa: RUF012 - shared by both previews through @save
        "Electric piano": {"Muted": False, "Level": 0.85, "Effects": {"Echo": 0.15, "Room": 0.4}},
        "Tape drums": {"Muted": False, "Level": 0.72, "Effects": {"Echo": 0.05, "Room": 0.2}},
        "Soft strings": {"Muted": True, "Level": 0.48, "Effects": {"Echo": 0.22, "Room": 0.8}},
    }


@gui(height=None, tint=(0.10, 0.11, 0.14, 1.0))
def track(input_value: dict, title=""):
    imgui.dummy(0, 5)
    with style(weight=100, font_size=2):
        imgui.text(title)
    muted, _ = draw_button("Unmute" if input_value["Muted"] else "Mute", width=None)
    if muted:
        input_value["Muted"] = not input_value["Muted"]
    imgui.same_line()
    imgui.text("Level")
    imgui.same_line()
    adjusted, input_value["Level"] = draw_float(input_value["Level"])
    for effect, value in input_value["Effects"].items():
        imgui.text(effect)
        imgui.same_line()
        changed, input_value["Effects"][effect] = draw_float(value, key=effect)
        adjusted |= changed
    imgui.dummy(0, 5)
    return muted or adjusted, input_value


def tabs(selected, choices):
    for index, (label, value) in enumerate(choices.items()):
        if index:
            imgui.same_line()
        with style(background=(0.04, 0.22, 0.24)) if selected == value else style():
            if draw_button(label, key=label, width=None)[0]:
                selected = value
    return selected


@gui(scroll=True)
def inspector(input_value: str):
    selected = tabs(input_value, {name: name for name in PRESETS})
    imgui.dummy(0, 10)
    draw_any(PRESETS[selected][1], key=selected, expand=1, height=None)
    imgui.dummy(0, 14)
    Studio.warm = tabs(Studio.warm, {"Base only": False, "+ Warm": True})
    if Studio.warm:
        imgui.dummy(0, 10)
        draw_any(warm, key="warm", expand=1, height=None)
    return selected != input_value, selected


@gui(scroll=True)
def preview(input_value: str, layered=False):
    Studio.tab = tabs(Studio.tab, {"Cards": "Cards", "Collection": "Collection"})
    imgui.same_line()
    imgui.dummy(24, 0)
    imgui.same_line()
    Studio.bypass = tabs(Studio.bypass, {"Styled": False, "Original": True})

    base = style() if Studio.bypass else style(PRESETS[input_value][0])
    imgui.dummy(0, 10)
    with base, style(Warm) if layered and not Studio.bypass else style():
        if Studio.tab == "Cards":
            for title, channel in Studio.mix.items():
                track(channel, title=title, key=title)
        else:
            draw_any(Studio.mix, expand=2)


@os_window(name="Style playground", app_id="birch-style-playground", width=920, height=580)
def playground(split: list):
    with columns(("Style", "Preview"), sizes=split or [340, 580], padding=12) as panes:
        with panes.cell("Style"):
            _, Studio.preset = inspector(Studio.preset)
        with panes.cell("Preview"):
            preview(Studio.preset, layered=Studio.warm)
        split[:] = panes.sizes()
