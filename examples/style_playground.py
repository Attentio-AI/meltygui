"""Run .venv/bin/python examples/style_playground.py. Inspector edits rewrite the presets below."""
from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button


@save(to_code=True)
class Compact:
    font_size = -2
    weight = -100
    background = (0.01, 0.04, 0.06)
    radius = -3
    margin = -1


@save(to_code=True)
class Glow:
    font_size = 3
    weight = 300
    background = (0.02, 0.32, 0.23)
    radius = 16
    margin = 4


@save(to_code=True)
class Dusk:
    font_size = 1
    weight = 100
    background = (0.15, 0.04, 0.22)
    radius = 6
    margin = 2


presets = {cls.__name__: (cls, Source(cls)) for cls in (Compact, Glow, Dusk)}
warm = style(background=(0.22, 0.07, 0.0), font_size=2, radius=4)


@save
class Studio:
    preset = "Dusk"
    tab = "Collection"
    warmth = False
    bypass = False
    lights = {
        "Key": {"Enabled": True, "Power": 1.2, "Angle": 45},
        "Fill": {"Enabled": True, "Power": 0.6, "Angle": -30},
        "Rim": {"Enabled": False, "Power": 0.9, "Angle": 125},
    }


def tabs(selected, options):
    for index, title in enumerate(options):
        if index:
            imgui.same_line()
        with style(background=(0.08, 0.26, 0.38)) if selected == title else style():
            if draw_button(title, name=title, width=None)[0]:
                selected = title
    return selected


def toggle(label, active):
    with style(background=(0.08, 0.26, 0.38)) if active else style():
        return active ^ draw_button(label, name=label, width=None)[0]


@gui(scroll=True)
def inspector(input_value: tuple):
    selected, warmth, bypass = input_value
    selected = tabs(selected, presets)
    _, source = presets[selected]
    edited, _ = draw_any(source, name=selected + " settings", expand=1, height=None)
    warmth = toggle("Warm layer", warmth)
    imgui.same_line()
    bypass = toggle("Bypass", bypass)
    result = selected, warmth, bypass
    return edited or result != input_value, result


@gui(scroll=True)
def preview(input_value: dict, preset=None, warmth=False, bypass=False):
    Studio.tab = tabs(Studio.tab, ("Collection", "Cards"))
    if bypass:
        return content(input_value, tab=Studio.tab)
    with style(preset):
        with warm if warmth else style():
            return content(input_value, tab=Studio.tab)


@gui(height=None)
def content(input_value: dict, tab="Collection"):
    if tab == "Collection":
        return draw_any(input_value, name="Lighting", expand=3, height=None)
    changed = False
    for title, light in input_value.items():
        pressed, _ = draw_button("Solo " + title, name=title, width=1e8)
        if pressed:
            for other, settings in input_value.items():
                settings["Enabled"] = other == title
        edited, _ = draw_any(light, name=title + " controls", expand=1, height=None)
        changed |= pressed or edited
    return changed, input_value


@os_window(width=920, height=620)
def style_playground():
    with columns(("Inspector", "Preview"), sizes=(340, 580), padding=12) as panes:
        with panes.cell("Inspector"):
            _, (Studio.preset, Studio.warmth, Studio.bypass) = inspector(
                (Studio.preset, Studio.warmth, Studio.bypass)
            )
        with panes.cell("Preview"):
            preset, _ = presets[Studio.preset]
            preview(Studio.lights, preset=preset, warmth=Studio.warmth, bypass=Studio.bypass)
