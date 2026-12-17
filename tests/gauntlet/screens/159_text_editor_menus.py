import meltygui_imgui as imgui

TITLE = "Notes: text editor"
SIZE = (900, 600)

FONTS = {"code": ("mono", 13)}     # the code font; the menus and tabs keep the default face
FONT = {}
IMAGES = {}
IMAGE = {}

STATUS_H = 24                      # status bar height
GUTTER_W = 44                      # line number column, from the code's left edge
EDITOR_MIN_H = 120
CODE_MIN_H = 40
PANEL_MIN_H = 40
FIND_W = 220                       # width of the find field
SPACE_Y = 4                        # vertical gap between stacked regions
TOOLBAR_GAP = 12                   # gap before the back and forward arrows
RIGHT_INFO = "Python    UTF-8    LF"

CODE = (0.86, 0.87, 0.90, 1.0)
KEYWORD = (0.55, 0.75, 1.00, 1.0)  # def, class, import, from
COMMENT = (0.50, 0.62, 0.50, 1.0)
CURRENT_LINE = (0.20, 0.24, 0.32, 1.0)
FIND_MATCH = (0.95, 0.80, 0.20, 0.35)
ERROR = (0.95, 0.42, 0.40, 1.0)
WARNING = (0.95, 0.75, 0.35, 1.0)
BAR = (0.16, 0.42, 0.68, 1.0)
KEYWORD_STARTS = ("def ", "class ", "import ", "from ")

DOCS = {
    "main.py": '''import json
import sys
from pathlib import Path

from utils import load_config, human_size

DEFAULT_ROOT = Path.home() / "projects"


class Scanner:
    """Walks a project tree and collects file sizes."""

    def __init__(self, root, ignore=("__pycache__", ".git")):
        self.root = Path(root)
        self.ignore = set(ignore)
        self.totals = {}

    def walk(self):
        for path in self.root.rglob("*"):
            if any(part in self.ignore for part in path.parts):
                continue
            if path.is_file():
                size = path.stat().st_size
                self.totals[path.suffix] = self.totals.get(path.suffix, 0) + size
        return self.totals

    def report(self):
        rows = sorted(self.totals.items(), key=lambda kv: -kv[1])
        return [f"{ext or '(none)':<10} {human_size(size)}" for ext, size in rows]


def main(argv):
    config = load_config(argv[1] if len(argv) > 1 else "settings.toml")
    root = config.get("root", DEFAULT_ROOT)
    scanner = Scanner(root)
    scanner.walk()
    for line in scanner.report():
        print(line)
    json.dump(scanner.totals, sys.stdout, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
''',
    "utils.py": '''"""Small helpers shared by the scanner and the CLI."""
import tomllib


def human_size(n):
    # Units step by 1024; one decimal place from KiB up.
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def load_config(path):
    with open(path, "rb") as handle:
        return tomllib.load(handle)
''',
    "README.md": '''# scanfiles

Walks a project tree and reports how many bytes each file
extension takes up.

## Usage

    python main.py settings.toml

The settings file may set `root` to the folder to scan.
Output is a table followed by a JSON dump of the totals.
''',
}

STATE = {
    "menu": "File",                   # title of the open menu, or None
    "show_toolbar": True,
    "auto_save": True,
    "find_open": True,
    "find": "config",
    "wrap": False,
    "panel_open": True,
    "panel_height": 120,
    "tab": 0,
    "tabs": ["main.py", "utils.py", "README.md"],
    "line": 12,
    "col": 5,
    "note": "Saved main.py at 12:04. 1 error and 2 warnings in 3 files.",
    "problems": [
        ("error", "utils.py:4  import tomllib needs Python 3.11 or newer; set requires-python in pyproject.toml"),
        ("warning", "main.py:14  'ignore' is a tuple, and walk() checks every path part against it on each call; a frozenset is faster"),
        ("warning", "README.md:7  line is longer than 60 characters"),
    ],
}


class face:  # with face("code"): imgui.text("...")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def texture(name):  # 0 where no pictures were loaded: the picture's box stays, empty
    return IMAGE.get(name, 0)


def item(label, shortcut=None, toggle=None, enabled=True):
    return (label, shortcut, toggle, enabled)


# A None row is a separator. A toggle names the STATE key shown as ticked.
MENUS = [
    ("File", [item("New", "Ctrl+N"), item("Open...", "Ctrl+O"), item("Save", "Ctrl+S"),
              item("Save As...", "Ctrl+Shift+S"), item("Auto Save", None, "auto_save"),
              item("Revert File", enabled=False), None,
              item("Close Tab", "Ctrl+W"), item("Exit", "Alt+F4")]),
    ("Edit", [item("Undo", "Ctrl+Z", enabled=False), item("Redo", "Ctrl+Y"), None,
              item("Cut", "Ctrl+X"), item("Copy", "Ctrl+C"), item("Paste", "Ctrl+V"), None,
              item("Find", "Ctrl+F")]),
    ("View", [item("Toolbar", None, "show_toolbar"), item("Find Bar", "Ctrl+Shift+F", "find_open"),
              item("Problems Panel", "Ctrl+J", "panel_open"), item("Word Wrap", "Alt+Z", "wrap")]),
    ("Search", [item("Find Next", "F3"), item("Find Previous", "Shift+F3"), None,
                item("Go to Line...", "Ctrl+G")]),
    ("Help", [item("Keyboard Shortcuts", "Ctrl+K"), item("About Notes")]),
]


def current_tab():  # -1 when no file is open
    return min(STATE["tab"], len(STATE["tabs"]) - 1)


def document_lines():
    tab = current_tab()
    return DOCS.get(STATE["tabs"][tab], "").splitlines() if tab >= 0 else []


def menu_popup(title, items, x, bottom):
    if STATE["menu"] != title:
        return
    popup = "menu_" + title
    if not imgui.is_popup_open(popup):
        if imgui.is_mouse_clicked(0):  # ImGui just closed it on an outside click
            STATE["menu"] = None
            return
        imgui.open_popup(popup)
    imgui.set_next_window_position(x, bottom + 2)
    if imgui.begin_popup(popup):
        for row in items:
            if row is None:
                imgui.separator()
                continue
            label, shortcut, toggle, enabled = row
            selected = STATE[toggle] if toggle else False
            clicked, _ = imgui.menu_item(label, shortcut, selected, enabled)
            if clicked:
                if toggle:
                    STATE[toggle] = not STATE[toggle]
                STATE["menu"] = None
                imgui.close_current_popup()
        imgui.end_popup()


def menu_bar():
    if not imgui.begin_menu_bar().opened:
        return
    for title, items in MENUS:
        menu = imgui.begin_menu(title)
        x, bottom = imgui.get_item_rect_min().x, imgui.get_item_rect_max().y
        if menu.opened:
            imgui.end_menu()
        menu_popup(title, items, x, bottom)
    imgui.end_menu_bar()


def toolbar():
    if not STATE["show_toolbar"]:
        return
    imgui.small_button("New")
    imgui.same_line()
    imgui.small_button("Open")
    imgui.same_line()
    imgui.small_button("Save")
    imgui.same_line(0, TOOLBAR_GAP)
    if imgui.arrow_button("back", imgui.DIRECTION_LEFT) and current_tab() > 0:
        STATE["tab"] = current_tab() - 1
    imgui.same_line()
    if imgui.arrow_button("forward", imgui.DIRECTION_RIGHT) and current_tab() < len(STATE["tabs"]) - 1:
        STATE["tab"] = current_tab() + 1
    imgui.same_line()
    imgui.small_button("Run")
    imgui.same_line()
    imgui.small_button("Build")


def tabs():
    bar = imgui.begin_tab_bar("documents")
    if not bar.opened:
        return
    current = current_tab()
    for i, name in enumerate(STATE["tabs"]):
        flag = imgui.TAB_ITEM_SET_SELECTED if i == current else imgui.TAB_ITEM_NONE
        tab = imgui.begin_tab_item(name, None, flag)
        if tab.selected:
            STATE["tab"] = i
        if tab.selected:
            imgui.end_tab_item()
    imgui.end_tab_bar()


def find_bar():
    imgui.text("Find")
    imgui.same_line()
    imgui.set_next_item_width(FIND_W)
    _, STATE["find"] = imgui.input_text("##find", STATE["find"], 128)
    imgui.same_line()
    imgui.small_button("Prev")
    imgui.same_line()
    imgui.small_button("Next")
    imgui.same_line()
    if imgui.small_button("Close"):
        STATE["find_open"] = False


def code_line(number, text):
    pos = imgui.get_cursor_screen_pos()
    line_h = imgui.get_text_line_height()
    dl = imgui.get_window_draw_list()
    if number == STATE["line"]:
        width = imgui.get_content_region_available().x
        dl.add_rect_filled(pos.x, pos.y, pos.x + width, pos.y + line_h, CURRENT_LINE)
    needle = STATE["find"]
    if STATE["find_open"] and needle and needle in text:
        start = text.index(needle)
        x0 = pos.x + GUTTER_W + imgui.calc_text_size(text[:start]).x
        x1 = x0 + imgui.calc_text_size(needle).x
        dl.add_rect_filled(x0, pos.y, x1, pos.y + line_h, FIND_MATCH)
    imgui.text_disabled(f"{number:>3}")
    imgui.same_line(GUTTER_W)
    stripped = text.lstrip()
    if stripped.startswith("#"):
        colour = COMMENT
    elif stripped.startswith(KEYWORD_STARTS):
        colour = KEYWORD
    else:
        colour = CODE
    if STATE["wrap"]:
        imgui.push_text_wrap_pos(0.0)
    imgui.text_colored(text, *colour)
    if STATE["wrap"]:
        imgui.pop_text_wrap_pos()


def code_area():
    avail = imgui.get_content_region_available()
    with imgui.begin_child("code", avail.x, max(CODE_MIN_H, avail.y), False):
        if current_tab() < 0:
            imgui.text_disabled("No file open. Use File > New to start one.")
            return
        with face("code"):
            for number, text in enumerate(document_lines(), 1):
                code_line(number, text)


def problems_panel(width):
    with imgui.begin_child("problems", width, max(PANEL_MIN_H, STATE["panel_height"]), True):
        imgui.text_disabled(f"PROBLEMS  {len(STATE['problems'])}")
        imgui.push_text_wrap_pos(0.0)
        imgui.text(STATE["note"])
        imgui.separator()
        if not STATE["problems"]:
            imgui.text_disabled("No problems in the open files")
        for kind, message in STATE["problems"]:
            colour = ERROR if kind == "error" else WARNING
            imgui.text_colored(f"{kind}   {message}", *colour)
        imgui.pop_text_wrap_pos()


def status_bar(width):
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *BAR)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (8, 3))
    with imgui.begin_child("status", width, STATUS_H, False, imgui.WINDOW_NO_SCROLLBAR):
        imgui.text(f"Ln {STATE['line']}, Col {STATE['col']}")
        imgui.same_line(0, 24)
        imgui.text("Spaces: 4")
        right_w = imgui.calc_text_size(RIGHT_INFO).x
        imgui.same_line(imgui.get_content_region_max().x - right_w)
        imgui.text(RIGHT_INFO)
    imgui.pop_style_var()
    imgui.pop_style_color()


def draw():
    avail = imgui.get_content_region_available()
    panel_h = max(PANEL_MIN_H, STATE["panel_height"]) + SPACE_Y if STATE["panel_open"] else 0
    editor_h = max(EDITOR_MIN_H, avail.y - STATUS_H - SPACE_Y - panel_h)
    with imgui.begin_child("editor", avail.x, editor_h, True, imgui.WINDOW_MENU_BAR):
        menu_bar()
        toolbar()
        tabs()
        if STATE["find_open"]:
            find_bar()
        code_area()
    if STATE["panel_open"]:
        problems_panel(avail.x)
    status_bar(avail.x)
