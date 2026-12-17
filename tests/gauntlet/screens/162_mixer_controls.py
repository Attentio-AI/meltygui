import array
import math

import meltygui_imgui as imgui

TITLE = "Mixer"
SIZE = (1100, 700)

FONTS = {"title": ("sans-bold", 18), "mono": ("mono", 12)}
FONT = {}
IMAGES = {}
IMAGE = {}


class face:  # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


# Sizes, in pixels: change these to tune the layout
STRIP_W = 118           # one channel strip, border included: six fit beside the side panel
STRIP_INNER = STRIP_W - 16
FADER_W = 34            # the vertical fader
METER_W = 12            # the level meter beside it
SIDE_W = 300            # the master and side panel on the right
SIDE_LABEL_W = 84       # where the controls start in a label row
SPECTRUM_H = 110
BUTTON_ROW_GAP = 4

COLOR_MUTE = (0.78, 0.22, 0.2, 1)
COLOR_SOLO = (0.86, 0.72, 0.18, 1)
COLOR_IDLE = (0.26, 0.27, 0.31, 1)
COLOR_METER_BG = (0.09, 0.09, 0.11, 1)
COLOR_METER_OK = (0.25, 0.75, 0.35, 1)
COLOR_METER_WARN = (0.95, 0.8, 0.2, 1)
COLOR_METER_HOT = (0.95, 0.3, 0.25, 1)


def channel(name, color, fader, pan, level):
    return {"name": name, "color": list(color), "fader": fader, "pan": pan,
            "level": level, "mute": False, "solo": False}


def spectrum_values(count=48):
    return [round(0.85 - i * 0.012 + 0.12 * math.sin(i * 0.7) * (1 - i / count), 3) for i in range(count)]


NOTES = ("Vocal is tracked on a separate take, so Vox needs the compressor "
         "re-checked after the chorus. Keys sit low in the mix until the bridge. "
         "Master limiter is set to catch peaks above minus one dB.")

STATE = {
    "channels": [
        channel("Kick", (0.9, 0.45, 0.2), 0.82, 0.0, 0.74),
        channel("Snare", (0.9, 0.7, 0.25), 0.7, 0.0, 0.61),
        channel("Hi-Hat", (0.6, 0.8, 0.35), 0.55, 0.3, 0.42),
        channel("Bass", (0.3, 0.55, 0.9), 0.78, -0.1, 0.66),
        channel("Gtr L", (0.55, 0.4, 0.85), 0.6, -0.6, 0.48),
        channel("Vox", (0.9, 0.35, 0.55), 0.9, 0.0, 0.88),
    ],
    "fader_height": 260,
    "master": {"fader": 0.8, "level": 0.72, "balance": [0.0, 0.0], "limiter": 0.35, "mute": False},
    "show_spectrum": True,
    "spectrum": spectrum_values(),
    "outputs": ["Main L/R", "Monitor", "Headphones", "Stream mix"],
    "output": 0,
    "buses": [
        {"name": "Reverb", "send": 0.30, "post": True},
        {"name": "Delay", "send": 0.12, "post": False},
        {"name": "Chorus", "send": 0.0, "post": False},
    ],
    "notes": NOTES,
    "master_open": True,
    "routing_open": True,
    "notes_open": True,
}


def col(c):
    return imgui.get_color_u32_rgba(*c)


def meter(dl, x0, y0, x1, y1, level):
    dl.add_rect_filled(x0, y0, x1, y1, col(COLOR_METER_BG))
    level = min(max(level, 0.0), 1.0)
    fill = COLOR_METER_HOT if level > 0.9 else COLOR_METER_WARN if level > 0.72 else COLOR_METER_OK
    dl.add_rect_filled(x0, y1 - (y1 - y0) * level, x1, y1, col(fill))


def db_text(fader):
    return f"{20 * math.log10(max(fader, 1e-4)):+.1f} dB"


def row(label, draw_control):
    imgui.align_text_to_frame_padding()
    imgui.text(label)
    imgui.same_line(SIDE_LABEL_W)
    imgui.push_item_width(-1)
    result = draw_control()
    imgui.pop_item_width()
    return result


def strip(i, ch, fader_h):
    with imgui.begin_child(f"strip{i}", STRIP_W, 0, True):
        imgui.push_item_width(-1)
        _, ch["name"] = imgui.input_text("##name", ch["name"], 16)
        imgui.pop_item_width()
        imgui.color_button("color", *ch["color"], 1, 0, 16, 16)
        imgui.same_line()
        imgui.text_disabled(f"Ch {i + 1}")

        top_x, top_y = imgui.get_cursor_screen_pos()
        _, ch["fader"] = imgui.v_slider_float("##fader", FADER_W, fader_h, ch["fader"], 0.0, 1.0, "")
        imgui.same_line(0, 4)
        meter_x = imgui.get_cursor_screen_pos().x
        imgui.dummy(METER_W, fader_h)
        meter(imgui.get_window_draw_list(), meter_x, top_y, meter_x + METER_W, top_y + fader_h, ch["level"])

        imgui.text_disabled(db_text(ch["fader"]))

        imgui.align_text_to_frame_padding()
        imgui.text("Pan")
        imgui.same_line(40)
        imgui.push_item_width(-1)
        _, ch["pan"] = imgui.drag_float("##pan", ch["pan"], 0.01, -1.0, 1.0, "%.2f")
        imgui.pop_item_width()

        half = (STRIP_INNER - BUTTON_ROW_GAP) / 2
        imgui.push_style_color(imgui.COLOR_BUTTON, *(COLOR_MUTE if ch["mute"] else COLOR_IDLE))
        if imgui.button("M", half, 0):
            ch["mute"] = not ch["mute"]
        imgui.pop_style_color()
        imgui.same_line(0, BUTTON_ROW_GAP)
        imgui.push_style_color(imgui.COLOR_BUTTON, *(COLOR_SOLO if ch["solo"] else COLOR_IDLE))
        if imgui.button("S", half, 0):
            ch["solo"] = not ch["solo"]
        imgui.pop_style_color()


def strips_area():
    avail = imgui.get_content_region_available().x
    with imgui.begin_child("strips", avail - SIDE_W - 8, 0, False, imgui.WINDOW_HORIZONTAL_SCROLLING_BAR):
        imgui.text(f"Channels ({len(STATE['channels'])})")
        imgui.same_line()
        if imgui.button("Add channel"):
            n = len(STATE["channels"]) + 1
            STATE["channels"].append(channel(f"Ch {n}", (0.5, 0.5, 0.55), 0.7, 0.0, 0.0))
        imgui.spacing()
        if not STATE["channels"]:
            imgui.text_disabled("No channels yet. Add one to start mixing.")
            return
        fader_h = STATE["fader_height"]
        for i, ch in enumerate(STATE["channels"]):
            if i:
                imgui.same_line(0, 8)
            strip(i, ch, fader_h)


def master_section():
    m = STATE["master"]
    imgui.set_next_item_open(STATE["master_open"])
    STATE["master_open"], _ = imgui.collapsing_header("Master", None)
    if not STATE["master_open"]:
        return
    _, m["fader"] = row("Fader", lambda: imgui.slider_float("##mfader", m["fader"], 0.0, 1.0, "%.2f"))
    _, bal = row("Balance", lambda: imgui.drag_float2("##balance", m["balance"][0], m["balance"][1], 0.01, -1.0, 1.0))
    m["balance"] = list(bal)
    imgui.align_text_to_frame_padding()
    imgui.text("Limiter")
    imgui.same_line(SIDE_LABEL_W)
    imgui.progress_bar(m["limiter"], (-1, 18), f"GR {m['limiter'] * 12:.1f} dB")
    _, m["mute"] = imgui.checkbox("Mute master", m["mute"])


def spectrum_section():
    _, STATE["show_spectrum"] = imgui.checkbox("Show spectrum", STATE["show_spectrum"])
    if STATE["show_spectrum"] and not STATE["spectrum"]:
        imgui.text_disabled("No signal on the master bus.")
    elif STATE["show_spectrum"]:
        imgui.plot_histogram("##spectrum", array.array("f", STATE["spectrum"]),
                             overlay_text="20 Hz to 20 kHz", graph_size=(SIDE_W - 16, SPECTRUM_H))


def routing_section():
    imgui.set_next_item_open(STATE["routing_open"])
    STATE["routing_open"], _ = imgui.collapsing_header("Routing", None)
    if not STATE["routing_open"]:
        return
    imgui.align_text_to_frame_padding()
    imgui.text("Output")
    imgui.same_line(SIDE_LABEL_W)
    imgui.push_item_width(-1)
    _, STATE["output"] = imgui.listbox("##output", STATE["output"], STATE["outputs"], 4)
    imgui.pop_item_width()
    imgui.spacing()
    if imgui.begin_table("buses", 3, imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS_INNER_HORIZONTAL):
        imgui.table_setup_column("Bus", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1)
        imgui.table_setup_column("Send", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2)
        imgui.table_setup_column("Post", imgui.TABLE_COLUMN_WIDTH_FIXED, 44)
        imgui.table_headers_row()
        for i, bus in enumerate(STATE["buses"]):
            imgui.push_id(str(i))
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.align_text_to_frame_padding()
            imgui.text(bus["name"])
            imgui.table_next_column()
            imgui.push_item_width(-1)
            _, bus["send"] = imgui.slider_float("##send", bus["send"], 0.0, 1.0, "%.2f")
            imgui.pop_item_width()
            imgui.table_next_column()
            _, bus["post"] = imgui.checkbox("##post", bus["post"])
            imgui.pop_id()
        imgui.end_table()


def notes_section():
    imgui.set_next_item_open(STATE["notes_open"])
    STATE["notes_open"], _ = imgui.collapsing_header("Notes", None)
    if STATE["notes_open"]:
        imgui.text_wrapped(STATE["notes"] or "No notes for this session.")


def side_panel():
    with imgui.begin_child("side", SIDE_W, 0, True):
        master_section()
        imgui.spacing()
        spectrum_section()
        imgui.spacing()
        routing_section()
        notes_section()


def draw():
    with face("title"):
        imgui.text("Mixer: Session 14")
    imgui.same_line(0, 16)
    imgui.text_disabled("48 kHz, 24 bit, buffer 128")
    imgui.separator()
    strips_area()
    imgui.same_line(0, 8)
    side_panel()
