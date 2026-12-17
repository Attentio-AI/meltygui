"""The surface's ImGui frame and root window, with a stack that reports unmatched ends,
plus the colored traceback printer the runtime prints caught errors with."""
import sys
import traceback
from enum import Enum

import meltygui_imgui as imgui

from meltygui.core.windowing.glfw_utils import print_stack_trace
from meltygui.core.rendering.core_decoration import Core
from meltygui.core.runtime.singleton import singleton


class GroupType(Enum):
    WINDOW = 0
    CHILD = 1
    FRAME = 2
    STYLE = 3
    COLOR = 4


@singleton
class LSDView:
    def __init__(self):
        self.group_stack = []
        self.style_stack = []
        self.color_stack = []


def _close(stack, kind, name, opener):
    if stack and stack[-1] == kind:
        stack.pop()
    else:
        print_stack_trace()
        print(f"Error: {name}() called without matching {opener}()")


def new_frame():
    LSDView().group_stack.append(GroupType.FRAME)
    return imgui.new_frame()


def end_frame():
    # The overlay channels merge before ImGui finalizes the frame: its render path needs them merged.
    Core.melty.finalize_overlay_channels()
    _close(LSDView().group_stack, GroupType.FRAME, 'end_frame', 'new_frame')
    return imgui.end_frame()


def begin(str_label, closable=False, flags=0):
    LSDView().group_stack.append(GroupType.WINDOW)
    return imgui.begin(str_label, closable, flags)


def end():
    _close(LSDView().group_stack, GroupType.WINDOW, 'end', 'begin')
    return imgui.end()


def push_style_color(ImGuiCol_variable, float_r, float_g, float_b, float_a=1.):
    LSDView().color_stack.append(GroupType.COLOR)
    return imgui.push_style_color(ImGuiCol_variable, float_r, float_g, float_b, float_a)


def pop_style_color(size=1):
    for _ in range(size):
        _close(LSDView().color_stack, GroupType.COLOR, 'pop_style_color', 'push_style_color')
        imgui.pop_style_color(1)


def push_style_var(ImGuiStyleVar_variable, value):
    LSDView().style_stack.append(GroupType.STYLE)
    return imgui.push_style_var(ImGuiStyleVar_variable, value)


def pop_style_var(size=1):
    for _ in range(size):
        _close(LSDView().style_stack, GroupType.STYLE, 'pop_style_var', 'push_style_var')
        imgui.pop_style_var(1)


# Traceback colors: ANSI codes, change them here.
YELLOW, BLUE, GREEN, RED, BOLD, RESET = '\033[93m', '\033[94m', '\033[92m', '\033[91m', '\033[1m', '\033[0m'


def _view_names(exc_traceback):
    """The view each frame was drawing (`attr_name`, the `input_value`'s name or type, else `self`'s type)."""
    names = []
    while exc_traceback is not None and exc_traceback.tb_next is not None:
        local = exc_traceback.tb_frame.f_locals
        name = local.get('attr_name', "")
        if name == "":
            if 'input_value' in local:
                value = local['input_value']
                name = getattr(value, 'name', None) or ("" if value is None else type(value).__name__)
            elif 'self' in local:
                name = f"self is {type(local['self']).__name__}"
        names.append(name)
        exc_traceback = exc_traceback.tb_next
    return names


def print_colored_traceback(exc_type=None, exc_value=None, exc_traceback=None, limit=None, file=None, color=None):
    """Print the caller stack, then the exception's frames with the view each was drawing."""
    if exc_type is None:
        exc_type, exc_value, exc_traceback = sys.exc_info()
    file = sys.stdout if file is None else file
    if exc_value is None:
        print_stack_trace()
        return
    names = _view_names(exc_traceback)
    stack = [] if exc_traceback is None else traceback.extract_stack(exc_traceback.tb_frame)
    for frame in stack[:-1]:
        print(f"{YELLOW}File \"{frame.filename}\", line {frame.lineno}{RESET}{BOLD}{BLUE} {frame.name}{RESET}")
        print(f"     {YELLOW}{frame.line}{RESET}")
    print(f"{YELLOW}-------- Error Caught -------{RESET}")
    frames = traceback.TracebackException(type(exc_value), exc_value, exc_traceback,
                                          limit=limit, compact=True).stack
    for idx, frame in enumerate(frames):
        name = names[idx] if idx < len(names) else ""
        print(f"{YELLOW}File \"{frame.filename}\", line {frame.lineno}{RESET}{BOLD}{BLUE} {frame.name}{RESET} "
              f"{GREEN}{name}{RESET}")
        last = idx == len(frames) - 1
        print(f"     {BOLD + RED if last else YELLOW}{frame.line}{RESET}")
    for line in traceback.format_exception_only(exc_value):
        file.write(f"{YELLOW}{line}{RESET}")
