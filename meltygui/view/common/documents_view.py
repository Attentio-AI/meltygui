"""Open notes: tabs to switch, the active note's text below, wrapped and scrolled.

    _, Notes.current = draw_documents(Notes.current, options=Notes.open, label=title, content=text)

`options` holds the caller's note IDs, `label(id)` names a tab and `content(id)` returns the text.
Each note keeps its own scroll position. PAD is the margin around the text. A view is at most 8192 px
tall, so a note is drawn as a column of pieces cut for ROWS pixels of rows at the pane's width.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.tabs_view import draw_tabs

PAD = 12.0
ROWS = 4096.0       # the pixels of rows a piece is cut for: half of the 8192 a view may be tall


def pieces(text, per_row, rows):
    """`text` cut after a newline, or else a space, into pieces of at most `rows` rows of
    `per_row` characters each. A line counts one row at least."""
    found, start, used, at = [], 0, 0, 0
    while True:
        end = text.find('\n', at)
        stop = len(text) if end < 0 else end
        need = 1 + (stop - at) // per_row
        if used and used + need > rows:
            found.append(text[start:at])
            start, used = at, 0
        while need > rows:
            cut = at + rows * per_row
            cut = text.rfind(' ', at, cut) + 1 or cut
            found.append(text[start:cut])
            start = at = cut
            need = 1 + (stop - at) // per_row
        used += need
        if end < 0:
            break
        at = end + 1
    found.append(text[start:])
    return found


class Pages:
    def __init__(self):
        self.key = None
        self.pieces = []

    def cut(self, text, width):
        per_row = max(1, int(width // imgui.core._box_text('W').x))
        rows = max(1, int(ROWS // imgui.get_text_line_height_with_spacing()))
        if self.key is None or self.key[0] is not text or self.key[1:] != (per_row, rows):
            self.key, self.pieces = (text, per_row, rows), pieces(text, per_row, rows)
        return self.pieces


@gui(height=None, listen=())
def _page(input_value: str, width=0.0):
    imgui.push_text_wrap_pos(max(1.0, width))
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()


@gui(scroll=True, no_save=('pages',))
def _reader(input_value: str, pages: Pages, width=0.0):
    imgui.dummy(0.0, PAD)
    wide = max(1.0, width - 2 * PAD)
    for i, piece in enumerate(pages.cut(input_value, wide)):
        _page(piece, key=i, left=PAD, width=wide)
    imgui.dummy(0.0, PAD)


@gui()
def draw_documents(input_value: object = None, options=(), label=str, content=str):
    """Switch between the note IDs in `options` and read the current one's `content(id)`.
    `label` names an ID. Returns (changed, current)."""
    changed, value = draw_tabs(input_value, options=options, label=label)
    if value in options:
        _reader(content(value), key=value if type(value) in (str, int) else None)
    return changed, value
