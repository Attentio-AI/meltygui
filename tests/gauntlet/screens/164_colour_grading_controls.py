import array
import math

import meltygui_imgui as imgui

TITLE = "Colour grading"
SIZE = (960, 640)

ITEM_GAP = 8                # ImGui default item spacing, used to split a row in halves
GAP = 24                    # between the blocks of the grading column
LEFT_WIDTH = 250            # presets panel
LABEL_ROOM = 120            # right-hand label room for drags and sliders
WHEEL_WIDTH = 200           # one colour wheel
SLIDER_COLUMN = 88          # one vertical slider with its caption under it
SLIDER_WIDTH = 56
CURVE_HEIGHT = 96
CURVE_SAMPLES = 32
HISTOGRAM_HEIGHT = 64
PRESET_ROWS = 8             # listbox height in items, at most
STATUS_HEIGHT = 48          # render row at the foot of the screen, with room under it
HEADING = (0.95, 0.78, 0.45, 1.0)
DIM = (0.62, 0.62, 0.66, 1.0)

WHEELS = ("Lift", "Gamma", "Gain")
SLIDERS = (("Exposure", "exposure", -4.0, 4.0), ("Contrast", "contrast", 0.0, 2.0), ("Saturation", "saturation", 0.0, 2.0))
CURVES = (("Luma", None), ("Red", 0), ("Green", 1), ("Blue", 2))   # None is the average of the three channels

PRESET_NOTES = {
    "Teal and Orange": "Pushes shadows toward teal and highlights toward orange. Good for night exteriors and "
                       "city scenes. Keep saturation under 1.1 so skin tones stay natural.",
    "Warm Dusk": "A low sun and a warm lift for golden hour. Raise gain on the red wheel a little and "
                 "keep the blue curve pulled down.",
    "Bleach Bypass": "Desaturated, high contrast, with a cool cast in the mids. Works for war and "
                     "crime scenes where the image should feel hard.",
    "Cold Night": "Blue lift in the shadows, neutral highlights, exposure a stop under. Use for moonlit "
                  "snow and interiors lit by screens.",
    "Film Print 2383": "A print emulation: soft toe in the shadows, a gentle shoulder in the highlights and "
                       "slightly lifted blacks. Apply it last, after the look.",
    "Black and White": "Saturation at zero with a red-filter mix on the channel curves. Check the luma "
                       "curve after changing the wheels, it sets the tonal range.",
    "Pastel Lift": "Lifted blacks and a soft gamma for a faded, airy look. Keep contrast near 0.9.",
}

STATE = {
    "lift": (0.08, 0.09, 0.12),
    "gamma": (1.0, 0.98, 0.95),
    "gain": (1.05, 1.0, 0.92),
    "offset": (0.0, 0.0, 0.0),
    "exposure": 0.35,
    "contrast": 1.1,
    "saturation": 0.9,
    "slider_height": 150,
    "curve_count": 3,
    "show_histogram": True,
    "advanced_open": True,
    "presets": ["Teal and Orange", "Warm Dusk", "Bleach Bypass", "Cold Night", "Film Print 2383",
                "Black and White", "Pastel Lift"],
    "preset": 0,
    "search": "",
    "mix": 0.8,
    "pivot": (0.5, 0.5),
    "working_space": "ACEScg",
    "output": "Rec.709, gamma 2.4",
    "grade_notes": "Hold the sky at 0.9 on the scope. Check the skin on shot 012 after the teal lift.",
    "render": 0.64,
    "frames": 240,
}


def vec(value, size=3):
    # A colour or vector from STATE, padded or cut to size: a shortened value must not break the draw.
    return (tuple(value) + (0.0,) * size)[:size]


def curve(channel):
    # One channel's curve over CURVE_SAMPLES points, from the wheels, exposure and contrast.
    lift, gamma, gain = (vec(STATE[key]) for key in ("lift", "gamma", "gain"))
    if channel is None:
        lift, gamma, gain = (sum(v) / 3 for v in (lift, gamma, gain))
    else:
        lift, gamma, gain = lift[channel], gamma[channel], gain[channel]
    exposure = 2.0 ** STATE["exposure"]
    values = []
    for i in range(CURVE_SAMPLES):
        x = i / (CURVE_SAMPLES - 1)
        y = gain * exposure * x ** (1.0 / max(gamma, 0.05)) + lift
        y = (y - 0.5) * STATE["contrast"] + 0.5
        values.append(min(1.0, max(0.0, y)))
    return array.array("f", values)


def histogram():
    # Bins of a bell that moves with exposure. Change the spread (0.02) to widen the peak.
    centre = 0.45 + 0.05 * STATE["exposure"]
    return array.array("f", [math.exp(-((i / 31 - centre) ** 2) / 0.02) * (1 + 0.3 * math.sin(i * 0.7))
                             for i in range(32)])


def offset_x(item_width, column=SLIDER_COLUMN):
    # Moves the cursor so the next item of item_width sits centred in a column.
    pos = imgui.get_cursor_pos()
    imgui.set_cursor_pos((pos.x + (column - item_width) / 2, pos.y))


def caption(text, column=SLIDER_COLUMN):
    offset_x(imgui.calc_text_size(text).x, column)
    imgui.text(text)


def presets_panel():
    imgui.text_colored("Presets", *HEADING)
    imgui.push_item_width(-1)
    _, STATE["search"] = imgui.input_text_with_hint("##search", "Search presets", STATE["search"], 64)
    imgui.pop_item_width()

    needle = STATE["search"].lower()
    visible = [name for name in STATE["presets"] if needle in name.lower()]
    imgui.push_item_width(-1)
    _, STATE["preset"] = imgui.listbox("##presets", STATE["preset"], visible, min(max(len(visible), 1), PRESET_ROWS))
    imgui.pop_item_width()

    selected = visible[STATE["preset"]] if 0 <= STATE["preset"] < len(visible) else "None"
    imgui.label_text("Selected", selected)
    imgui.label_text("Count", str(len(STATE["presets"])))

    half = (imgui.get_content_region_available().x - ITEM_GAP) / 2
    if imgui.button("Save preset", half, 0):
        pass
    imgui.same_line()
    if imgui.button("Reset", half, 0):
        pass

    imgui.spacing()
    imgui.separator()
    imgui.text_colored("Notes", *DIM)
    imgui.text_wrapped(PRESET_NOTES.get(selected, "Pick a preset to see what it does."))

    imgui.spacing()
    imgui.align_text_to_frame_padding()
    imgui.text("Mix")
    imgui.same_line()
    imgui.push_item_width(-1)
    _, STATE["mix"] = imgui.slider_float("##mix", STATE["mix"], 0.0, 1.0, "%.2f")
    imgui.pop_item_width()


def wheels_row():
    for i, name in enumerate(WHEELS):
        if i:
            imgui.same_line(0, GAP)
        key = name.lower()
        with imgui.begin_group():
            imgui.text(name)
            imgui.same_line()
            r, g, b = vec(STATE[key])
            imgui.color_button(f"##{key}_swatch", r, g, b, 1.0, 0, 24, 15)
            imgui.push_item_width(WHEEL_WIDTH)
            _, STATE[key] = imgui.color_edit3(f"##{key}", r, g, b)
            imgui.pop_item_width()


def sliders_and_curves():
    with imgui.begin_group():
        for label, key, lo, hi in SLIDERS:
            with imgui.begin_group():
                offset_x(SLIDER_WIDTH)
                _, STATE[key] = imgui.v_slider_float(f"##{key}", SLIDER_WIDTH, STATE["slider_height"],
                                                     STATE[key], lo, hi, "%.2f")
                caption(label)
                caption(f"{STATE[key]:.2f}")
            imgui.same_line(0, ITEM_GAP)

    imgui.same_line(0, GAP)
    with imgui.begin_group():
        imgui.text("Curves")
        shown = CURVES[:max(0, min(STATE["curve_count"], len(CURVES)))]
        avail = imgui.get_content_region_available().x
        plot_w = (avail - ITEM_GAP * (len(shown) - 1)) / len(shown) if shown else 0
        for i, (name, channel) in enumerate(shown):
            if i:
                imgui.same_line(0, ITEM_GAP)
            with imgui.begin_group():
                imgui.text(name)
                imgui.plot_lines(f"##curve_{name}", curve(channel), graph_size=(plot_w, CURVE_HEIGHT))


def grade_panel():
    imgui.text_colored("Colour wheels", *HEADING)
    wheels_row()
    imgui.spacing()
    imgui.push_item_width(-LABEL_ROOM)
    _, STATE["offset"] = imgui.drag_float3("Offset", *vec(STATE["offset"]), 0.005)
    imgui.pop_item_width()

    imgui.spacing()
    imgui.text_colored("Grade and curves", *HEADING)
    sliders_and_curves()

    if STATE["show_histogram"]:
        imgui.spacing()
        imgui.text("Histogram")
        imgui.plot_histogram("##histogram", histogram(), graph_size=(imgui.get_content_region_available().x,
                                                                     HISTOGRAM_HEIGHT))

    imgui.spacing()
    imgui.set_next_item_open(STATE["advanced_open"])
    STATE["advanced_open"], _ = imgui.collapsing_header("Advanced", None)
    if STATE["advanced_open"]:
        imgui.push_item_width(-LABEL_ROOM)
        _, STATE["pivot"] = imgui.drag_float2("Pivot", *vec(STATE["pivot"], 2), 0.01)
        imgui.pop_item_width()
        imgui.label_text("Working space", STATE["working_space"])
        imgui.label_text("Output", STATE["output"])
        imgui.text("Grade notes")
        _, STATE["grade_notes"] = imgui.input_text_multiline(
            "##grade_notes", STATE["grade_notes"], 256, imgui.get_content_region_available().x, 60)


def status_row():
    imgui.spacing()
    imgui.align_text_to_frame_padding()
    imgui.text("Render")
    imgui.same_line()
    bar_w = imgui.get_content_region_available().x
    done = round(STATE["render"] * STATE["frames"])
    imgui.progress_bar(STATE["render"], (bar_w, 19), f"{done} of {STATE['frames']} frames, {STATE['render']:.0%}")


def draw():
    body_h = max(0, imgui.get_content_region_available().y - STATUS_HEIGHT)
    imgui.set_window_font_scale(1.4)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.same_line()
    imgui.align_text_to_frame_padding()
    imgui.text_disabled("Shot 012, scene 4")
    imgui.separator()

    with imgui.begin_child("presets", LEFT_WIDTH, body_h, True):
        presets_panel()
    imgui.same_line()
    with imgui.begin_child("grade", 0, body_h, False):
        grade_panel()
    status_row()
