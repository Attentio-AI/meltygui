import meltygui_imgui as imgui

TITLE = "Nsight Compute Release Notes"
SIZE = (1125, 915)

SIDE_W = 238            # left pane, where the original's navigation sits (only the logo is kept)
SIDE_GAP = 8            # space between the left pane and the page
PAGE_TOP = 40           # space above the page's header line
BODY_RIGHT_MARGIN = 20  # text wraps this far from the page's right edge
SECTION_INDENT = 35     # release sections sit under the headings
BULLET_INDENT = 20      # bullet glyph sits this far inside a section; the text follows it
GREEN = (0.46, 0.72, 0.0, 1.0)
HEADING_SCALE = 1.5     # headings are larger than the body text, as in the original
HEADING_EXTRA_GAP = 8   # extra space under a heading, on top of "gap"
LINK = (0.46, 0.72, 0.0, 1.0)

HEADER = [("Release Notes (", None), ("PDF", LINK), (") - v2022.4.1 (", None), ("older", LINK),
          (") - Last updated January 18, 2023 - ", None), ("Send Feedback", LINK)]

STATE = {
    "gap": 18,                          # vertical space between rows
    "open_2022_4_1": True,              # the 2022.4.1 release section shows or hides
    "resolved": [                       # bullets under Resolved Issues in 2022.4.1
        "Fixed an issue that enabled profiling on CUDA Graph uploads.",
        "Fixed formatting issues during unit conversion of metric instances.",
        "Fixed an issue that could lead to a crash during application replay.",
        "Fixed an issue that could lead to a crash in the python report interface.",
        "Fixed typos in the metrics reference documentation and descriptions.",
    ],
    "graph_note": "Added support for profiling CUDA graphs as complete workloads instead of as single "
                  "kernel nodes. Enable this using the Graph Profiling option in the activities. Similarly "
                  "to range replay results, selected metrics are not available when profiling graphs.",
}


def header():
    width = sum(imgui.calc_text_size(text).x for text, _ in HEADER)
    imgui.set_cursor_pos_x(imgui.get_content_region_available().x - width)
    for i, (text, color) in enumerate(HEADER):
        if i:
            imgui.same_line(0, 0)
        if color:
            imgui.text_colored(text, *color)
        else:
            imgui.text(text)


def heading(text):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, STATE["gap"] + HEADING_EXTRA_GAP))
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text_colored(text, *GREEN)
    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()


def toggle_heading(text, key):
    heading(text)
    if imgui.is_item_clicked():
        STATE[key] = not STATE[key]


def bullets(items):
    imgui.indent(BULLET_INDENT)
    for item in items:
        imgui.bullet()
        imgui.same_line()
        imgui.text_wrapped(item)
    imgui.unindent(BULLET_INDENT)


def release_2022_4_1():
    toggle_heading("Updates in 2022.4.1", "open_2022_4_1")
    if not STATE["open_2022_4_1"]:
        return
    imgui.text("General")
    bullets(["Improved the documentation for the NvRules API.",
             "The python report interface links libstdc++ statically."])
    imgui.text("Resolved Issues")
    bullets(STATE["resolved"])


def release_2022_4():
    heading("Updates in 2022.4")
    imgui.text("General")
    bullets(["Added support for the CUDA toolkit 12.0.",
             STATE["graph_note"],
             "Added support for profiling on Windows Subsystem for Linux (WSL2). See the System "
             "Requirements for more details.",
             "Deprecated nv-nsight-cu and nv-nsight-cu-cli aliases are removed in favor of ncu-ui and ncu."])
    imgui.text("NVIDIA Nsight Compute")


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, STATE["gap"]))
    with imgui.begin_child("side", SIDE_W, 0):
        imgui.dummy(0, 2)
        imgui.text("NV")
    imgui.same_line(0, SIDE_GAP)
    with imgui.begin_child("page", 0, 0):
        imgui.dummy(0, PAGE_TOP)
        header()
        imgui.push_text_wrap_pos(imgui.get_cursor_pos_x() + imgui.get_content_region_available().x - BODY_RIGHT_MARGIN)
        heading("Release Notes")
        imgui.text("Nsight Compute Release Notes.")
        imgui.text_wrapped("Release notes, including new features and important bug fixes. Supported platforms "
                           "and GPUs. List of known issues for the current release.")
        heading("1. Release Notes")
        imgui.indent(SECTION_INDENT)
        release_2022_4_1()
        release_2022_4()
        imgui.unindent(SECTION_INDENT)
        imgui.pop_text_wrap_pos()
    imgui.pop_style_var()
