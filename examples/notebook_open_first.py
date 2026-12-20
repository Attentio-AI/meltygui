"""The field-notes reader of notebook.py, with the open notes that match a search listed first.

    .venv/bin/python examples/notebook_open_first.py

The idea under test: after a new search, the notes you already have open come back at the top of
the list, above a small gap, so rediscovering one needs no scrolling. Everything else is notebook.py.

Type in the search field to narrow the list. Click a note to open it as a tab, open a few more,
switch with the tabs and press Close to drop the active one. Notes that are open carry a bar in the
list, so a later search shows which of its hits you already have, and the tabs keep every open note
whatever the search shows. `Notebook` keeps the open notes and the active one in Notebook.pkl
beside this file; the search, the split and each note's scroll position come back with the session.
"""
import functools
import random
from datetime import date, timedelta
from typing import NamedTuple

from meltygui import columns, gui, imgui, os_window, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_str, draw_tabs

# Levers: the archive's size and seed, sizes in logical pixels, colours.
COUNT = 4000
SEED = 7
PAD = 8.0
GAP = 4.0               # room above and below the two lines of a list row
WRAP = 640.0            # longest line of a note's text
SEPARATE = 12.0         # gap between the open notes at the top of the list and the rest
HOT = (0.20, 0.24, 0.30)
PICK = (0.22, 0.34, 0.50)
MARK = (1.40, 0.80, 0.25)   # the bar on an open note; above white on an HDR display
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)


# --- the archive -------------------------------------------------------------
class Note(NamedTuple):
    id: int
    title: str
    site: str
    day: date
    observer: str
    text: str


TITLES = ('Morning bird count', 'Creek survey', 'Evening bird count', 'Frog chorus', 'Meadow transect',
          'Beaver activity', 'Raptor watch', 'Owl call-back', 'Pollinator walk', 'Tide pool census',
          'Snow tracking', 'Bat detector night', 'Moth light trap', 'Fungi foray', 'Water quality check')
SITES = ('Alder Flat', 'Cedar Hollow', 'Heron Marsh', 'Lookout Ridge', 'Mill Creek', 'North Meadow',
         'Quarry Pond', 'Salt Point', 'Spruce Bog', 'Willow Bend')
OBSERVERS = ('Ana', 'Bo', 'Chen', 'Dara', 'Eli', 'Femi', 'Greta', 'Hiro')
SPECIES = ('song sparrow', 'red-winged blackbird', 'great blue heron', 'belted kingfisher', 'Pacific wren',
           'barred owl', 'red-tailed hawk', 'osprey', 'tree frog', 'rough-skinned newt', 'beaver',
           'river otter', 'mule deer', 'black bear', 'bumble bee', 'mourning cloak', 'chanterelle',
           'turkey tail', 'ochre sea star', 'giant green anemone', 'little brown bat', 'luna moth')
WEATHER = ('Clear and still.', 'Overcast, light wind from the west.', 'Drizzle on and off.',
           'Fog until mid-morning, then sun.', 'Cold, frost on the boardwalk.', 'Warm and humid.',
           'Gusty, whitecaps on the water.', 'Fresh snow overnight.')
LINES = ('Counted {n} {s} along the main trail.', 'Heard {s} calling from the far bank, about {n} individuals.',
         'Photographed {s} near the culvert.', 'No sign of {s} where it was seen last month.',
         'Found tracks that look like {s}, {n} sets crossing the mud.', '{s} feeding at the water line.',
         'Water level about {n} cm above the post mark.', 'Trail washed out past marker {n}, took the upper loop.',
         'Left the camera trap at station {n}; check batteries next visit.', 'Pair of {s} with young.',
         'First {s} of the season.', 'Unusually many {s} today, at least {n}.')


def archive(count=COUNT, seed=SEED):
    """`count` notes made up from the tables above, the same every run. Titles repeat on purpose."""
    rng = random.Random(seed)
    start = date(2019, 1, 1)
    notes = []
    for at in range(count):
        lines = [rng.choice(WEATHER)]
        for _ in range(rng.randint(3, 14)):
            lines.append(rng.choice(LINES).format(n=rng.randint(1, 40), s=rng.choice(SPECIES)))
        notes.append(Note(at, rng.choice(TITLES), rng.choice(SITES), start + timedelta(days=rng.randrange(2500)),
                          rng.choice(OBSERVERS), ' '.join(lines).replace(' ' * 2, ' ')))
    notes.sort(key=lambda note: note.day, reverse=True)
    return {note.id: note for note in notes}


NOTES = archive()
HAYSTACK = {key: f'{n.title} {n.site} {n.observer} {n.day.isoformat()} {n.text}'.lower() for key, n in NOTES.items()}


@functools.lru_cache(maxsize=64)
def search(query: str) -> tuple:
    """The ids of the notes holding every word of `query`, newest first. The same query gives the
    same tuple, so the list runs only when the hits change."""
    words = query.lower().split()
    return tuple(key for key, text in HAYSTACK.items() if all(word in text for word in words))


@functools.lru_cache(maxsize=64)
def ordered(query: str, opened: tuple) -> tuple:
    """The hits of `query` with the open ones first, in tab order, and how many of those there are."""
    found = search(query)
    hit = set(found)
    first = tuple(key for key in opened if key in hit)
    held = set(first)
    return first + tuple(key for key in found if key not in held), len(first)


@functools.lru_cache(maxsize=16)
def captions(opened: tuple) -> dict:
    """{caption: id} for the tabs. A title open twice gets its date; a title and date open twice, the site."""
    notes = [NOTES[key] for key in opened]
    titles = [note.title for note in notes]
    days = [(note.title, note.day) for note in notes]
    shown = {}
    for note in notes:
        caption = note.title
        if titles.count(note.title) > 1:
            caption = f'{caption}, {note.day:%b %d %Y}'
        if days.count((note.title, note.day)) > 1:
            caption = f'{caption}, {note.site}'
        shown[caption] = note.id
    return shown


@save
class Notebook:
    """What a reader comes back to: the open notes in tab order and the active one."""
    opened = []
    active = None


# --- the views ---------------------------------------------------------------
def pitch():
    """Height of a list row: two lines of the font in force and GAP above and below."""
    return 2.0 * imgui.get_text_line_height() + 2.0 * GAP


@gui(cursor=mouse_cursor.HAND)
def row(input_value: int, opened=False, active=False, width=0.0, height=0.0, event=None):
    """One note in the list: title, then date, site and observer. A click returns (True, id)."""
    clicked = event.left_mouse_clicked()
    note = NOTES[input_value]
    draw_list = imgui.get_window_draw_list()
    if active or event.is_hovered():
        draw_list.add_rect_filled(0.0, 0.0, width, height, PICK if active else HOT, 4.0)
    if opened:
        draw_list.add_rect_filled(0.0, GAP, 3.0, height - GAP, MARK, 1.5)
    line = imgui.get_text_line_height()
    draw_list.add_text(PAD, GAP, TEXT, note.title)
    draw_list.add_text(PAD, GAP + line, DIM, f'{note.day:%b %d %Y}   {note.site}   {note.observer}')
    return clicked, input_value


@gui(scroll=True)
def hits(input_value: tuple, opened=(), active=None, first=0, width=0.0):
    """The notes in `input_value`, one `row` each. Returns (True, id) for the one clicked."""
    if not input_value:
        imgui.text('No notes match.')
    picked, step = None, pitch()
    for at, key in enumerate(input_value):
        clicked, _ = row(key, key=key, opened=key in opened, active=key == active,
                         left=0.0, top=at * step + (SEPARATE if first and at >= first else 0.0),
                         width=width - 12.0, height=step)
        if clicked:
            picked = key
    return picked is not None, picked


@gui(height=None)
def page(input_value: Note):
    """A note's heading and its text, wrapped at WRAP or the pane, whichever is narrower."""
    imgui.text_colored(input_value.title, *MARK, 1.0)
    imgui.text_colored(f'{input_value.day:%A, %B %d %Y}   {input_value.site}   {input_value.observer}', *DIM, 1.0)
    imgui.dummy(0.0, PAD)
    imgui.push_text_wrap_pos(min(WRAP, imgui.get_content_region_available().x))
    imgui.text_wrapped(input_value.text)
    imgui.pop_text_wrap_pos()


@gui(scroll=True)
def reader(input_value: Note, width=0.0):
    page(input_value, name='page', left=PAD, top=PAD, width=width - 2.0 * PAD - 12.0)


def close(key, opened, cache):
    """Drop `key` from `opened` and return the neighbour to show instead, or None."""
    at = opened.index(key)
    opened.remove(key)
    cache.invalidate(opened)                    # changed in place, outside the views that show it
    return opened[min(at, len(opened) - 1)] if opened else None


@gui
def browser(input_value, opened=(), query='', width=0.0, height=0.0, draw_state=None):
    """The search field, how many notes it finds and the list of them. `input_value` is the
    active note; a click in the list returns (True, id). The query is this view's own state."""
    typed, draw_state.query = draw_str(query, name='query')
    found, first = ordered(draw_state.query, tuple(opened))
    imgui.text_colored(f'{len(found)} of {len(NOTES)} notes, {first} open', *DIM, 1.0)
    top = imgui.get_cursor_pos_y() + GAP
    return hits(found, name='hits', opened=opened, active=input_value, first=first,
                left=0.0, top=top, width=width, height=height - top)


@gui
def desk(input_value, opened=(), width=0.0, height=0.0, cache=None):
    """The open notes as tabs with Close before them, and the active note under them. Returns the
    note to show after a tab or Close is pressed."""
    if input_value is None:
        imgui.text_colored('Pick a note in the list to open it here.', *DIM, 1.0)
        return False, input_value
    closed, _ = draw_button('Close', name='close', width=None)
    imgui.same_line()
    _, active = draw_tabs(input_value, name='tabs', options=captions(tuple(opened)))
    if closed:
        active = close(active, opened, cache)
    if active is not None:
        top = imgui.get_cursor_pos_y() + PAD
        reader(NOTES[active], key=active, left=0.0, top=top, width=width, height=height - top)
    return active != input_value, active


@os_window(width=1200, height=760, min_width=520, min_height=320)
def notebook(split: list, cache=None):
    # Notes saved by an earlier archive may be gone.
    Notebook.opened[:] = [key for key in Notebook.opened if key in NOTES]
    if Notebook.active not in Notebook.opened:
        Notebook.active = Notebook.opened[-1] if Notebook.opened else None
    with columns(('notes', 'reader'), sizes=split or (1.0, 2.0), mins=(240, 260), padding=8) as panes:
        with panes.cell('notes'):
            picked, key = browser(Notebook.active, name='browser', opened=Notebook.opened)
            if picked and key not in Notebook.opened:
                Notebook.opened.append(key)
                cache.invalidate(Notebook.opened)
            if picked:
                Notebook.active = key
        with panes.cell('reader'):
            _, Notebook.active = desk(Notebook.active, name='desk', opened=Notebook.opened)
        split[:] = panes.sizes()
