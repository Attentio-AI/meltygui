"""NVTX API reference page: a manual section with headings, quoted text, a list and a code sample."""
import contextlib

import meltygui_imgui as imgui

TITLE = "NVTX API for Compute Sanitizer"
SIZE = (1125, 917)

PAGE_LEFT, PAGE_TOP = 250, 69      # the page frame; the left of the window is empty
META_LEFT = 542                    # the small line of links at the top right
PAGE_INSET = 6                     # window edge to page frame
COLUMN_INSET = 24                  # page frame to the column the sections fill
PAD = 4                            # outline to what it holds
LIST_INDENT = 40                   # quoted text to a list
CODE_INDENT = 8                    # quoted text to the code sample
BODY_SCALE, HEAD_SCALE, TITLE_SCALE, META_SCALE = 1.35, 1.4, 1.55, 0.9
GREEN = (0.46, 0.72, 0.0, 1.0)
LINE = (0.59, 0.59, 0.63, 1.0)     # outline of a box
ITEM_SPACING = (8, 0)              # BODY_SCALE sets the 18 px line pitch

META = "NVTX API (PDF) - v2022.4.1 (older) - Last updated January 18, 2023 - Send Feedback"
SUBTITLE = "The reference manual on NVTX API for Compute Sanitizer."
OVERVIEW = (
    "The NVTX Memory API allows CUDA programs to notify Compute Sanitizer about memory restrictions: memory pools "
    "management or permissions restrictions, in addition to memory labeling. The tools are notified through NVTX, "
    "a header-only C library. Latest NVTX headers are on our GitHub repository "
    "(experimental branch)."
)
GOALS = [
    "Programs can mark allocations as memory pools, allowing Compute Sanitizer to be aware of which parts of this "
    "allocation are used. Memcheck reports accesses to unregistered parts of the pool, errors that could otherwise "
    "be missed. With Initcheck and --track-unused-memory yes, unused memory in non-registered regions is reported too.",
    "Programs can label allocations with meaningful names, allowing you to identify an allocation by its name "
    "(e.g., allocation that is leaking, or unused).",
    "Programs can restrict some allocations to a set of permissions (e.g., read-only or write-only) for a specific "
    "scope (e.g., CUDA stream, device or whole program). Memcheck reports violations as errors.",
]
COMPATIBILITY = (
    "The NVTX Memory API is supported by Compute Sanitizer starting CUDA 11.3, using the --nvtx yes option. "
    "Starting CUDA 12.0, this option is enabled by default."
)
CODE = [
    "// NVTX calls are not allowed before CUDA runtime initialization.",
    "",
    "// Forces CUDA runtime initialization.",
    "cudaFree(0);",
]

# The screen's state: the checkbox at the top left shows or hides the code sample; the rest changes the layout.
STATE = {
    "show_code": True,
    "quote_indent": 35,            # the quoted sections, from the page's left
    "overview": OVERVIEW,          # longer text wraps onto more lines
    "goals": list(GOALS),          # one box per entry; empty removes the list
}


@contextlib.contextmanager
def box(left, right=None, pad=PAD, gap=0, outline=True):
    """Lay out what is drawn inside, outline it, then move down to the next box. right=None fits the content."""
    top = imgui.get_cursor_screen_pos().y
    imgui.set_cursor_screen_pos((left + pad, top + pad))
    imgui.push_text_wrap_pos((right or imgui.get_window_width()) - pad)
    with imgui.begin_group():
        yield
    imgui.pop_text_wrap_pos()
    bottom = imgui.get_item_rect_max().y + pad
    if right is None:
        right = imgui.get_item_rect_max().x + pad
    if outline:
        imgui.get_window_draw_list().add_rect(left, top, right, bottom, LINE)
    imgui.set_cursor_screen_pos((left, bottom))
    imgui.dummy(right - left, 0)
    imgui.set_cursor_screen_pos((left, bottom + gap))


@contextlib.contextmanager
def scaled(scale):
    imgui.set_window_font_scale(scale)
    yield
    imgui.set_window_font_scale(BODY_SCALE)


def draw():
    page_right = imgui.get_window_width() - PAGE_INSET
    column_right = page_right - COLUMN_INSET
    quote_left = PAGE_LEFT + STATE["quote_indent"]
    list_left = quote_left + LIST_INDENT
    code_left = quote_left + CODE_INDENT

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    imgui.set_cursor_screen_pos((10, 10))
    _, STATE["show_code"] = imgui.checkbox("##show_code", STATE["show_code"])
    if imgui.is_item_hovered():
        imgui.set_tooltip("Show the code sample")
    imgui.set_window_font_scale(BODY_SCALE)

    imgui.set_cursor_screen_pos((PAGE_LEFT, PAGE_TOP))
    with box(PAGE_LEFT, page_right, pad=0):
        with box(META_LEFT, page_right, gap=24):
            with scaled(META_SCALE):
                imgui.text(META)

        with box(PAGE_LEFT, column_right, pad=0):
            with box(PAGE_LEFT, None, gap=0):
                with scaled(TITLE_SCALE):
                    imgui.text_colored("NVTX API for Compute Sanitizer Reference Manual", *GREEN)
                imgui.dummy(0, 15)
                imgui.text(SUBTITLE)
            imgui.dummy(0, 21)

            with box(PAGE_LEFT, column_right, pad=0, gap=19):
                with box(PAGE_LEFT, column_right, outline=False, gap=21):
                    with scaled(HEAD_SCALE):
                        imgui.text_colored("1. Introduction", *GREEN)
                with box(quote_left, column_right, pad=0):
                    with box(quote_left, column_right, gap=0):
                        with scaled(HEAD_SCALE):
                            imgui.text_colored("1.1. Overview", *GREEN)
                        imgui.dummy(0, 8)
                    if STATE["overview"]:
                        with box(quote_left, column_right, gap=9):
                            imgui.text_wrapped(STATE["overview"])
                    with box(quote_left, column_right, outline=False, gap=13):
                        imgui.text("This API has the following main goals:")
                    goals = STATE["goals"]
                    if goals:
                        with box(list_left, column_right, pad=0):
                            for index, goal in enumerate(goals):
                                last = index == len(goals) - 1
                                with box(list_left, column_right, gap=0 if last else 6):
                                    imgui.text_wrapped(goal)

            with box(PAGE_LEFT, column_right, pad=0):
                with box(PAGE_LEFT, column_right, outline=False, gap=21):
                    with scaled(HEAD_SCALE):
                        imgui.text_colored("2. Usage", *GREEN)
                with box(quote_left, column_right, pad=0):
                    with box(quote_left, column_right, gap=0):
                        with scaled(HEAD_SCALE):
                            imgui.text_colored("2.1. Compatibility and Requirements", *GREEN)
                        imgui.dummy(0, 8)
                    with box(quote_left, column_right):
                        imgui.text("The Compute Sanitizer tools require CUDA 11.0 or newer.")
                    with box(quote_left, column_right, gap=9):
                        imgui.text_wrapped(COMPATIBILITY)
                    with box(quote_left, None):
                        imgui.text_wrapped("Compute Sanitizer requires the CUDA runtime to be initialized before "
                                           "calling NVTX.")
                        if STATE["show_code"]:
                            imgui.dummy(0, 20)
                            with box(code_left, None):
                                for line in CODE:
                                    imgui.text(line)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)
