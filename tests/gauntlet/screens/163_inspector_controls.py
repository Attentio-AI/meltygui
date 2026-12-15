import array

import meltygui_imgui as imgui

TITLE = "Object Inspector"
SIZE = (1000, 720)

# Layout values
LABEL_WIDTH = 92          # where the control column starts, right of a row label
ROW_GAP = 6
PANEL_PADDING = 10
SWATCH = 22               # colour swatch box
CHANNEL_W, CHANNEL_H = 34, 110
PLOT_H = 80
NOTES_H = 110
PANEL_MIN, PANEL_MAX = 300, 480

FONTS = {"title": ("sans-bold", 18), "mono": ("mono", 13)}
FONT = {}
IMAGES = {}
IMAGE = {}

STATE = {
    "object": "Lounge chair, mesh chair_lo_01 (2 materials)",
    "panel_width": 380,
    "show_transform": True,
    "show_material": True,
    "show_histogram": True,
    "position": [0.0, 0.42, -1.5],
    "rotation": [0.0, 35.0, 0.0],
    "scale": [1.0, 1.0, 1.0],
    "albedo": [0.72, 0.55, 0.38],
    "emission": [0.0, 0.0, 0.0],
    "palette": [[0.72, 0.55, 0.38], [0.18, 0.22, 0.27], [0.91, 0.89, 0.84], [0.55, 0.12, 0.10], [0.20, 0.45, 0.33]],
    "roughness": 0.45,
    "metalness": 0.10,
    "channels": 4,
    "levels": [0.80, 0.35, 0.60, 1.00, 0.20, 0.50],
    "bins": [3, 5, 8, 12, 18, 26, 31, 28, 22, 17, 12, 9, 6, 4, 2, 1],
    "curve": [1.0, 0.92, 0.78, 0.6, 0.45, 0.31, 0.2, 0.12, 0.07, 0.04, 0.02, 0.01],
    "layers": ["Base", "Cushion", "Frame", "Stitching", "Shadow catcher"],
    "layer": 0,
    "bake": 0.62,
    "search": "",
    "description": (
        "Chair mesh with a fabric cushion and a powder coated steel frame. Albedo follows the "
        "walnut tone of the reference photo; roughness is kept high so the fabric reads matte under "
        "the studio light. Scale is locked to the real chair (0.92 m seat height) so the lounge "
        "scene keeps its proportions when the object is dropped into it."
    ),
    "notes": (
        "Frame: reduce metalness below 0.2 before baking, the viewport looks too chrome.\n"
        "Cushion stitching uses the normal map from set B, see the layer list.\n"
        "Bake at 2048 px for the hero shot only."
    ),
}


class face:
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def triple(values):
    return (list(values) + [0.0, 0.0, 0.0])[:3]  # a short or empty vector still draws


def row(label):
    imgui.align_text_to_frame_padding()
    imgui.text(label)
    imgui.same_line(LABEL_WIDTH)
    imgui.push_item_width(-1)


def end_row():
    imgui.pop_item_width()


def vector_row(label, key, speed, lo, hi):
    row(label)
    changed, value = imgui.drag_float3(f"##{key}", *triple(STATE[key]), speed, lo, hi)
    if changed:
        STATE[key] = list(value)
    end_row()


def transform_section():
    imgui.set_next_item_open(STATE["show_transform"])
    STATE["show_transform"], _ = imgui.collapsing_header("Transform", None)
    if not STATE["show_transform"]:
        return
    vector_row("Position", "position", 0.01, -10.0, 10.0)
    vector_row("Rotation", "rotation", 0.5, -180.0, 180.0)
    vector_row("Scale", "scale", 0.01, 0.01, 10.0)


def swatch_row():
    imgui.align_text_to_frame_padding()
    imgui.text("Palette")
    imgui.same_line(LABEL_WIDTH)
    for i, colour in enumerate(STATE["palette"]):
        imgui.push_id(f"swatch{i}")
        if imgui.color_button(f"colour{i}", *triple(colour), 1.0, 0, SWATCH, SWATCH):
            STATE["albedo"] = list(colour)
        imgui.pop_id()
        imgui.same_line(0, ROW_GAP)
    imgui.new_line()


def slider_row(label, key):
    row(label)
    changed, value = imgui.slider_float(f"##{key}", STATE[key], 0.0, 1.0, "%.2f")
    if changed:
        STATE[key] = value
    end_row()


def channel_sliders():
    count = max(0, min(STATE["channels"], len(STATE["levels"])))
    imgui.align_text_to_frame_padding()
    imgui.text("Channels")
    imgui.same_line(LABEL_WIDTH)
    for i in range(count):
        imgui.push_id(f"channel{i}")
        changed, value = imgui.v_slider_float(f"##level{i}", CHANNEL_W, CHANNEL_H, STATE["levels"][i], 0.0, 1.0, f"{i}")
        if changed:
            STATE["levels"][i] = value
        imgui.pop_id()
        imgui.same_line(0, ROW_GAP)
    imgui.new_line()


def material_section():
    imgui.set_next_item_open(STATE["show_material"])
    STATE["show_material"], _ = imgui.collapsing_header("Material", None)
    if not STATE["show_material"]:
        return
    row("Albedo")
    changed, value = imgui.color_edit3("##albedo", *triple(STATE["albedo"]))
    if changed:
        STATE["albedo"] = list(value)
    end_row()
    row("Emission")
    changed, value = imgui.color_edit3("##emission", *triple(STATE["emission"]))
    if changed:
        STATE["emission"] = list(value)
    end_row()
    swatch_row()
    slider_row("Roughness", "roughness")
    slider_row("Metalness", "metalness")
    channel_sliders()


def bake_row():
    imgui.align_text_to_frame_padding()
    imgui.text("Bake")
    imgui.same_line(LABEL_WIDTH)
    imgui.progress_bar(STATE["bake"], (-1, 22), f"Baking {round(STATE['bake'] * 100)}%")


def histogram_section(width):
    _, STATE["show_histogram"] = imgui.checkbox("Show histogram", STATE["show_histogram"])
    if not STATE["show_histogram"]:
        return
    values = array.array("f", STATE["bins"])
    if values:
        imgui.plot_histogram("##histogram", values, len(values), 0, "Luminance", 0.0, 40.0, (width, PLOT_H))
    else:
        imgui.text_disabled("No samples")
    if STATE["curve"]:
        imgui.plot_lines("##falloff", array.array("f", STATE["curve"]), len(STATE["curve"]), 0, "Falloff",
                         0.0, 1.0, (width, PLOT_H))


def layer_list():
    count = len(STATE["layers"])
    if not count:
        imgui.text_disabled("No layers")
        return
    STATE["layer"] = min(STATE["layer"], count - 1)
    imgui.push_item_width(-1)
    _, STATE["layer"] = imgui.listbox("##layers", STATE["layer"], STATE["layers"], min(count, 5))
    imgui.pop_item_width()


def draw_left():
    with face("title"):
        imgui.text("Inspector")
    imgui.text_disabled(STATE["object"])
    imgui.separator()
    transform_section()
    material_section()
    imgui.spacing()
    bake_row()


def draw_right():
    width = imgui.get_content_region_available().x
    with face("title"):
        imgui.text("Analysis")
    histogram_section(width)
    imgui.separator()
    imgui.align_text_to_frame_padding()
    imgui.text("Layers")
    imgui.same_line(LABEL_WIDTH)
    layer_list()
    imgui.separator()
    imgui.push_item_width(-1)
    _, STATE["search"] = imgui.input_text_with_hint("##search", "Search notes", STATE["search"], 128)
    imgui.pop_item_width()
    imgui.text_wrapped(STATE["description"])
    imgui.spacing()
    imgui.text("Notes")
    _, STATE["notes"] = imgui.input_text_multiline("##notes", STATE["notes"], 2048, width, NOTES_H)


def draw():
    imgui.set_window_font_scale(1.0)
    STATE["panel_width"] = max(PANEL_MIN, min(STATE["panel_width"], PANEL_MAX))
    with imgui.begin_child("panel", STATE["panel_width"], 0, True):
        draw_left()
    imgui.same_line(0, ROW_GAP)
    with imgui.begin_child("analysis", 0, 0, True):
        draw_right()
