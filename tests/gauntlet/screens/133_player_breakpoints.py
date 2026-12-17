import contextlib

import meltygui_imgui as imgui

TITLE = "Music"                 # what the screen is
SIZE = (1100, 720)              # the window it is designed for

# Breakpoints on the main region's width (STATE["width"]). Wide: library, now playing and queue side by side.
# Medium: now playing on top, library and queue side by side below. Narrow: everything stacked, queue as cards.
WIDE_FROM = 880
NARROW_FROM = 560
GAP = 8
SIDE_W = 210                    # library column, wide
QUEUE_W = 300                   # queue column, wide
ART_WIDE = 200                  # artwork square, stacked over the text
ART_BESIDE = 120                # artwork square, beside the text (medium)
ART_NARROW = 96                 # artwork square, beside the text (narrow)
LIST_H = 0                      # library and queue boxes, medium (0 fills the rest of the window)
LIBRARY_NARROW_H = 200          # library box, narrow
PROGRESS_H = 6
VOLUME_W = 160
TRACK_SECONDS = 232             # length of the current track, for the time labels
ART_COL = (0.32, 0.22, 0.46, 1.0)
ART_DARK = (0.12, 0.10, 0.16, 1.0)
ACCENT = (0.36, 0.62, 0.95, 1.0)

ALBUMS = [
    ("Hollow Harbour", "Mira Solenne"),
    ("Paper Orchards", "Idris Vale"),
    ("Night Ferry", "The Lanterns"),
    ("Glass Meridian", "Mira Solenne"),
    ("Salt and Static", "Oda Brenn"),
    ("Quiet Engines", "Tomas Reyes"),
    ("Ember Hours", "Idris Vale"),
    ("Northline", "The Lanterns"),
]

STATE = {
    "width": 760,               # width of the main region; the layout changes at WIDE_FROM and NARROW_FROM
    "playing": True,            # flag: play or pause
    "shuffle": False,           # flag
    "repeat": False,            # flag
    "more_open": False,         # narrow only: shows the skip buttons and checkboxes
    "queue_open": True,         # flag: the Up next section is open
    "album": 0,                 # index into ALBUMS
    "title": "Low Tide Lanterns",
    "artist": "Mira Solenne",
    "progress": 0.42,           # fraction of the current track played
    "volume": 70.0,
    "notes": (
        "Hollow Harbour is the second album by Mira Solenne, recorded over one wet winter in a disused "
        "ferry office. Most songs were built from field recordings of the harbour bells, then rebuilt on "
        "a single old synthesizer. Low Tide Lanterns closes side one and is the track most people ask "
        "about. The sleeve photograph was taken on the same pier as the first single."
    ),
    "queue": [
        {"title": "Glass Meridian", "artist": "Mira Solenne", "time": "4:10"},
        {"title": "Salt on the Wire", "artist": "Oda Brenn", "time": "3:31"},
        {"title": "Northline", "artist": "The Lanterns", "time": "5:02"},
        {"title": "Quiet Engines", "artist": "Tomas Reyes", "time": "2:48"},
        {"title": "Ember Hours", "artist": "Idris Vale", "time": "3:57"},
        {"title": "Paper Orchards", "artist": "Idris Vale", "time": "4:24"},
    ],
}

BREAKS = ("width",)


def clock(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


def boxed(label, width, height):
    # A bordered child box; height None draws the contents in place, so they scroll with the page.
    if height is None:
        return contextlib.nullcontext()
    return imgui.begin_child(label, width, height, True)


def previous():
    STATE["progress"] = 0.0


def next_track():
    if STATE["queue"]:
        track = STATE["queue"].pop(0)
        STATE["title"], STATE["artist"] = track["title"], track["artist"]
        STATE["progress"] = 0.0


def artwork(size):
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    draw_list.add_rect_filled(x, y, x + size, y + size, ART_COL, 8)
    cx, cy = x + size / 2, y + size / 2
    draw_list.add_circle_filled(cx, cy, size * 0.3, ART_DARK, 40)
    draw_list.add_circle_filled(cx, cy, size * 0.08, ACCENT, 16)
    imgui.dummy(size, size)


def skip_buttons():
    if imgui.button("Prev", 56):
        previous()
    imgui.same_line()
    if imgui.button("Next", 56):
        next_track()


def checkboxes():
    _, STATE["shuffle"] = imgui.checkbox("Shuffle", STATE["shuffle"])
    imgui.same_line()
    _, STATE["repeat"] = imgui.checkbox("Repeat", STATE["repeat"])


def transport(compact):
    # Full: one row of five controls. Compact: Play and a More button, which opens the rest on a second row.
    if compact:
        if imgui.button("Pause" if STATE["playing"] else "Play", 72):
            STATE["playing"] = not STATE["playing"]
        imgui.same_line()
        if imgui.button("More", 56):
            STATE["more_open"] = not STATE["more_open"]
        if STATE["more_open"]:
            skip_buttons()
            imgui.same_line()
            checkboxes()
        return
    if imgui.button("Prev", 56):
        previous()
    imgui.same_line()
    if imgui.button("Pause" if STATE["playing"] else "Play", 72):
        STATE["playing"] = not STATE["playing"]
    imgui.same_line()
    if imgui.button("Next", 56):
        next_track()
    imgui.same_line()
    checkboxes()


def volume(above):
    imgui.text("Volume")
    if above:
        imgui.set_next_item_width(imgui.get_content_region_available().x)
    else:
        imgui.same_line()
        imgui.set_next_item_width(VOLUME_W)
    _, STATE["volume"] = imgui.slider_float("##volume", STATE["volume"], 0.0, 100.0, "%.0f")


def info(compact):
    imgui.set_window_font_scale(1.3)
    imgui.text_wrapped(STATE["title"])
    imgui.set_window_font_scale(1.0)
    imgui.text_disabled(STATE["artist"])
    imgui.spacing()
    imgui.progress_bar(STATE["progress"], (imgui.get_content_region_available().x, PROGRESS_H), "")
    elapsed = int(STATE["progress"] * TRACK_SECONDS)
    imgui.text_disabled(f"{clock(elapsed)} / {clock(TRACK_SECONDS)}")
    transport(compact)
    volume(compact)


def now_playing(art, beside, compact):
    artwork(art)
    if beside:
        imgui.same_line(0, GAP * 2)
        with imgui.begin_group():
            info(compact)
    else:
        info(compact)


def notes():
    imgui.spacing()
    imgui.text_wrapped(STATE["notes"])


def library(width, height):
    with boxed("library", width, height):
        imgui.text("Library")
        imgui.text_disabled(f"{len(ALBUMS)} albums")
        imgui.separator()
        for i, (album, artist) in enumerate(ALBUMS):
            clicked, _ = imgui.selectable(album, STATE["album"] == i)
            if clicked:
                STATE["album"] = i
            imgui.text_disabled(artist)


QUEUE_COLUMNS = {
    "wide": (("#", 0.6), ("Track", 3.0), ("Artist", 2.4), ("Time", 1.2)),
    "medium": (("#", 0.6), ("Track", 3.0), ("Time", 1.2)),   # drops Artist
}


def queue(width, height, mode):
    with boxed("queue", width, height):
        imgui.set_next_item_open(STATE["queue_open"])
        STATE["queue_open"], _ = imgui.collapsing_header(f"Up next ({len(STATE['queue'])})", None)
        if not STATE["queue_open"]:
            return
        if not STATE["queue"]:
            imgui.text_disabled("Queue is empty")
            return
        if mode == "narrow":                                    # each track becomes a small card
            for track in STATE["queue"]:
                imgui.text(track["title"])
                imgui.text_disabled(f"{track['artist']} | {track['time']}")
                imgui.spacing()
            return
        columns = QUEUE_COLUMNS[mode]
        if imgui.begin_table("up_next", len(columns), imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SIZING_STRETCH_PROP):
            for name, weight in columns:
                imgui.table_setup_column(name, 0, weight)
            imgui.table_headers_row()
            for i, track in enumerate(STATE["queue"]):
                cells = {"#": str(i + 1), "Track": track["title"], "Artist": track["artist"], "Time": track["time"]}
                imgui.table_next_row()
                for name, _ in columns:
                    imgui.table_next_column()
                    imgui.text(cells[name])
            imgui.end_table()


def wide(avail):
    center_w = avail - SIDE_W - QUEUE_W - 2 * GAP
    library(SIDE_W, 0)
    imgui.same_line()
    with imgui.begin_child("center", center_w, 0, False):
        now_playing(ART_WIDE, False, False)
        notes()
    imgui.same_line()
    queue(QUEUE_W, 0, "wide")


def medium(avail):
    lib_w = int(avail * 0.4)
    now_playing(ART_BESIDE, True, False)
    notes()
    library(lib_w, LIST_H)
    imgui.same_line()
    queue(avail - lib_w - GAP, LIST_H, "medium")


def narrow(avail):
    now_playing(ART_NARROW, True, True)
    notes()
    library(avail, LIBRARY_NARROW_H)
    queue(avail, None, "narrow")


def draw():
    width = STATE["width"]
    left = max(0.0, (imgui.get_content_region_available().x - width) / 2)
    imgui.set_cursor_pos((left, imgui.get_cursor_pos().y))
    with imgui.begin_child("player", width, 0, False):
        imgui.set_window_font_scale(1.2)
        imgui.text(TITLE)
        imgui.set_window_font_scale(1.0)
        imgui.separator()
        avail = imgui.get_content_region_available().x
        if width >= WIDE_FROM:
            wide(avail)
        elif width >= NARROW_FROM:
            medium(avail)
        else:
            narrow(avail)
