import meltygui_imgui as imgui

TITLE = "Build matrix"
SIZE = (980, 640)

PLATFORMS = ["Linux x64", "Linux arm64", "macOS", "Windows", "Web"]
SORT_KEYS = ["Job", "Total"] + PLATFORMS

STATE = {
    "rows": 12,                       # jobs shown from the top of the sorted list, 0 leaves the totals only
    "platforms": list(PLATFORMS),     # platform columns shown, in this order; emptied leaves Job and Total
    "sort_by": "Job",                 # one of SORT_KEYS
    "sort_desc": False,               # direction of the sort
    "table_height": 340,              # height of the scrolling region in pixels
    "open_job": "unit-core",          # job whose steps open under its row, "" for none
    "show_legend": True,              # the colour key above the table
    "show_summary": True,             # the run note under the table
    "note": ("gpu-render ran out of memory on the shared Linux x64 runner, unit-core hit the 300 s timeout on "
             "Windows while waiting for the test runner, and wheel-build on Linux arm64 was rejected by the "
             "artifact store on upload. release-pkg is queued behind them and starts when the runner pool "
             "recovers. Rerun the failed cells once it is back."),
}

FONTS = {"title": ("sans-bold", 22)}

# How big things are, in pixels. Change these to retune the screen.
BUTTON_WIDTH = 120
CONTROL_WIDTH = 130
JOB_COLUMN_WIDTH = 200
TOTAL_COLUMN_WIDTH = 92
STEP_TIME_WIDTH = 56
LEGEND_SWATCH = 10

# Status codes: P passed, F failed, R running, Q queued, S skipped, - not run. Then seconds.
JOB_CODES = [
    ("lint", ["P41", "P44", "P39", "P58", "-"]),
    ("unit-core", ["P212", "P230", "P204", "F301", "-"]),
    ("unit-ui", ["P96", "P101", "P92", "P133", "P118"]),
    ("integration", ["P388", "P402", "P371", "P455", "-"]),
    ("docs-build", ["P74", "-", "P81", "-", "P90"]),
    ("wheel-build", ["P164", "F207", "P171", "P199", "-"]),
    ("gpu-render", ["F522", "-", "-", "-", "-"]),
    ("bench-smoke", ["R340", "Q0", "Q0", "Q0", "-"]),
    ("codegen-check", ["P33", "P35", "P31", "P49", "-"]),
    ("security-scan", ["P187", "P190", "S0", "P204", "-"]),
    ("e2e-web", ["P265", "-", "-", "P312", "Q0"]),
    ("release-pkg", ["Q0", "Q0", "Q0", "Q0", "Q0"]),
]

LEAD = "Linux x64"                    # the platform whose status and time the steps follow
STEP_NAMES = ["checkout", "install", "build", "test", "upload"]
STEP_SHARE = [0.03, 0.27, 0.30, 0.37, 0.03]   # each step's part of the lead platform's time

STATUS_WORD = {"P": "Passed", "F": "Failed", "R": "Running", "Q": "Queued", "S": "Skipped", "-": "Not run"}
STATUS_RANK = {"F": 0, "R": 1, "Q": 2, "S": 3, "P": 4, "-": 5}
STATUS_COLOR = {
    "P": (0.16, 0.45, 0.27, 1.0),
    "F": (0.66, 0.17, 0.17, 1.0),
    "R": (0.78, 0.55, 0.12, 1.0),
    "Q": (0.30, 0.33, 0.38, 1.0),
    "S": (0.22, 0.38, 0.62, 1.0),
}
STEP_ALPHA = 0.55
TOTAL_ROW_COLOR = (0.20, 0.24, 0.30, 1.0)
TABLE_FLAGS = imgui.TABLE_BORDERS | imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SCROLL_X | imgui.TABLE_SCROLL_Y
STEPS_FLAGS = imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS_INNER_HORIZONTAL


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


FONT = {}


def parse(code):
    return (code[0], int(code[1:] or 0))


JOBS = [{"name": name, "cells": {p: parse(c) for p, c in zip(PLATFORMS, codes)}} for name, codes in JOB_CODES]


def fmt(secs):
    return f"{secs // 60}m {secs % 60:02d}s"


def total(job, platforms):
    return sum(job["cells"][p][1] for p in platforms)


def sort_value(job, key):
    if key == "Total":
        return (total(job, STATE["platforms"]), job["name"])
    if key in PLATFORMS:
        status, secs = job["cells"][key]
        return (STATUS_RANK[status], secs, job["name"])
    return (job["name"],)           # "Job", and any text the sort key was set to by hand


def sorted_jobs():
    return sorted(JOBS, key=lambda job: sort_value(job, STATE["sort_by"]), reverse=STATE["sort_desc"])


def steps_of(job):
    # The lead platform's status decides the steps: a failure stops after its step, a run is cut at its step.
    status, secs = job["cells"][LEAD]
    if status == "P":
        plan = ["P"] * 5
    elif status == "F":
        plan = ["P"] * 3 + ["F", "S"]
    elif status == "R":
        plan = ["P"] * 3 + ["R", "Q"]
    else:
        plan = [status] * 5
    return [(name, s, round(secs * share) if s in "PFR" else 0)
            for name, s, share in zip(STEP_NAMES, plan, STEP_SHARE)]


def tint(color, alpha):
    return (color[0], color[1], color[2], alpha)


def packed(color):
    return imgui.get_color_u32_rgba(*color)


def draw_cell(status, secs):
    if status == "-":
        imgui.text_disabled(STATUS_WORD[status])
        return
    imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG, packed(STATUS_COLOR[status]))
    imgui.text(STATUS_WORD[status] + (f" {fmt(secs)}" if secs else ""))


def draw_steps(job):
    with imgui.begin_table(f"steps-{job['name']}", 2, STEPS_FLAGS):
        imgui.table_setup_column("Step", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Time", imgui.TABLE_COLUMN_WIDTH_FIXED, STEP_TIME_WIDTH)
        imgui.table_headers_row()
        for name, status, secs in steps_of(job):
            imgui.table_next_row()
            imgui.table_next_column()
            if status in STATUS_COLOR:
                imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG,
                                                 packed(tint(STATUS_COLOR[status], STEP_ALPHA)))
            imgui.text(name)
            imgui.table_next_column()
            imgui.text(fmt(secs) if secs else STATUS_WORD[status])


def draw_job_row(job, platforms):
    opened = STATE["open_job"] == job["name"]
    imgui.table_next_row()
    imgui.table_next_column()
    clicked, _ = imgui.selectable(("- " if opened else "+ ") + job["name"] + "##" + job["name"], opened)
    if clicked:
        STATE["open_job"] = "" if opened else job["name"]
    for p in platforms:
        imgui.table_next_column()
        draw_cell(*job["cells"][p])
    imgui.table_next_column()
    imgui.text(fmt(total(job, platforms)))
    if opened:
        imgui.table_next_row()
        imgui.table_next_column()
        draw_steps(job)


def draw_totals(jobs, platforms):
    imgui.table_next_row()
    imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0, packed(TOTAL_ROW_COLOR))
    imgui.table_next_column()
    imgui.text("Totals")
    for p in platforms:
        imgui.table_next_column()
        ran = sum(1 for job in jobs if job["cells"][p][0] != "-")
        passed = sum(1 for job in jobs if job["cells"][p][0] == "P")
        imgui.text(f"{passed} of {ran} passed")
    imgui.table_next_column()
    imgui.text(fmt(sum(total(job, platforms) for job in jobs)))


def draw_matrix():
    platforms = STATE["platforms"]
    jobs = sorted_jobs()[:STATE["rows"]]
    with imgui.begin_child("matrix-area", 0, STATE["table_height"], True):
        avail = imgui.get_content_region_available()
        with imgui.begin_table("matrix", 2 + len(platforms), TABLE_FLAGS, avail.x, avail.y):
            imgui.table_setup_scroll_freeze(1, 1)
            imgui.table_setup_column("Job", imgui.TABLE_COLUMN_WIDTH_FIXED, JOB_COLUMN_WIDTH)
            for p in platforms:
                imgui.table_setup_column(p, imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
            imgui.table_setup_column("Total", imgui.TABLE_COLUMN_WIDTH_FIXED, TOTAL_COLUMN_WIDTH)
            imgui.table_headers_row()
            for job in jobs:
                draw_job_row(job, platforms)
            draw_totals(jobs, platforms)


def header():
    avail = imgui.get_content_region_available()
    right = imgui.get_cursor_pos_x() + avail.x
    with face("title"):
        imgui.text(TITLE)
    imgui.same_line(right - BUTTON_WIDTH)
    imgui.button("Rerun failed", BUTTON_WIDTH, 0)
    imgui.text_disabled(f"main, run 4127, {len(JOBS)} jobs on {len(PLATFORMS)} platforms")
    imgui.separator()


def toolbar():
    imgui.set_next_item_width(CONTROL_WIDTH)
    _, STATE["rows"] = imgui.slider_int("Jobs", STATE["rows"], 0, len(JOBS))
    imgui.same_line()
    imgui.set_next_item_width(CONTROL_WIDTH)
    _, STATE["table_height"] = imgui.slider_int("Height", STATE["table_height"], 160, 560)
    imgui.same_line()
    imgui.set_next_item_width(CONTROL_WIDTH)
    current = SORT_KEYS.index(STATE["sort_by"]) if STATE["sort_by"] in SORT_KEYS else 0
    _, index = imgui.combo("Sort by", current, SORT_KEYS)
    if index != current:
        STATE["sort_by"] = SORT_KEYS[index]
    imgui.same_line()
    _, STATE["sort_desc"] = imgui.checkbox("Descending", STATE["sort_desc"])
    imgui.same_line()
    _, STATE["show_legend"] = imgui.checkbox("Legend", STATE["show_legend"])
    imgui.same_line()
    _, STATE["show_summary"] = imgui.checkbox("Summary", STATE["show_summary"])
    imgui.text_disabled("Platforms")
    for p in PLATFORMS:
        imgui.same_line()
        changed, _ = imgui.checkbox(p, p in STATE["platforms"])
        if changed:
            toggled = set(STATE["platforms"]) ^ {p}
            STATE["platforms"][:] = [q for q in PLATFORMS if q in toggled]


def legend():
    draw_list = imgui.get_window_draw_list()
    items = [("Passed", "P"), ("Failed", "F"), ("Running", "R"), ("Queued", "Q"), ("Skipped", "S")]
    for i, (label, status) in enumerate(items):
        if i:
            imgui.same_line(0, 14)
        x, y = imgui.get_cursor_screen_pos()
        draw_list.add_rect_filled(x, y + 3, x + LEGEND_SWATCH, y + 3 + LEGEND_SWATCH,
                                  imgui.get_color_u32_rgba(*STATUS_COLOR[status]), 2)
        imgui.dummy(LEGEND_SWATCH + 4, 16)
        imgui.same_line(0, 4)
        imgui.text(label)


def summary():
    imgui.separator()
    imgui.text_disabled("Summary")
    imgui.text_wrapped(STATE["note"])


def draw():
    header()
    toolbar()
    if STATE["show_legend"]:
        legend()
    draw_matrix()
    if STATE["show_summary"]:
        summary()
