"""A log: many lines of event history, searched and read a page at a time.

    draw_log(Events.lines, name='log')                      # a tuple of strings, oldest first
    Events.lines += ('saved model.pt',)                     # append: pass the new tuple next run

The top line is the pager (pager_view.py) and the search box (search_box_view.py): typing keeps
the entries that contain the text, case blind, and goes back to the first page of them. Below,
the page's entries in order, each beside its number in the whole log and wrapped in full, in a
list that scrolls. The query and the page are the view's own and persist; an append keeps both.

Cost: an append only searches the new entries; a new query searches them all once. The levers are
`page_size=`, `GAP` and the colours of value_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.core_decoration import no_save_exclude
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.text_view import draw_text
from meltygui.view.common.value_view import SLATE, look

GAP = 4.0                       # pixels between the controls of the top line and between entries
EMPTY, NONE = 'No entries', 'No matches'


@no_save_exclude('searched', 'found', 'matches')
class Reading(DictConversion):
    """What a reader of the log holds: the query and the page, kept with the session, and the
    entries that match, found again after a load."""
    def __init__(self):
        super().__init__()
        self.query = ''
        self.page = 1
        self.searched = ()      # the log `matches` was found in
        self.found = None       # the query it was found for
        self.matches = []       # indices into the log, in order

    def search(self, log):
        """Bring `matches` up to `log`: only its new tail after an append, all of it otherwise."""
        start = len(self.searched)
        if self.found != self.query or log[:start] != self.searched:
            start, self.matches = 0, []
        query = self.query.lower()
        self.matches += [at for at in range(start, len(log)) if query in log[at].lower()]
        self.searched, self.found = log, self.query


@gui(listen=(), height=None)
def line(input_value: tuple, digits=1, width=0.0):
    """One entry: its number, dim, in a gutter `digits` wide, and its text wrapped at the rest."""
    at, text = input_value
    number = imgui.calc_text_size('0' * digits).x
    draw_text(str(at + 1), name='number', color=look(SLATE).dim, width=number)
    imgui.same_line(spacing=GAP)
    draw_text(text, name='text')


@gui(scroll=True)
def entries(input_value: tuple, note='', digits=1):
    """The page's (index, text) entries under one another; `note` when there are none."""
    if not input_value:
        draw_text(note, name='note', color=look(SLATE).dim)
    for entry in input_value:
        line(entry, key=entry[0], digits=digits)
        imgui.dummy(0.0, GAP)


@gui(listen=())
def draw_log(input_value: tuple = (), page_size=20, reading: Reading = None):
    """Draw the log a page of matches at a time. Returns (False, input_value): reading never
    edits it. Width and height fill by default."""
    size = max(1, int(page_size))
    reading.search(input_value)
    pages = max(1, -(-len(reading.matches) // size))
    _, reading.page = draw_pager(reading.page, name='pager', total=pages)
    imgui.same_line(spacing=GAP)
    typed, query = draw_search_box(reading.query, name='search')
    if typed:
        reading.query = query
        reading.page = 1
        reading.search(input_value)
    first = (reading.page - 1) * size
    shown = tuple((at, input_value[at]) for at in reading.matches[first:first + size])
    note = NONE if input_value else EMPTY
    entries(shown, name='entries', note=note, digits=len(str(len(input_value))), height=1e8)
    return False, input_value
