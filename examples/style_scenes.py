"""Edit a view, then press Run edits."""
from contextlib import nullcontext

from meltygui import effect, gui, gui_module, imgui, style
from meltygui.rust import (
    draw_any,
    draw_bool,
    draw_button,
    draw_collection,
    draw_color,
    draw_float,
    draw_int,
    draw_str,
)


def render(view, value, layers, applied):
    def scope(knobs):
        if applied and knobs["Enabled"]:
            return layer(knobs)
        return nullcontext()

    base, overlay = layers
    with scope(base), scope(overlay):
        view(value)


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


@gui
def tree(input_value: dict):
    # An editable copy of the dependencies in uv.lock.
    return draw_any(input_value, expand=6)


@gui
def entry_points(input_value: str):
    # The comparison uses the real launcher and the user's normal settings.
    launch = gui_module(input_value)
    launch(name="Entry Points")


def layer(knobs):
    return style(**properties(knobs))


def properties(knobs):
    """A number adds once. A rule works with the new parent."""

    text = knobs["Text"]
    fill = knobs["Fill"]
    shape = knobs["Shape"]
    gap = knobs["Spacing"]
    rules = knobs["Rules"]

    def amount(value, mode):
        if mode == "Flat":
            return lambda: value
        if mode == "Relative":
            return lambda parent, delta: parent + delta + value
        return value

    rgba = (*fill["background"], fill["alpha"])
    background = amount(rgba, fill["mode"].name)
    if fill["mode"].name == "Flat":
        solid = (*fill["background"], 1.0 + fill["alpha"])
        background = lambda: solid
    size = amount(text["font_size"], text["mode"].name)
    if rules["Use stops"]:
        background = [background, rules["Inner color"]]
        size = [size, rules["Inner size"]]

    corners = tuple(shape["radius"] + n for n in shape["Corners"].values())
    margins = tuple(gap["margin"] + n for n in gap["Sides"].values())
    props = dict(  # noqa: C408 - mirror the style keyword arguments
        background=background,
        font_size=size,
        font=text["font"] or None,
        weight=text["weight"],
        level=rules["level"],
        radius=amount(corners, shape["mode"].name),
        outline=amount(shape["outline"], shape["mode"].name),
        margin=amount(margins, gap["mode"].name),
        hierarchy=rules["hierarchy"]
    )
    fx = effects(knobs["Effects"])
    inside = {}
    if fx:
        props["effect"] = fx
        inside[object] = style(effect=fx)
    if rules["Checkboxes"]:
        inside[draw_bool] = style(view=checkbox, effect=fx or None)

    target = rules["inside"].name
    if target == "All":
        return {**props, "inside": inside}
    matches = {
        "Numbers": (draw_int, draw_float),
        "Fields": (draw_int, draw_float, draw_str, draw_bool, draw_color),
        "Collections": (draw_collection,),
        "Buttons": (draw_button, draw_bool)
    }
    for view in matches[target]:
        replacement = checkbox if view is draw_bool and rules["Checkboxes"] else None
        inside[view] = style(**props, view=replacement)
    inside.pop(object, None)
    return {"inside": inside}


@gui(height=None)
def checkbox(input_value: bool, editable=True):
    changed, value = imgui.checkbox("##value", input_value)
    return (changed, value) if editable else (False, input_value)


def effects(values):
    """Stack any combination. Each stage sees the previous color."""
    stages = []
    if values["Shadow"]:
        stages.append(effect("""
            float d = shape(p - vec2(0.0, fall));
            float a = 1.0 - smoothstep(-blur, blur, d);
            return vec4(0., 0., 0., strength * a);
        """, strength=values["Shadow"], fall=values["Drop"],
            blur=max(0.01, values["Blur"]),
            reach=abs(values["Drop"]) + abs(values["Blur"])))
    if values["Gloss"]:
        stages.append(effect("""
            float t = 1.0 - p.y / max(size.y, 1.);
            return color + vec4(vec3(t*t*shine), 0.);
        """, shine=values["Gloss"]))
    if values["Rim"]:
        stages.append(effect("""
            float edge = exp(-abs(shape(p)) / spread);
            return color + vec4(ink * edge * strength, 0.);
        """, ink=values["Tint"], strength=values["Rim"],
            spread=max(0.01, values["Width"])))
    return stages
