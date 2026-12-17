"""Run .venv/bin/python examples/style_playground.py."""
from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button


DEFAULTS = {
    "Compact": dict(font_size=-2, weight=100, background=(0.02, 0.05, 0.07), radius=-3, margin=-1),
    "Glow": dict(font_size=4, weight=300, background=(0.01, 0.25, 0.19), radius=14, margin=3),
    "Dusk": dict(font_size=2, weight=-100, background=(0.17, 0.05, 0.22), radius=5, margin=1),
}
ACCENT = style(font_size=2, weight=200, background=(0.19, 0.07, 0.01), radius=6, margin=1)


@save
class Playground:
    settings = dict(preset="Glow", accent=False, bypass=False,
                    looks={name: look.copy() for name, look in DEFAULTS.items()})
    tab = "Collection"
    tracks = {
        "Keys": {"Level": 0.85, "Pan": -0.2, "Muted": False},
        "Bass": {"Level": 0.72, "Pan": 0.0, "Muted": False},
        "Drums": {"Level": 0.64, "Pan": 0.3, "Muted": True},
    }


@gui(height=None)
def tabs(input_value: str, choices=()):
    selected = input_value
    for index, label in enumerate(choices):
        if index:
            imgui.same_line()
        with style(background=(0.04, 0.24, 0.28)) if label == input_value else style():
            if draw_button(label, key=label, width=None)[0]:
                selected = label
    return selected != input_value, selected


@gui(height=None, tint=(0.09, 0.10, 0.14, 1.0))
def card(input_value: dict, title=""):
    pressed, _ = draw_button("Unmute" if input_value["Muted"] else "Mute", width=None)
    if pressed:
        input_value["Muted"] = not input_value["Muted"]
    imgui.same_line()
    imgui.text(title)
    changed, _ = draw_any(input_value, expand=1)
    return pressed or changed, input_value


@gui(scroll=True)
def preview(input_value: dict, tab="Collection"):
    if tab == "Collection":
        return draw_any(input_value, expand=3)
    changed = False
    for title, track in input_value.items():
        edited, _ = card(track, key=title, title=title)
        changed |= edited
    return changed, input_value


@gui(scroll=True)
def inspector(input_value: dict):
    changed, name = tabs(input_value["preset"], choices=tuple(DEFAULTS))
    input_value["preset"] = name
    looks = input_value["looks"]
    edited, _ = draw_any(looks[name], key=name, expand=2, height=None)
    if draw_button("Reset " + name, width=None)[0]:
        looks[name] = DEFAULTS[name].copy()
        changed = True
    if draw_button("Remove accent" if input_value["accent"] else "Add accent")[0]:
        input_value["accent"] = not input_value["accent"]
        changed = True
    if draw_button("Show styled" if input_value["bypass"] else "Show original")[0]:
        input_value["bypass"] = not input_value["bypass"]
        changed = True
    return changed or edited, input_value


@gui
def stage(input_value: dict, look=(), accent=False, bypass=False):
    _, Playground.tab = tabs(Playground.tab, choices=("Collection", "Cards"))
    with style() if bypass else style(**dict(look)):
        with ACCENT if accent and not bypass else style():
            return preview(input_value, tab=Playground.tab)


@os_window(width=960, height=650)
def style_playground():
    with columns(("Inspector", "Preview"), sizes=(360, None), padding=10) as panes:
        with panes.cell("Inspector"):
            _, settings = inspector(Playground.settings)
        with panes.cell("Preview"):
            stage(Playground.tracks, look=tuple(settings["looks"][settings["preset"]].items()),
                  accent=settings["accent"], bypass=settings["bypass"])
