"""A scrolling list that picks one value by its identity, however many share a title.

    _, Pick.id = draw_list(Pick.id, options=ids, label=title, search_text=Pick.query)

Each row shows its title and, dim at the right, the value it returns, so two equal titles are
told apart by their IDs. `search_text` keeps the rows whose title or ID holds it, ignoring case.
Rows are keyed by their value, so the selection and hover stay on the same record while the
search narrows. Only the rows in view, and SPARE more each way, are declared: the wheel wakes
the list to declare the next ones, so a search over 10,000 rows stays within a frame. Other
levers are the row height (`box_row`) and the colours of `look(SLATE)`.
"""
import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

SPARE = 8                       # rows declared above and below the view, ready for the wheel


@gui(cursor=mouse_cursor.HAND)
def item(input_value: str, tag='', selected=False, width=0.0, height=0.0, event=None):
    """One row of draw_list: the title, and its ID right aligned. Returns (pressed, title)."""
    pressed = event.left_mouse_down()
    imgui.dummy(width, height)
    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    if selected or event.is_hovered():
        ink.add_rect_filled(0.0, 0.0, width, height, colors.select if selected else colors.on, ROUND)
    size = imgui.core._box_text(tag).x if tag else 0.0
    middle = (height - imgui.core._box_text(input_value).y) * 0.5
    ink.push_clip_rect(0.0, 0.0, max(PAD, width - size - 2 * PAD), height, True)
    ink.add_text(PAD, middle, colors.caret, input_value)
    ink.pop_clip_rect()
    if tag:
        ink.add_text(width - size - PAD, middle, colors.dim, tag)
    return pressed, input_value


@gui(listen=())
def end(input_value=None, width=0.0, height=0.0):
    """The last pixel of the rows that are not declared: what the scroll view measures its content by."""
    imgui.dummy(width, height)


class Matches(DictConversion):
    """The rows of the options, and those the search keeps, worked out again only when they change."""
    def __init__(self):
        super().__init__()
        self.options = self.label = self.search = None
        self.rows = self.shown = ()

    def of(self, options, label, search):
        if options is not self.options or label is not self.label:
            self.options, self.label, self.search, seen, self.rows = options, label, None, {}, []
            for text, choice in entries(options, label):
                tag = str(choice)
                tag = '' if tag == text else tag
                key = choice if type(choice) in (str, int) else text
                seen[key] = count = seen.get(key, 0) + 1
                self.rows.append((text, tag, choice, (key, count), f'{text}\n{tag}'.casefold()))
        if search != self.search:
            self.search, needle = search, search.casefold()
            self.shown = [row for row in self.rows if needle in row[4]] if needle else self.rows
        return self.shown


@gui(scroll=True, no_save=('matches',))
def draw_list(input_value: object = None, options=(), label=str, search_text='', matches: Matches = None,
              width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    """Pick one value from a sequence or a {caption: value} mapping. Returns (changed, value).
    Use label= to title sequence items. Rows whose title or ID holds `search_text` are shown.
    A value missing from the options selects nothing and stays until a press."""
    event.scrolled()                # asked every run: a scroll runs the list to declare the rows it shows
    shown = matches.of(options, label, search_text)
    step = box_row()
    offset = min(scroll_offset[1], max(0.0, len(shown) * step - height))
    first = max(0, int(offset // step) - SPARE)
    changed, value = False, input_value
    for at in range(first, min(len(shown), int((offset + height) // step) + 1 + SPARE)):
        text, tag, choice, key, _ = shown[at]
        pressed, _ = item(text, tag=tag, selected=choice == input_value, key=key,
                          left=0.0, top=at * step, width=width, height=step)
        if pressed and choice != input_value:
            changed, value = True, choice
    if shown:
        end(name='end', left=0.0, top=len(shown) * step - 1.0, width=1.0, height=1.0)
    return changed, value
