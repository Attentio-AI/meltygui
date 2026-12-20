"""Field notes, ranked: notebook.py with one idea tried. A search lists the notes whose title,
place, date or ID match first, then those that match only in their text, and each of those shows
the sentence that matched instead of its date and place.

    .venv/bin/python examples/notebook_ranked.py

The rest is notebook.py as it was:

Type in the search to narrow the library: every word must appear in a note's title, place, date,
ID or text. Press a note to open it as a tab on the right; it stays there through any later
search, and the list marks it while it is open. Pressing an open note switches to its tab.
Close drops the current tab and keeps the others. Notes that share a title show their IDs on
the tabs. Search, open tabs, the current tab, the split and each note's scroll survive a restart
(`Ranked.pkl` beside this file, apart from notebook.py's).

Levers: COUNT and the word lists make the sample, GAP and LINES shape a row, PAGE the reader's
margin and TITLE its heading size.
"""
import random
from datetime import date, timedelta

from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_str, draw_tabs
from meltygui.view.common.value_view import PAD, ROUND, SLATE, look

COUNT = 6000
GAP = 4.0                       # above, between and below the two lines of a row
LINES = 2                       # lines in a row of the list: the title, then date, place and ID
MARK = 3.0                      # the bar at the left of a row whose note is open
PAGE = 14.0                     # margin around a note in the reader
TITLE = 3                       # font size step of a note's heading

TITLES = ('Heron count', 'Creek survey', 'Moth trap', 'Owl pellets', 'Frost line', 'Beaver lodge',
          'Spring flush', 'Bat detector', 'Lichen plot', 'Track plate', 'Dawn chorus', 'Mud flat')
PLACES = ('Willow Marsh', 'North Ridge', 'Cedar Hollow', 'Stony Ford', 'Long Meadow', 'Fen Edge',
          'Old Orchard', 'Pine Bluff', 'Mill Pond', 'Gravel Bar')
SKY = ('Overcast, light wind from the west.', 'Clear and still, frost on the boardwalk.',
       'Drizzle, then sun by mid morning.', 'Warm and humid, cicadas loud.',
       'Fog lifting slowly off the water.', 'Gusty, cloud moving fast from the north.')
SEEN = ('Two great blue herons fishing the shallows.', 'Fresh beaver cuttings on the alder stems.',
        'Barred owl calling twice from the hemlocks.', 'Deer tracks crossing the trail toward the creek.',
        'A single kingfisher working the riffle.', 'Mink running the bank, gone under the roots.',
        'Wood frogs chorusing from the vernal pool.', 'Spotted sandpiper teetering on the gravel.',
        'Pellet under the snag: vole skulls, three of them.', 'Luna moth on the trap sheet at first light.',
        'Muskrat push-up rebuilt since last week.', 'Fox scat on the stone wall, full of berries.',
        'Water level down about a hand since the last visit.', 'Lichen crust spreading on the north face.')
THINK = ('Worth checking again at dusk.', 'Compare with the count from last spring.',
         'Camera trap battery replaced.', 'Need a better photo of the bill.',
         'Ask about the culvert work upstream.', 'Plot stakes still in place.',
         'Could be the same bird as before.', 'Sample bag 4 kept for the lab.')


class Note:
    __slots__ = ('id', 'title', 'place', 'date', 'text', 'words', 'head')

    def __init__(self, id, title, place, date, text):
        self.id, self.title, self.place, self.date, self.text = id, title, place, date, text
        self.words = f'{id} {title} {place} {date} {text}'.casefold()
        self.head = f'{id} {title} {place} {date}'.casefold()


def sample(count):
    """A notebook of `count` notes, the same each run. Titles repeat on purpose."""
    pick = random.Random(7).choice
    notes = []
    for n in range(1, count + 1):
        day = (date(2019, 1, 1) + timedelta(days=n * 7 // 9)).isoformat()
        paragraphs = [' '.join((pick(SKY), pick(SEEN), pick(SEEN), pick(THINK))) for _ in range(1 + n % 4)]
        notes.append(Note(f'N{n:05}', pick(TITLES), pick(PLACES), day, '\n\n'.join(paragraphs)))
    return notes


NOTES = sample(COUNT)
BY_ID = {note.id: note for note in NOTES}


@save
class Ranked:
    """What the reader has open, kept between runs in Ranked.pkl."""
    open = []                   # note IDs, in tab order
    current = None              # the ID of the tab in front


Ranked.open[:] = [id for id in Ranked.open if id in BY_ID]     # notes a smaller COUNT dropped
if Ranked.current not in Ranked.open:
    Ranked.current = Ranked.open[0] if Ranked.open else None


class Found:
    """The notes a search keeps, worked out again only when the search changes."""
    def __init__(self):
        self.query, self.notes, self.words = None, NOTES, ()

    def of(self, query):
        if query != self.query:
            words = query.casefold().split()
            self.query = query
            hits = [note for note in NOTES if all(word in note.words for word in words)]
            self.notes = [note for note in hits if all(word in note.head for word in words)]
            self.notes += [note for note in hits if not all(word in note.head for word in words)]
            self.words = words
        return self.notes


def caption(id):
    """A tab's caption: the title, and the ID when another open note has the same title."""
    title = BY_ID[id].title
    twins = sum(BY_ID[other].title == title for other in Ranked.open)
    return f'{title}  {id}' if twins > 1 else title


def pitch():
    return LINES * imgui.get_text_line_height() + (LINES + 1) * GAP


def why(note, words):
    """The second line of a row: date and place, or the first sentence holding a search word
    when the words are only in the text."""
    if all(word in note.head for word in words):
        return f'{note.date}   {note.place}'
    sentences = note.text.replace('\n\n', ' ').split('. ')
    return next((s for s in sentences if any(w in s.casefold() for w in words)), note.place)


# --- the library --------------------------------------------------------------
@gui(cursor=mouse_cursor.HAND)
def row(input_value: Note, selected=False, opened=False, words=(), width=0.0, height=0.0, event=None):
    """One note in the list. Returns (pressed, note)."""
    pressed = event.left_mouse_down()
    imgui.dummy(width, height)
    colors, ink = look(SLATE), imgui.get_window_draw_list()
    if selected or event.is_hovered():
        ink.add_rect_filled(0.0, 0.0, width, height, colors.select if selected else colors.on, ROUND)
    if opened:
        ink.add_rect_filled(0.0, GAP, MARK, height - GAP, colors.caret, MARK * 0.5)
    line = imgui.get_text_line_height()
    tag = imgui.calc_text_size(input_value.id).x
    ink.push_clip_rect(0.0, 0.0, width - tag - 2 * PAD, height, True)
    ink.add_text(PAD + MARK, GAP, colors.caret, input_value.title)
    ink.add_text(PAD + MARK, 2 * GAP + line, colors.dim, why(input_value, words))
    ink.pop_clip_rect()
    ink.add_text(width - tag - PAD, GAP, colors.dim, input_value.id)
    return pressed, input_value


@gui(listen=())
def end(input_value=None, width=0.0, height=0.0):
    """The last pixel of the rows not declared: what the scroll view measures its content by."""
    imgui.dummy(width, height)


@gui(scroll=True)
def results(input_value: str = None, options=(), opened=(), words=(), width=0.0, height=0.0,
            scroll_offset=(0.0, 0.0), event=None):
    """The notes in `options`, picking one by ID. Only the rows in view are declared, so a list
    of thousands stays within a frame. Returns (changed, ID)."""
    event.scrolled()                # asked every run: a scroll runs the list to declare the rows it shows
    step = pitch()
    offset = min(scroll_offset[1], max(0.0, len(options) * step - height))
    changed, value = False, input_value
    for at in range(int(offset // step), min(len(options), int((offset + height) // step) + 2)):
        note = options[at]
        pressed, _ = row(note, selected=note.id == input_value, opened=note.id in opened, words=words, key=note.id,
                         left=0.0, top=at * step, width=width, height=step)
        if pressed:
            changed, value = True, note.id
    if options:
        end(name='end', left=0.0, top=len(options) * step - 1.0, width=1.0, height=1.0)
    return changed, value


@gui(height=None, listen=())
def tally(input_value: str, width=0.0):
    """A dim line of text."""
    line = imgui.get_text_line_height()
    imgui.dummy(width, line + GAP)
    imgui.get_window_draw_list().add_text(PAD, GAP * 0.5, look(SLATE).dim, input_value)


# --- the reader ---------------------------------------------------------------
@gui(height=None, listen=())
def paragraph(input_value: str, width=0.0):
    imgui.push_text_wrap_pos(max(1.0, width))
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()


@gui(height=None, listen=())
def heading(input_value: Note, width=0.0):
    with style(font_size=TITLE):
        paragraph(input_value.title, name='title')
    tally(f'{input_value.id}   {input_value.date}   {input_value.place}', name='meta')


@gui(scroll=True)
def page(input_value: Note, width=0.0):
    """One open note, scrolled on its own: each tab keeps where it was read to."""
    inner = max(1.0, width - 2 * PAGE)
    heading(input_value, name='heading', left=PAGE, top=PAGE, width=inner)
    imgui.dummy(0.0, PAGE * 0.5)
    imgui.set_cursor_pos_x(PAGE)
    paragraph(input_value.text, name='text', width=inner)
    imgui.dummy(0.0, PAGE)


@gui(no_save=('found',))
def library(input_value: str = None, opened=(), query='', *, found: Found, draw_state=None):
    """Search the notebook and pick a note by ID. The search is this pane's own. Returns (changed, ID)."""
    cleared, _ = draw_button('Clear', name='clear', width=None)
    imgui.same_line()
    # Clear comes first, so the field is handed the empty text in the run it is pressed.
    _, query = draw_str('' if cleared else query, name='search')
    draw_state.query = '' if cleared else query
    notes = found.of(draw_state.query)
    tally(f'{len(notes):,} of {len(NOTES):,}', name='count')
    # Keyed by the search, so a new search starts at the top of its list.
    return results(input_value, key=('results', draw_state.query), options=notes, opened=opened,
                   words=found.words)


@gui
def reader(input_value: str = None, options=(), cache=None):
    """Tabs for the open note IDs in `options`, the current note below. Close removes the current
    one from `options` in place and brings its right neighbour forward. Returns (changed, ID)."""
    if not options:
        return False, input_value
    closed, _ = draw_button('Close', name='close', width=None)
    imgui.same_line()
    changed, value = draw_tabs(input_value, name='tabs', options=options, label=caption)
    if closed and value in options:
        at = options.index(value)
        del options[at]
        value = options[min(at, len(options) - 1)] if options else None
        cache.invalidate(options)       # the list's other readers: the library marks open notes
        changed = True
    if value in BY_ID:
        page(BY_ID[value], key=value)
    return changed, value


@os_window(min_width=520, min_height=320)
def notebook_ranked(split: list, cache=None):
    with columns(('library', 'reader'), sizes=split or [340, 620], mins=(220, 260)) as panes:
        with panes.cell('library'):
            picked, id = library(Ranked.current, opened=Ranked.open)
            if picked:
                if id not in Ranked.open:
                    Ranked.open.append(id)
                    cache.invalidate(Ranked.open)
                Ranked.current = id
        with panes.cell('reader'):
            _, Ranked.current = reader(Ranked.current, options=Ranked.open)
        split[:] = panes.sizes()

