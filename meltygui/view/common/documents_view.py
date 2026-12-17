"""Documents: tabs of the open notes over the full text of the selected one, which scrolls.

    picked, Desk.note = draw_documents(Desk.note, options=NOTES, label=title, content=read)

`options` are the notes' IDs and `label(id)` their titles, as draw_tabs takes them (keep them
module constants); `content(id)` is the note's text. The value is the selected ID: one that is
not among `options` (None on a first run) shows the first note and returns it as a change.

Each note keeps its own scroll, so switching back returns to where it was read. A long note is
drawn a paragraph at a time, only the paragraphs in view. PAD is the margin around the text,
CHUNK the longest run of characters one paragraph view holds (past it the paragraph breaks at a
space, so no view grows past the 8192 px a view may have).
"""
from bisect import bisect_right

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.dict_view import end
from meltygui.view.common.tabs_view import chosen, draw_tabs
from meltygui.view.common.text_view import draw_text
from meltygui.view.common.value_view import SLATE, look

PAD = 12.0
CHUNK = 2000


def paragraphs(text):
    """The text as the blocks drawn one view each: its lines, a line over CHUNK cut at a space."""
    blocks = []
    for line in text.split('\n'):
        while len(line) > CHUNK:
            cut = line.rfind(' ', 0, CHUNK) + 1 or CHUNK
            blocks.append(line[:cut])
            line = line[cut:]
        blocks.append(line)
    return blocks


class Pages:
    """The measured layout of one text at one width: its blocks and the top of each, then the end."""
    def __init__(self):
        self.text = self.width = None
        self.blocks, self.tops = [], [0.0]

    def measure(self, text, width):
        if text is self.text and width == self.width:
            return
        self.text, self.width = text, width
        self.blocks = paragraphs(text)
        self.tops, top = [0.0], 0.0
        for block in self.blocks:
            top += imgui.calc_text_size(block or ' ', False, width).y
            self.tops.append(top)


@gui(scroll=True, no_save=('pages',))
def page(input_value: str, pages: Pages, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    """The text, read only: the blocks in view, each a draw_text at its measured top."""
    event.scrolled()                    # asked on every run: a scroll runs this view to declare what came into sight
    wide = max(width - 2.0 * PAD, 1.0)
    pages.measure(input_value, wide)
    top = scroll_offset[1]
    first = max(bisect_right(pages.tops, top - PAD) - 1, 0)
    last = min(bisect_right(pages.tops, top + height), len(pages.blocks))
    for at in range(first, last):
        draw_text(pages.blocks[at], key=at, left=PAD, top=PAD + pages.tops[at], width=wide, height=None)
    end(None, name='end', left=0.0, top=pages.tops[-1] + PAD, width=1.0, height=PAD)
    return False, input_value


@gui
def draw_documents(input_value, options=(), label=str, content=str, width=0.0, height=0.0):
    """Returns (True, id) in the run another note is picked. Fills by default; the tabs are one
    row and the note's text takes the rest."""
    found = entries(options, label)
    if not found:
        return False, input_value
    at = max(chosen(found, input_value), 0)
    value = found[at][1]
    _, value = draw_tabs(value, name='tabs', options=options, label=label)
    at = max(chosen(found, value), 0)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, imgui.get_cursor_pos_y(), width, height, look(SLATE).field)
    page(content(value), key=('page', at), width=1e8, height=1e8)
    return value is not input_value, value
