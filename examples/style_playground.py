"""Run .venv/bin/python examples/style_playground.py. Both tabs edit the same mix."""
from contextlib import nullcontext

from meltygui import Source, columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_button, draw_int



@save(to_code=True)
class Compact:
    font_size = -2
    weight = -100
    background = (0.025, 0.035, 0.045)
    radius = -3
    margin = 1


@save(to_code=True)
class Glow:
    font_size = 7
    weight = 300
    background = (0.01, 0.29, 0.21)
    radius = 16
    margin = 6


@save(to_code=True)
class Dusk:
    font_size = 2
    weight = 100
    background = (0.15, 0.055, 0.22)
    radius = 7
    margin = 4


PRESETS = {preset.__name__: (preset, Source(preset)) for preset in (Compact, Glow, Dusk)}
ACTIVE = style(background=(0.03, 0.24, 0.32))
LIFT = style(font_size=lambda parent, delta: parent + delta + 1, radius=4)


@save
class Studio:
    preset = "Dusk"
    tab = "Cards"
    lift = False
    bypass = False
    mix = {
        "Rain": {"Level": 42, "Pan": -20, "Mute": False},
        "Waves": {"Level": 65, "Pan": 15, "Mute": False},
        "Wind": {"Level": 18, "Pan": 0, "Mute": True},
    }


@gui(height=None, tint=(0.07, 0.09, 0.13, 1.0))
def track(input_value: dict, title=""):
    imgui.text(title)
    imgui.same_line()
    changed, _ = draw_button("Unmute" if input_value["Mute"] else "Mute", width=138)
    if changed:
        input_value["Mute"] = not input_value["Mute"]
    for field in ("Level", "Pan"):
        if field == "Pan":
            imgui.same_line()
        imgui.text(field)
        imgui.same_line()
        edited, input_value[field] = draw_int(input_value[field], key=field, width=82)
        changed |= edited
    return changed, input_value


@gui(scroll=True)
def cards(input_value: dict):
    changed = False
    for title, channel in input_value.items():
        edited, _ = track(channel, title=title, key=title)
        changed |= edited
    return changed, input_value


@gui(width=None, height=None)
def draw_tabs(input_value: str, choices=()):
    selected = input_value
    for index, label in enumerate(choices):
        if index:
            imgui.same_line()
        with ACTIVE if label == input_value else style():
            pressed, _ = draw_button(label, width=None, key=label)
        if pressed:
            selected = label
    return selected != input_value, selected


@gui
def toolbar(input_value: tuple):
    tab, lift, bypass = input_value
    _, tab = draw_tabs(tab, choices=("Cards", "Collection"))
    imgui.same_line()
    with ACTIVE if lift else style():
        toggle, _ = draw_button("Lift", width=None)
    imgui.same_line()
    with ACTIVE if bypass else style():
        compare, _ = draw_button("Bypass", width=None)
    value = tab, lift ^ toggle, bypass ^ compare
    return value != input_value, value


@os_window(width=1080, height=640)
def style_playground(split: list):
    with columns(("Style", "Preview"), sizes=split or (340, 580), padding=8) as panes:
        with panes.cell("Style"):
            with rows(("Preset", "Properties"), fixed=(42, None)) as left:
                with left.cell("Preset"):
                    _, Studio.preset = draw_tabs(Studio.preset, choices=tuple(PRESETS), key="preset")
                preset, source = PRESETS[Studio.preset]
                with left.cell("Properties"):
                    draw_any(source, key=Studio.preset)
        with panes.cell("Preview"):
            with rows(("Tabs", "Mix"), key="preview", fixed=(42, None)) as right:
                with right.cell("Tabs"):
                    _, (Studio.tab, Studio.lift, Studio.bypass) = toolbar(
                        (Studio.tab, Studio.lift, Studio.bypass))
                with right.cell("Mix"):
                    base = nullcontext() if Studio.bypass else style(preset)
                    layer = LIFT if Studio.lift and not Studio.bypass else nullcontext()
                    with base, layer:
                        if Studio.tab == "Cards":
                            cards(Studio.mix)
                        else:
                            draw_any(Studio.mix)
        split[:] = panes.sizes()
