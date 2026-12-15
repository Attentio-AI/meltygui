"""Neptune: a file explorer, document viewer, text editor and terminal in one window.

Ported from https://github.com/nos1dot618/Neptune at 09d369e6b738cd5f602783346e13e5925652f3d9, neptune.py.
Copyright (c) 2023 Lakshay. MIT licence: the text is in the LICENSE beside this file.
"""
# -*- coding: utf-8 -*-
import meltygui_imgui as imgui
from json import load

TITLE = "Neptune"
SIZE = (1600, 900)          # impl_glfw_init(): width, height = 1600, 900

HOME = "/home/sam"
PROJECTS = HOME + "/Projects"
NEPTUNE = PROJECTS + "/Neptune"

STATE = {
    "explorers": [NEPTUNE, PROJECTS],                           # one "X @ dir" window per directory
    "viewers": [NEPTUNE + "/README.md", NEPTUNE + "/parameters.json"],   # one "V @ file" window per file
    "editors": [NEPTUNE + "/nepterm.py"],                       # one "T @ file" window per file
    "settings": True,                                           # File > Settings window
    "cwd": NEPTUNE,                                             # the process working directory (os.chdir)
    "readme": (
        "# Neptune\n"
        "A File explorer, document viewer, text editor, terminal and a whole lot more; build using "
        "PyImGUI which is a python wrapper for Dear ImGUI.\n"
        "\n"
        "## Features\n"
        "- Super lightweight.\n"
        "- Quick access console in File explorer.\n"
        "- Easily configure Neptune using parameters.json file.\n"
        "  > Later settings window would be implemeted for even more ease.\n"
        "- Everything just one click or one key-board key combination away.\n"
        "  > FUNFACT: Half of this project actually written using Neptune itself; talk about turing completeness.\n"
        "\n"
        "## Quick start\n"
        "- Clone the repository and install PyImGUI library.\n"
        "  ```\n"
        "  git clone https://github.com/Hyouteki/Neptune.git\n"
        "  pip install imgui[full]\n"
        "  ```\n"
        "- Launch Neptune using `python neptune.py`.\n"
    ),
}

# ---- stand-ins
# The disk, the shell and the process: a fixed directory tree read through stand-ins named like the modules the
# original calls (os.listdir, os.path.isfile, os.chdir, os.getcwd, os.system, sys.exit, glfw.KEY_*), and fopen in
# place of the builtin open.

TREE = {
    "Desktop/": {"Neptune.lnk": "", "todo.txt": "buy coffee\nfinish binv colour modes\n"},
    "Documents/": {"resume.pdf": "", "notes/": {"compilers.md": "# Lexing\n"}},
    "Downloads/": {"imgui-1.89.zip": "", "JetBrainsMono-2.304.zip": ""},
    "Projects/": {
        "Neptune/": {
            ".git/": {"HEAD": "ref: refs/heads/main\n", "config": "", "objects/": {}, "refs/": {}},
            ".github/": {"workflows/": {"lint.yml": "name: lint\n"}},
            ".gitignore": "__pycache__/\n*.pyc\nimgui.ini\nbuild/\ndist/\n",
            ".vscode/": {"settings.json": "{\n    \"python.formatting.provider\": \"black\"\n}\n"},
            "CHANGELOG.md": "## 0.3\n- Console in file explorer\n## 0.2\n- Document viewer\n## 0.1\n- File explorer\n",
            "LICENSE": "MIT License\n\nCopyright (c) 2023 Lakshay\n",
            "README.md": "",
            "assets/": {"icon.png": "", "logo.svg": "", "screenshot2.png": ""},
            "build.bat": "pyinstaller --onefile --noconsole neptune.py\n",
            "docs/": {
                "console.md": "# Console\nType a command and press Enter.\n",
                "keybindings.md": "Ctrl+S  save\nCtrl+W  exit\nCtrl+X  new file explorer\nCtrl+T  terminal\n",
                "parameters.md": "# parameters.json\n`file explorer` > `default file path`\n",
                "roadmap.md": "- settings window\n- terminal window\n- .exe release\n",
            },
            "fonts/": {"JetBrainsMono-Regular.ttf": "", "FiraCode-Retina.ttf": ""},
            "imgui.ini": "[Window][Debug##Default]\nPos=60,60\nSize=400,400\n",
            "nepterm.py": (
                "import os\n"
                "\n"
                "ERROR = \"ERROR\"\n"
                "CD = \"CD\"\n"
                "\n"
                "COMMAND_ID = {\n"
                "\t\"ls\": 0,\n"
                "\t\"touch\": 1,\n"
                "\t\"cat\": 2,\n"
                "\t\"mkdir\": 3,\n"
                "\t\"cd\": 4,\n"
                "\t\"pwd\": 5,\n"
                "\t\"exit\": 6,\n"
                "\t\"help\": 7,\n"
                "\t\"rm\": 8,\n"
                "\t\"echo\": 9,\n"
                "\t\"clear\": 10,\n"
                "\t\"$\": 11,\n"
                "\tERROR: 12,\n"
                "}\n"
                "\n"
                "\n"
                "def handle_ls(cwd: str, stream: str):\n"
                "\ttry:\n"
                "\t\tfile_path = stream.split()[1]\n"
                "\texcept:\n"
                "\t\tfile_path = cwd\n"
                "\tfiles = [file for file in os.listdir(file_path)]\n"
                "\treturn \".\\n..\\n\"+\"\\n\".join(files)\n"
                "\n"
                "def check_for_command_id(stream: str):\n"
                "\ttry:\n"
                "\t\ttype = stream.split()[0]\n"
                "\t\tif type in COMMAND_ID:\n"
                "\t\t\treturn COMMAND_ID[type]\n"
                "\t\treturn COMMAND_ID[ERROR]\n"
                "\texcept:\n"
                "\t\treturn COMMAND_ID[ERROR]\n"
            ),
            "neptune.py": (
                "# -*- coding: utf-8 -*-\n"
                "import os\n"
                "import sys\n"
                "from nepterm import exec\n"
                "\n"
                "# For Linux/Wayland users.\n"
                "if os.getenv(\"XDG_SESSION_TYPE\") == \"wayland\":\n"
                "    os.environ[\"XDG_SESSION_TYPE\"] = \"x11\"\n"
                "\n"
                "import glfw\n"
                "import OpenGL.GL as gl\n"
                "import imgui\n"
            ),
            "parameters.json": (
                "{\n"
                "    \"file explorer\": {\n"
                "        \"default file path\": \"" + NEPTUNE + "\"\n"
                "    }\n"
                "}\n"
            ),
            "requirements.txt": "glfw==2.6.2\nimgui[full]==2.0.0\nPyOpenGL==3.1.7\n",
            "screenshot1.png": "",
            "tests/": {"test_nepterm.py": "from nepterm import exec\n", "__init__.py": ""},
            "themes/": {"dark.json": "{}\n", "gruvbox.json": "{}\n", "nord.json": "{}\n"},
            "TODO.md": "- [ ] terminal window\n- [ ] settings window\n- [x] console\n",
            "widgets.py": "import imgui\n",
        },
        "binv/": {"binv.py": "import imgui\n", "LICENSE": "", "README.md": "# binv\n", "screenshots/": {}},
        "dotfiles/": {".bashrc": "", ".vimrc": "", "nvim/": {}},
        "kanban/": {"board.json": "[]\n", "main.c": "int main(void) { return 0; }\n"},
        "leetcode/": {"two_sum.py": "", "lru_cache.py": "", "trapping_rain_water.py": ""},
        "notes.txt": "neptune: fix '..' when at drive root\n",
        "todo.md": "- [ ] binv: hilbert curve layout\n",
    },
    ".bashrc": "export PATH=$HOME/.local/bin:$PATH\n",
    ".gitconfig": "[user]\n\tname = Hyouteki\n",
}

DIRS = {}           # directory -> names, in the order os.listdir gives them
FILES = {}          # file -> text


def _load_tree(path, node):
    DIRS[path] = []
    for name, value in node.items():
        if name.endswith("/"):
            DIRS[path].append(name[:-1])
            _load_tree(f"{path}/{name[:-1]}", value)
        else:
            DIRS[path].append(name)
            FILES[f"{path}/{name}"] = value


_load_tree(HOME, TREE)
DIRS["/home"] = ["sam"]
DIRS["/"] = ["bin", "etc", "home", "usr", "var"]
for _name in ("bin", "etc", "usr", "var"):
    DIRS["/" + _name] = []


def _norm(path):
    parts = []
    for part in path.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
        else:
            parts.append(part)
    return "/" + "/".join(parts)


class os:
    cwd = NEPTUNE
    ran = []        # commands typed in the console: kept, never run

    class path:
        @staticmethod
        def isfile(path):
            return _norm(path if path.startswith("/") else f"{os.cwd}/{path}") in FILES

        @staticmethod
        def isdir(path):
            return _norm(path if path.startswith("/") else f"{os.cwd}/{path}") in DIRS

    @staticmethod
    def listdir(path):
        return list(DIRS[_norm(path)])

    @staticmethod
    def getcwd():
        return os.cwd

    @staticmethod
    def chdir(path):
        path = _norm(path if path.startswith("/") else f"{os.cwd}/{path}")
        if path not in DIRS:
            raise FileNotFoundError(path)
        os.cwd = path

    @staticmethod
    def system(command):
        os.ran.append(command)
        return 0


class sys:
    exited = False

    @staticmethod
    def exit(code=0):
        sys.exited = True


class glfw:
    KEY_S = 83
    KEY_W = 87
    KEY_X = 88


class _File:
    def __init__(self, path, mode):
        self.path, self.mode = path, mode
        self.written = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if "w" in self.mode:
            FILES[self.path] = "".join(self.written)

    def read(self):
        return FILES[self.path]

    def readlines(self):
        return FILES[self.path].splitlines(keepends=True)

    def writelines(self, lines):
        self.written.extend(lines)


def fopen(file_path, mode="r"):
    path = _norm(file_path if file_path.startswith("/") else f"{os.cwd}/{file_path}")
    if "w" not in mode and path not in FILES:
        raise FileNotFoundError(file_path)
    return _File(path, mode)


# ---- original

FILE_EXPLORER_DEFAULT_FILE_PATH = os.getcwd()

with fopen("parameters.json") as file:
    parameters = load(file)

try:
    FILE_EXPLORER_DEFAULT_FILE_PATH = parameters["file explorer"]["default file path"]
except:
    pass

path_to_font = None  # "path/to/font.ttf"

active_file_explorer = [FILE_EXPLORER_DEFAULT_FILE_PATH]
active_document_viewer = []
active_text_editor = []
active_terminal = []
active_settings = False


def open_settings():
    imgui.begin("Settings")
    imgui.text("Hello, World!")
    imgui.end()

def open_terminal(file_path: str, window_name: str):
    pass

def open_text_editor(file_path: str, window_name: str = None):
    if window_name == None:
        window_name = f"T @ {file_path}"
    global active_text_editor
    _, is_active = imgui.begin(window_name, closable=True)
    imgui.begin_group()
    if not is_active:
        active_text_editor.remove(file_path)
    else:
        with fopen(file_path, "r") as file:
            value = "".join(file.readlines())
        is_changed, text = imgui.input_text_multiline(
            "##label",
            value,
            width=-1,
            height=-1,
            flags=imgui.INPUT_TEXT_AUTO_SELECT_ALL | imgui.INPUT_TEXT_ALLOW_TAB_INPUT,
        )
        io = imgui.get_io()
        # save
        if io.key_ctrl and io.keys_down[glfw.KEY_S]:
            if is_changed:
                with fopen(file_path, "w") as file:
                    parsed = text.split("\n")
                    for i in range(len(parsed) - 1):
                        parsed[i] = parsed[i].rstrip() + "\n"
                    file.writelines(parsed)
    imgui.end_group()
    imgui.end()


def open_document_viewer(file_path: str, window_name: str = None):
    if window_name == None:
        window_name = f"V @ {file_path}"
    global active_document_viewer, active_text_editor
    _, is_active = imgui.begin(window_name, closable=True)
    if not is_active:
        active_document_viewer.remove(file_path)
    else:
        if imgui.button("Edit"):
            active_text_editor.append(file_path)
        imgui.same_line()
        imgui.text("Read only mode")
        with fopen(file_path, "r") as file:
            value = "".join(file.readlines())
        imgui.input_text_multiline(
            "##label",
            value,
            width=-1,
            height=-1,
            flags=imgui.INPUT_TEXT_AUTO_SELECT_ALL | imgui.INPUT_TEXT_READ_ONLY,
        )
    imgui.end()


def open_file_explorer(file_path: str, window_name: str = None):
    if window_name == None:
        window_name = f"X @ {file_path}"
    global active_file_explorer, active_document_viewer
    window_name = f"X @ {file_path}"
    _, is_active = imgui.begin(
        window_name,
        closable=True,
        flags=imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_ALWAYS_AUTO_RESIZE,
    )
    if not is_active:
        active_file_explorer.remove(file_path)
        imgui.end()
        return
    imgui.begin_group()
    imgui.begin_child(
        "files",
        height=350,
        border=True,
        flags=imgui.WINDOW_ALWAYS_VERTICAL_SCROLLBAR
        | imgui.WINDOW_ALWAYS_HORIZONTAL_SCROLLBAR,
    )
    files = [file for file in os.listdir(file_path)]
    # for current working directory
    imgui.push_style_color(imgui.COLOR_BUTTON, r=0.396, g=0.454, b=0.196)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, r=0.36, g=0.66, b=0.02)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, r=0.396, g=0.454, b=0.196)
    if imgui.button("."):
        pass
    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.pop_style_color()

    # for parent working directory
    imgui.push_style_color(imgui.COLOR_BUTTON, r=0.396, g=0.454, b=0.196)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, r=0.36, g=0.66, b=0.02)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, r=0.396, g=0.454, b=0.196)
    if imgui.button(".."):
        os.chdir(f"{file_path}/..")
        active_file_explorer.remove(file_path)
        file_path = os.getcwd()
        active_file_explorer.append(file_path)
    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.pop_style_color()

    for file in files:
        if file == "imgui.ini":
            continue
        if not os.path.isfile(file):
            imgui.push_style_color(imgui.COLOR_BUTTON, r=0.396, g=0.454, b=0.196)
            imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, r=0.36, g=0.66, b=0.02)
            imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, r=0.396, g=0.454, b=0.196)
            if imgui.button(file):
                os.chdir(f"{file_path}/{file}")
                active_file_explorer.remove(file_path)
                file_path = os.getcwd()
                active_file_explorer.append(file_path)
            imgui.pop_style_color()
            imgui.pop_style_color()
            imgui.pop_style_color()
        else:
            if imgui.button(file):
                active_document_viewer.append(f"{file_path}/{file}")
    imgui.end_child()
    enter_pressed, command = imgui.input_text(
        "Console", "", flags=imgui.INPUT_TEXT_ENTER_RETURNS_TRUE
    )
    if enter_pressed:
        os.system(command)
    imgui.same_line()
    if imgui.button("Open in terminal"):
        pass
    imgui.end_group()
    imgui.end()


def handle_key_press():
    io = imgui.get_io()

    # exit
    if io.key_ctrl and io.keys_down[glfw.KEY_W]:
        sys.exit(0)
    # new file explorer
    if io.key_ctrl and io.keys_down[glfw.KEY_X]:
        # active_file_explorer.append(FILE_EXPLORER_DEFAULT_FILE_PATH)
        pass


def frame_commands():
    global active_file_explorer, active_text_editor

    handle_key_press()

    if imgui.begin_main_menu_bar():
        if imgui.begin_menu("File", True):
            clicked_settings, selected_settings = imgui.menu_item(
                "Settings", "Ctrl+S", False, True
            )
            clicked_exit, _ = imgui.menu_item("exit", "Ctrl+W", False, True)
            if clicked_exit:
                sys.exit(0)
            if clicked_settings:
                open_settings()
            imgui.end_menu()
        if imgui.begin_menu("New", True):
            if imgui.menu_item("File explorer", "Ctrl+X", False, True)[0]:
                # active_file_explorer.append(FILE_EXPLORER_DEFAULT_FILE_PATH)
                pass
            if imgui.menu_item("Terminal", "Ctrl+T", False, True)[0]:
                pass
            if imgui.menu_item("Text editor", "Ctrl+E", False, True)[0]:
                pass
            imgui.end_menu()
        imgui.end_main_menu_bar()

    file_explorer_dict = dict()
    for fe in active_file_explorer:
        if fe not in file_explorer_dict:
            open_file_explorer(fe)
            file_explorer_dict[fe] = 1
        else:
            open_file_explorer(fe, window_name=f"X @ {fe} ({file_explorer_dict[fe]})")
            file_explorer_dict[fe] += 1
    for te in active_text_editor:
        open_text_editor(te)
    for dv in active_document_viewer:
        open_document_viewer(dv)


def render_frame(impl, window, font):
    if font is not None:
        imgui.push_font(font)
    frame_commands()
    if font is not None:
        imgui.pop_font()


# ---- bridge
MENU_H = 19         # the main menu bar
GAP = 8
COL_B, COL_C = 470, 1040        # left edges of the viewer and editor columns; explorers sit left of COL_B


def _known(paths, table):
    out = []
    for p in list(paths or [])[:6]:
        if isinstance(p, str) and _norm(p) in table:
            out.append(_norm(p))
    return out


def _stack(names, x, top, bottom, width):
    if not names:
        return
    h = max(60, (bottom - top - GAP * (len(names) - 1)) / len(names))
    for i, name in enumerate(names):
        imgui.set_window_position_labeled(name, x, min(top + i * (h + GAP), bottom - 60), imgui.ALWAYS)
        imgui.set_window_size_named(name, width, h, imgui.ALWAYS)


def draw():
    FILES[NEPTUNE + "/README.md"] = str(STATE.get("readme", ""))
    cwd = STATE.get("cwd")
    os.cwd = _norm(cwd) if isinstance(cwd, str) and _norm(cwd) in DIRS else FILE_EXPLORER_DEFAULT_FILE_PATH
    active_file_explorer[:] = _known(STATE.get("explorers"), DIRS)
    active_document_viewer[:] = _known(STATE.get("viewers"), FILES)
    active_text_editor[:] = _known(STATE.get("editors"), FILES)

    # Places the windows the original leaves to imgui.ini: explorers down the left, viewers in the middle,
    # editors on the right, Settings under the viewers.
    for i, fe in enumerate(dict.fromkeys(active_file_explorer)):
        imgui.set_window_position_labeled(f"X @ {fe}", GAP, MENU_H + GAP + i * 430, imgui.ALWAYS)
    viewers_bottom = SIZE[1] - GAP - (70 if STATE.get("settings") else 0)
    _stack([f"V @ {p}" for p in dict.fromkeys(active_document_viewer)], COL_B, MENU_H + GAP, viewers_bottom,
           COL_C - COL_B - GAP)
    _stack([f"T @ {p}" for p in dict.fromkeys(active_text_editor)], COL_C, MENU_H + GAP, SIZE[1] - GAP,
           SIZE[0] - COL_C - GAP)
    imgui.set_window_position_labeled("Settings", COL_B, SIZE[1] - GAP - 62, imgui.ALWAYS)
    imgui.set_window_size_named("Settings", COL_C - COL_B - GAP, 62, imgui.ALWAYS)

    # main(): path_to_font is None as published, so no font is pushed. It is not a STATE entry: the explorers are
    # always-auto-resize windows around a full width child, so a larger font widens them for good.
    render_frame(None, None, None)
    if STATE.get("settings"):
        open_settings()             # what File > Settings opens

    STATE["explorers"] = list(active_file_explorer)
    STATE["viewers"] = list(active_document_viewer)
    STATE["editors"] = list(active_text_editor)
    STATE["cwd"] = os.getcwd()
    STATE["readme"] = FILES[NEPTUNE + "/README.md"]
