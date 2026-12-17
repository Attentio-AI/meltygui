import meltygui_imgui as imgui

TITLE = "Editor"
SIZE = (1000, 616)

GRID = 8                  # every size snaps to this step
GAP = 8                   # space between panes
STATUS_H = 24             # status bar: one row
STATUS_MIN_H = 400        # shorter than this and the status bar is left out
PANES = {                 # side panes: (share of the width, min, max), most important first
    "tree": (0.20, 160, 280),
    "inspector": (0.30, 240, 340),  # last: the first one left out when the editor is too narrow
}
EDITOR_MIN = 300
PREVIEW_ASPECT = 4 / 3    # width : height of the preview
PREVIEW_BOX_H = 152       # the preview is fitted inside this box, wherever the inspector is wide
RULER_H = 16
GUTTER_W = 40             # line number column of the editor
PROP_LABEL_W = 96         # label column of the details rows

RULER_BG = (0.14, 0.15, 0.18, 1.0)
RULER_TICK = (0.45, 0.50, 0.60, 1.0)
GUTTER_TEXT = (0.45, 0.50, 0.60, 1.0)
STATUS_BG = (0.20, 0.45, 0.80, 1.0)
STATUS_TEXT = (0.97, 0.98, 1.00, 1.0)
PREVIEW_BG = (0.20, 0.24, 0.31, 1.0)
PREVIEW_SHAPE = (0.95, 0.60, 0.25, 1.0)
PREVIEW_BORDER = (0.35, 0.40, 0.48, 1.0)

BREAKS = ("width", "height")

CODE = """import json

def load(path):
    with open(path) as handle:
        return json.load(handle)


def save(path, data):
    # Keys are written in a stable order so diffs stay small.
    with open(path, "w") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)


class Document:
    def __init__(self, path):
        self.path = path
        self.data = load(path)
        self.dirty = False

    def set(self, key, value):
        self.data[key] = value
        self.dirty = True

    def close(self):
        if self.dirty:
            save(self.path, self.data)
"""

STATE = {
    "width": 960,
    "height": 600,
    "tree_open": True,
    "files": ["main.py", "editor.py", "theme.py", "README.md"],
    "active": "editor.py",
    "code": CODE,
    "line": 12,
    "col": 5,
    "details_open": True,
    "note": "The preview keeps its shape. Lines are numbered from one, and the ruler marks every tenth column. "
            "Tags are saved with the file.",
    "tags": ["draft", "python", "needs review"],
}


def snap(value):
    return max(int(value), 0) // GRID * GRID


def pane_widths(avail_w):
    """Side panes take their share of the width, clamped to their limits. The least important is
    left out until the editor reaches EDITOR_MIN. The editor takes the rest."""
    sides = list(PANES)
    while True:
        room = avail_w - GAP * len(sides)
        widths = {n: snap(min(max(room * PANES[n][0], PANES[n][1]), PANES[n][2])) for n in sides}
        editor = snap(room - sum(widths.values()))
        if editor >= EDITOR_MIN or not sides:
            widths["editor"] = max(editor, 0)
            return widths
        sides.pop()


def fit_preview(box_w, box_h):
    """Largest size with PREVIEW_ASPECT inside the box. The side that binds is snapped, the other follows."""
    if box_w >= box_h * PREVIEW_ASPECT:
        h = snap(box_h)
        return int(h * PREVIEW_ASPECT), h
    w = snap(box_w)
    return w, int(w / PREVIEW_ASPECT)


def tree_pane():
    imgui.text_disabled("EXPLORER")
    imgui.spacing()
    imgui.set_next_item_open(STATE["tree_open"])
    STATE["tree_open"] = imgui.tree_node("meltygui")
    if STATE["tree_open"]:
        if STATE["files"]:
            for name in STATE["files"]:
                clicked, _ = imgui.selectable(name, name == STATE["active"])
                if clicked:
                    STATE["active"] = name
        else:
            imgui.text_disabled("No files")
        imgui.tree_pop()


def ruler():
    draw_list = imgui.get_window_draw_list()
    p = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    char_w = imgui.calc_text_size("0").x
    draw_list.add_rect_filled(p.x, p.y, p.x + width, p.y + RULER_H, RULER_BG)
    for col in range(10, int((width - GUTTER_W) // char_w) + 1, 10):
        x = p.x + GUTTER_W + col * char_w
        draw_list.add_line(x, p.y + RULER_H - 6, x, p.y + RULER_H, RULER_TICK)
        draw_list.add_text(x + 2, p.y, RULER_TICK, str(col))
    imgui.dummy(width, RULER_H)


def editor_pane():
    imgui.text(STATE["active"])
    imgui.separator()
    ruler()
    for number, line in enumerate(STATE["code"].split("\n"), 1):
        imgui.text_colored(f"{number:>3}", *GUTTER_TEXT)
        imgui.same_line(GUTTER_W)
        imgui.text(line)


def preview(box_w):
    w, h = fit_preview(box_w, PREVIEW_BOX_H)
    draw_list = imgui.get_window_draw_list()
    p = imgui.get_cursor_screen_pos()
    x, y = p.x + (box_w - w) // 2, p.y + (PREVIEW_BOX_H - h) // 2
    draw_list.add_rect(p.x, p.y, p.x + box_w, p.y + PREVIEW_BOX_H, PREVIEW_BORDER)
    draw_list.add_rect_filled(x, y, x + w, y + h, PREVIEW_BG)
    draw_list.add_circle_filled(x + w * 0.3, y + h * 0.4, h * 0.15, PREVIEW_SHAPE, 24)
    draw_list.add_triangle_filled(x + w * 0.5, y + h * 0.9, x + w * 0.7, y + h * 0.5, x + w * 0.9, y + h * 0.9, PREVIEW_SHAPE)
    imgui.dummy(box_w, PREVIEW_BOX_H)


def detail_rows():
    return [
        ("Size", f"{len(STATE['code'].splitlines())} lines"),
        ("Encoding", "UTF-8"),
        ("Line ending", "LF"),
        ("Indent", "4 spaces"),
    ]


def inspector_pane():
    imgui.text_disabled("PROPERTIES")
    imgui.spacing()
    preview(imgui.get_content_region_available().x)
    imgui.spacing()
    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Details", None)
    if STATE["details_open"]:
        for label, value in detail_rows():
            imgui.text_disabled(label)
            imgui.same_line(PROP_LABEL_W)
            imgui.text(value)
    imgui.spacing()
    imgui.text("Notes")
    imgui.text_wrapped(STATE["note"])
    imgui.spacing()
    imgui.text("Tags")
    if STATE["tags"]:
        for tag in STATE["tags"]:
            imgui.bullet_text(tag)
    else:
        imgui.text_disabled("No tags")


def status_bar(width):
    draw_list = imgui.get_window_draw_list()
    p = imgui.get_cursor_screen_pos()
    draw_list.add_rect_filled(p.x, p.y, p.x + width, p.y + STATUS_H, STATUS_BG)
    draw_list.add_text(p.x + GRID, p.y + 4, STATUS_TEXT, f"Ln {STATE['line']}, Col {STATE['col']}")
    draw_list.add_text(p.x + width / 2, p.y + 4, STATUS_TEXT, "UTF-8")
    right = "Python"
    draw_list.add_text(p.x + width - imgui.calc_text_size(right).x - GRID, p.y + 4, STATUS_TEXT, right)
    imgui.dummy(width, STATUS_H)


def draw():
    width, height = snap(STATE["width"]), snap(STATE["height"])
    with imgui.begin_child("editor_frame", width, height, True):
        avail = imgui.get_content_region_available()
        show_status = avail.y >= STATUS_MIN_H
        pane_h = snap(avail.y - (STATUS_H + GAP if show_status else 0))
        widths = pane_widths(avail.x)

        if "tree" in widths:
            with imgui.begin_child("tree", widths["tree"], pane_h, True):
                tree_pane()
            imgui.same_line(0, GAP)
        with imgui.begin_child("editor", widths["editor"], pane_h, True):
            editor_pane()
        if "inspector" in widths:
            imgui.same_line(0, GAP)
            with imgui.begin_child("inspector", widths["inspector"], pane_h, True):
                inspector_pane()

        if show_status:
            status_bar(avail.x)
