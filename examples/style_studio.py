"""Run .venv/bin/python examples/style_studio.py to edit a look beside one live preview."""
import os
import tomllib
from contextlib import ExitStack
from pathlib import Path
from typing import ClassVar

import meltygui.effects
from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.hdr_color import linear_to_srgb, srgb_to_linear
from meltygui.rust import draw_any, draw_bool, draw_tabs


def tone(color, brightness, saturation):
    """Adjust a fill in linear Rec. 2020, with brightness in stops."""
    gain = 2.0 ** min(brightness, 128.0)

    def background(parent, delta):
        rgba = parent + delta + color
        r, g, b = map(srgb_to_linear, rgba[:3])
        y = .2627 * r + .6780 * g + .0593 * b
        rgb = (linear_to_srgb(gain * (y + (1.0 + saturation) * (c - y))) for c in (r, g, b))
        return (*rgb, rgba[3])

    return background


silk = meltygui.effect("""
    vec2 uv = p / size;
    float x = uv.x * 5.8;
    float y = (uv.y - 0.52) * 4.6;
    float d = y + 0.65 * sin(x + 0.9 * y) + 0.27 * cos(1.7 * x - y);
    float a = 0.5 + 0.5 * cos(x - 1.2 * d);
    vec3 ink = mix(vec3(0.018, 0.18, 0.87), vec3(1.08, 0.09, 0.21), a);
    vec3 light = mix(vec3(0.07, 1.09, 1.0), vec3(1.23, 0.62, 0.15), a);
    vec3 base = vec3(0.009, 0.013, 0.038);
    base += ink * exp(-2.2 * abs(d)) + light * exp(-9.0 * abs(d - 0.18));
    float line = abs(fract(7.0 * d) - 0.5);
    base += (0.12 + 0.25 * ink) * (1.0 - smoothstep(0.0, 0.045, line));
    return vec4(base, 1.0);
""")
gloss = meltygui.effect("""
    float t = 1.0 - p.y / max(size.y, 1.);
    return color + vec4(vec3(t*t*shine), 0.);
""", shine=0.025)

rim = meltygui.effect("""
    float edge = exp(-abs(shape(p)) / max(spread, 0.01));
    return color + vec4(ink * edge * strength, 0.);
""", ink=(0.16, 0.82, 1.15), strength=0.38, spread=3.)



@save(to_code=True)
class StylePresets:
    class Ours:
        margin = 7
        outline = 2
        radius = 10

        @staticmethod
        def background(parent, delta):
            offset = 0.09
            return parent + delta + offset

    class RootStyle:
        background = tone((0.016, 0.008, 0.094), brightness=0., saturation=0.)
        font_color = (0.3859592013888889, 0.3859592013888889, 0.3859592013888889)
        weight = lambda parent, delta: parent + delta + 1
        radius = (22, 13, 19, 36)
        margin = (11, 0, 3, 0)
        level = 0.42
        font_size: ClassVar[list] = [0, -1]
        effect = meltygui.effects.shadow(strength=0.26, blur=0.3, offset=(0., 6.96))

    class Prism(RootStyle):
        radius = 24
        effect = meltygui.effects.glass(blur=0., frost=0.09, bend=28., bevel=26., zoom=1.45, shine=0.3)

    class Plain:
        background = (0.0, 0.0, 0.0)
        font_size = -1

    class Glass:
        test = 69
        effect = meltygui.effects.glass(blur=18.0678723869745, frost=0.4105, bend=0.5222, bevel=0.93416536,
                                        zoom=1.238674752, shine=0.13)

        @staticmethod
        def background(parent, delta):
            offset = 0.01
            return parent + delta + offset


    class Frost:
        radius = 49
        effect = meltygui.effects.glass(blur=10.99364, frost=0.43, bend=8., bevel=26., zoom=1., shine=0.3)



    class Blur:
        effect = meltygui.effects.blur(radius=10.32)

    class Shadow:
        effect = meltygui.effects.shadow(offset=(0., 6.), blur=12., strength=0.35, tint=(0., 0., 0.), reach=32.)

    class Studio:
        font = "Inter"
        radius = 5
        background = tone((0.035, 0.095, 0.14), brightness=0., saturation=0.)
        effect = gloss(shine=0.025)

    class Compact:
        font_size = -3
        font = "JetBrains Mono"
        background = (0.04, 0.04, 0.05)
        margin = -1
        radius = 1
        outline = 1.

    class Glow:
        background = (0.1, 0.025, 0.17)
        radius = 13
        effect = rim(ink=(0.78, 0.23, 1.22), strength=0.38, spread=3.)

    class Layered:
        background: ClassVar[list] = [(0.06, 0.29, 0.27), (0.045, 0.025, 0.06)]
        radius: ClassVar[list] = [18, -2]
        outline = 1.
        effect = gloss(shine=0.025)

    class Dusk:
        background = tone((0.016, 0.008, 0.094), brightness=0., saturation=0.)
        font_color = (0.45, 0.45, 0.55)
        weight = 41
        radius = (14, 26, 17, 18)
        margin = (8, 0, 4, 4)
        level = 0.42
        font_size: ClassVar[list] = [0, -1]
        effect = meltygui.effects.shadow(strength=0.26, blur=0.3, offset=(0., 6.96))


@save
class SampleData:
    nested_data: ClassVar[dict] = {"key1": "value1", "key2": "value2", "nested": {"nested_key": "nested_value"}}
    tree = None
    albums: ClassVar[dict] = {
        "Tides": {"Title": "Low water", "Artist": "Linen", "Year": 2023, "Favorite": True,
                  "Color": (-0.06, 0.86, 0.72)},
        "Signals": {"Title": "Night radio", "Artist": "West End", "Year": 2025, "Favorite": False,
                    "Color": (1.22, 0.46, 0.13)},
        "Orbits": {"Title": "Blue hour", "Artist": "Linen", "Year": 2024, "Favorite": True,
                   "Color": (0.62, 0.40, 1.06)},
        "Field notes": {"Title": "Soft focus", "Artist": "Nightjar", "Year": 2026, "Favorite": False,
                        "Color": (0.38, 0.71, 0.98)},
    }


STYLE_SOURCE = Source(StylePresets)
PRESETS = tuple(name for name, value in vars(StylePresets).items() if isinstance(value, type))
SAMPLES = ("imgui.text", "Data", "Tree", "Cards", "Form", "Entry Points")
entry_points_path = Path.home() / "Desktop/entry-points/main.py"
draw_entry_points = meltygui.gui_module(entry_points_path, height=None) if entry_points_path.is_file() else None

@save
class Studio:
    view = "Data"
    layers: ClassVar[list] = ["Glass"]
    background = True


@os_window(initial={"width": 800, "height": 600})
def style_studio(width, height):
    with columns(2) as (style_edit, preview):
        with style_edit, style(StylePresets.Ours):
            draw_any(StylePresets)
        with preview:
            if Studio.background:
                _, top = imgui.get_cursor_screen_pos()
                draw = imgui.get_window_draw_list()
                with style(effect=silk):
                    draw.add_rect_filled(0, top, width, height, (1., 1., 1.))
                for x in range(24, int(width), 52):
                    draw.add_line(x, top, x, height, (1., 1., 1., .24))
                draw.add_rect_filled(0, top, width, height, (.04, .06, .12, .52))

            draw_preview()


@gui
def draw_preview():
    if Studio.view not in SAMPLES:
        Studio.view = "Data"

    _, Studio.view = draw_tabs(Studio.view, options=SAMPLES)
    _, Studio.layers = draw_tabs(Studio.layers, options=PRESETS, name="looks")
    _, Studio.background = imgui.checkbox("Background", Studio.background)

    with ExitStack() as stack:
        for name in Studio.layers:
            if name in PRESETS:
                with style(getattr(StylePresets, name)):
                    if Studio.view == "imgui.text":
                        imgui.text("Hello, world!")
                    if Studio.view == "Data":
                        draw_any(SampleData.nested_data)
                    elif Studio.view == "Tree":
                        if SampleData.tree is None:
                            SampleData.tree = dependencies()
                        draw_any(SampleData.tree, expand=6, name="tree")
                    elif Studio.view == "Cards":
                        cards(SampleData.albums)
                    elif Studio.view == "Form":
                        form(SampleData.albums)
                    elif Studio.view == "Entry Points":
                        draw_entry_points(name="entrypoints")


@gui(scroll=True)
def cards(input_value: dict):
    changed = False
    for name, album in input_value.items():
        edited, _ = cover(album, key=name)
        changed |= edited
        imgui.dummy(0, 10)
    return changed, input_value


@gui(height=None)
def cover(input_value: dict, width=0.0):
    album = input_value
    draw = imgui.get_window_draw_list()
    h = 128
    paper = (0.115, 0.14, 0.20)
    draw.add_rect_filled(0, 0, width, h, paper, 12)
    draw.add_rect(0, 0, width, h, (0.30, 0.38, 0.44), 12)
    draw.add_rect_filled(12, 12, 116, h - 12, album["Color"], 8)
    draw.add_rect_filled(32, 32, 96, h - 32, paper, 6)
    draw.add_rect_filled(52, 52, 76, h - 52, album["Color"], 4)
    imgui.set_cursor_pos((130, 14))
    imgui.text(album["Title"])
    imgui.set_cursor_pos((130, 44))
    imgui.text(f'{album["Artist"]}    {album["Year"]}')
    imgui.set_cursor_pos((130, 78))
    changed, album["Favorite"] = draw_bool(album["Favorite"], width=80)
    imgui.same_line()
    imgui.text("Favorite")
    imgui.set_cursor_pos((0, h))
    imgui.dummy(0, 0)
    return changed, album


@gui(scroll=True)
def form(input_value: dict):
    # These are the same records shown on Cards.
    changed = False
    for name, album in input_value.items():
        imgui.text(name)
        edited, _ = draw_any(album, height=164, key=name)
        changed |= edited
        imgui.dummy(0, 12)
    return changed, input_value


def dependencies():
    lock = Path(__file__).resolve().parents[1] / "uv.lock"
    if not lock.exists():
        return {"Albums": SampleData.albums}
    with lock.open("rb") as stream:
        packages = tomllib.load(stream)["package"]
    by_name = {p["name"]: p for p in packages}
    versions = {(p["name"], p["version"]): p for p in packages}

    def branch(pkg, path):
        data = {"version": pkg["version"]}
        children = pkg.get("dependencies", ())
        for ref in sorted(children, key=lambda item: -len(by_name[item["name"]].get("dependencies", ()))):
            child = ref["name"]
            if child in path:
                continue
            version = ref.get("version")
            target = versions[child, version] if version else by_name[child]
            label = f"{child} {version}" if version else child
            data[label] = branch(target, (*path, child))
        data["wheels"] = len(pkg.get("wheels", ()))
        if "sdist" in pkg:
            data["source"] = pkg["sdist"].copy()
        return data

    return {name: branch(by_name[name], (name,)) for name in ("meltygui", "torch", "pytest") if name in by_name}
