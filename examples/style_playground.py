"""Run .venv/bin/python examples/style_playground.py. All five values are offsets."""
from contextlib import nullcontext

from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_float


def offsets(size, weight, color, radius, margin):
    return dict(font_size=size, weight=weight, background=color, radius=radius, margin=margin)


PRESETS = {
    "Compact": offsets(-3, -100, (0.015, 0.035, 0.025), -3, -1.0),
    "Glow": offsets(5, 300, (0.01, 0.24, 0.32), 14, 3.0),
    "Dusk": offsets(2, 100, (0.15, 0.055, 0.17), 5, 1.5),
}


@save
class Playground:
    preset = "Glow"
    edits = {name: values.copy() for name, values in PRESETS.items()}
    tab = "Cards"
    layer = False
    bypass = False
    tracks = {
        "Rain on glass": {"Level": 0.72, "Playing": True, "Echo": {"Delay": 120, "Mix": 0.25}},
        "Distant thunder": {"Level": 0.46, "Playing": False, "Echo": {"Delay": 350, "Mix": 0.6}},
        "Night train": {"Level": 0.38, "Playing": True, "Echo": {"Delay": 210, "Mix": 0.1}},
    }


def choice(current, options):
    for i, name in enumerate(options):
        if i:
            imgui.same_line()
        with style(background=(0.02, 0.24, 0.26), weight=200) if current == name else nullcontext():
            if draw_button(name, key=name, width=None)[0]:
                current = name
    return current


@gui(height=None, padding=14)
def card(input_value: dict, title=""):
    imgui.text(title)
    imgui.dummy(0.0, 4.0)
    pressed, _ = draw_button("Pause" if input_value["Playing"] else "Play", width=96)
    if pressed:
        input_value["Playing"] = not input_value["Playing"]
    imgui.same_line()
    changed, input_value["Level"] = draw_float(input_value["Level"])
    imgui.text("Echo mix")
    imgui.same_line()
    echo = input_value["Echo"]
    mixed, echo["Mix"] = draw_float(echo["Mix"], key="mix")
    return pressed or changed or mixed, input_value


@gui(scroll=True)
def inspector(input_value: str):
    imgui.text("Relative offsets")
    imgui.dummy(0.0, 8.0)
    Playground.preset = choice(Playground.preset, PRESETS)
    imgui.dummy(0.0, 12.0)
    name = Playground.preset
    values = Playground.edits[name]
    edited, _ = draw_any(values, key=name + " edits", expand=2, height=None)
    imgui.dummy(0.0, 10.0)
    reset = draw_button("Reset " + name, width=None)[0]
    if reset:
        Playground.edits[name] = PRESETS[name].copy()
    return edited or reset or name != input_value, name


@gui(scroll=True)
def preview(input_value: tuple):
    Playground.tab = choice(Playground.tab, ("Cards", "Collection"))
    imgui.same_line()
    Playground.layer = choice("Warm" if Playground.layer else "Base", ("Base", "Warm")) == "Warm"
    imgui.same_line()
    if draw_button("Show style" if Playground.bypass else "Bypass", width=None)[0]:
        Playground.bypass = not Playground.bypass
    imgui.dummy(0.0, 12.0)
    active = not Playground.bypass
    warm = style(background=(0.19, 0.06, 0.01), radius=6, font_size=2, weight=100)
    with style(**Playground.edits[Playground.preset]) if active else nullcontext(), warm if active and Playground.layer else nullcontext():
        if Playground.tab == "Collection":
            draw_any(Playground.tracks, expand=3)
        else:
            for title, track in Playground.tracks.items():
                card(track, title=title, key=title, tint=(0.06, 0.08, 0.11, 1.0))


def playground():
    with columns(("Style", "Preview"), sizes=(340, 590), padding=16) as panes:
        with panes.cell("Style"):
            inspector(Playground.preset)
        with panes.cell("Preview"):
            preview((Playground.preset, *Playground.edits[Playground.preset].values()))


if __name__ == "__main__":
    os_window(name="Style playground", app_id="aspen-style", width=960, height=610)(playground)
