"""The curator, with a search that also reads the notes: type "50 lux" or "not for loan".

    .venv/bin/python examples/curator_notes_search.py

Every other pane is curator.py's, on the same Exhibit.pkl. Each word of the search must appear in
the title, the catalogue number, the kind, the place or the notes, in any order, ignoring case.
Lever: `fields`, what a search reads.
"""
from curator import IDS, SPECIMENS, SIZES, Exhibit, compare, shortlist, title
from meltygui import columns, gui, os_window
from meltygui.rust import draw_list, draw_search_box, draw_text


def fields(id):
    s = SPECIMENS[id]
    return f'{id} {s.title} {s.kind} {s.place} {s.notes}'.casefold()


TEXT = {id: fields(id) for id in IDS}


class Search:
    def __init__(self):
        self.query = ''


class Found:
    """The IDs the query keeps, worked out again only when it changes (draw_list compares identity)."""
    def __init__(self):
        self.query, self.ids = None, IDS

    def of(self, query):
        if query != self.query:
            words = query.casefold().split()
            self.query, self.ids = query, tuple(id for id in IDS if all(w in TEXT[id] for w in words))
        return self.ids


@gui(no_save=('found',))
def finder(input_value: object = None, *, search: Search, found: Found):
    _, search.query = draw_search_box(search.query, name='search')
    ids = found.of(search.query)
    draw_text(f'{len(ids)} of {len(IDS)}', name='count', width=None)
    return draw_list(input_value, name='list', options=ids, label=title)


@os_window(min_width=760, min_height=420)
def curator_notes(split: list):
    with columns(('find', 'compare', 'shortlist'), sizes=split or SIZES, mins=(220, 260, 340), padding=6) as panes:
        with panes.cell('find'):
            _, Exhibit.picked = finder(Exhibit.picked, name='finder')
        with panes.cell('compare'):
            _, Exhibit.pinned = compare(Exhibit.pinned, picked=Exhibit.picked, listed=Exhibit.shortlist)
        with panes.cell('shortlist'):
            _, Exhibit.shortlist = shortlist(Exhibit.shortlist)
        split[:] = panes.sizes()
