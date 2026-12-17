"""The built in value views of `draw_any` (core/rendering/gui_any.py): one `@gui` view per plain type.

    changed, value = draw_float(value, name='gain', width=160)

- `draw_bool`: a chip; a press flips it.
- `draw_int`, `draw_float`: drag sideways to change the number, click to type one. Enter takes what was
  typed, Escape drops it, so does leaving the field with something that is no number. `min_value` and
  `max_value` bound it (a drag held past a bound turns back the moment the pointer does), `speed` is
  what one pixel of drag adds.
- `draw_int_slider`, `draw_float_slider`: a track from `min_value` to `max_value`; a press puts the
  value under the pointer and a drag follows it, a double click types one.
- `draw_str`: click to type; every keystroke is returned, Escape brings back the text it started with.
- `draw_none` and `draw_value` (whatever has no view of its own): read only.
- An enum's view is its own file (enum_view.py), a colour's too (color_picker_view.py).

Each view fills the box it is given (`width`, `height`) and asks its `event` for its own input
(core/input/event.py), so a value nobody touches is drawn once and never runs again. An edit
returns a value of the input's own type.

The pointer is a view's only where it has a gesture of its own (`event.reach`): the chip of a
boolean, the field of a number or a text that can be edited. Everywhere else, and over every value
that is read only, a left drag moves the window the value is in (docs/WINDOW_COLLISION_COLUMNS.md,
"Gestures").

To add a view for another type, write it and put `@is_default_for(type)` above `@gui`. A view's
colours are `look(tint)`: the `Tint` palette of the legacy value views, made from the view's own
tint (the constants below). The sizes are the levers below. Typing is a single line session of the
editor (`Field`), made when a field is first clicked.

A value view is as high as its text (`row()`: the line of the font in force and `LEAD` around it)
unless its caller gives a height, so it follows a font rule (`style(font_size=...)`). A view that lays
value views out in rows measures them with `row()` in its body; `ROW` is that height at the UI
font, for code with no frame to measure in.
"""
import math
import reprlib
import threading
from collections import namedtuple

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.core_decoration import Core
from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.runtime.toggles import Tint

LEAD = 2.                        # space above and below the text of a value view that is as high as its text
ROW = 22.                        # what `row()` is at the UI font (18): a body asks `row()`, which follows the font
PAD = 6.                         # space left and right of the text in a field
ROUND = 4.                       # corner radius of a field
RING = 1.5                       # width of a field's outline
NOTCH = 4.                       # pixels of a sideways drag per step of a number
FINE = .01                       # a float's step, as a share of the value the drag started at (at least of 1)
DIGITS = '.6g'                   # how a float is shown while it is not being typed
SHOWN = 240                      # characters of a text that are drawn while it is not being typed
LONG = 4096                      # a text longer than this is read only
NONE = (.164, .389, .197, .8)                  # the word None
# The tint each view's colours are made from: those of the legacy views, and a slate for text and the rest.
BOOL = (0., .527, .817)
INT = (0., .45, .85)
FLOAT = (0., .62, .72)
SLATE = (.22, .34, .45)
Look = namedtuple('Look', 'field on outline text dim select caret')
LOOKS = {}                       # (tint, the code of `look`) -> its table
WARM = []                        # the thread that loads the editor's session code, once started
REPR = reprlib.Repr()
REPR.maxstring = REPR.maxother = 80


def row(inside=0):
    """Height of a value view at the font in force: its line, on whole pixels, and LEAD above
    and below. What a body lays its rows out with. `inside=1` is the height of a value view
    called here, which is drawn with its own font: a style can make that another than the one
    in force here (`style(font_size=lambda parent: parent + 2)`, each view larger than the view
    around it); 2 is a view called in that one. Where there is no font to measure (a module's
    top level, before the first frame) it is ROW."""
    if imgui.get_current_context() is None:
        return ROW
    line = imgui.style_font_inside(inside) if inside else imgui.get_text_line_height()
    if line <= 0.:
        return ROW
    return -(-line // 1.) + 2. * LEAD


def box_row(fills=1):
    """A control keeps its normal row and grows for the text on its background."""
    if imgui.get_current_context() is None:
        return ROW
    return max(row(), -(-imgui.core._box_text('', fills).y // 1.) + 2 * LEAD)


def high(height, canvas, fills=1):
    """The height a value view draws in: the one its caller gave, or `row()` when it wraps (the
    default), which is then what the view measures."""
    if canvas.height is not None:
        return height
    height = min(height, box_row(fills))
    imgui.dummy(0., height)             # the box is a draw list shape: this is what a wrapping height measures
    return height


def look(tint):
    """The colour table of a view tinted `tint`. To restyle the views, change a row. A table is kept
    per tint and per version of this function, so an edit here shows at once; one to a `Tint`
    formula shows after `LOOKS.clear()`."""
    key = (tint, look.__code__)
    table = LOOKS.get(key)
    if table is None:
        # The field-only push: `Tint` reads the style manager's tint, no ImGui style is touched.
        manager = Core.melty.style_manager
        held = manager.push_tint_fields(*tint)
        try:
            table = LOOKS[key] = Look(
                field=(*Tint.checkbox_bg(), 1.),               # a field's fill
                on=(*Tint.checkbox_bg_selected(), 1.),         # the fill of a True chip
                outline=(*Tint.checkbox_outline(), 1.),
                text=(*Tint.checkbox_text_true(), 1.),         # a value, a key
                dim=(*Tint.checkbox_text(), .45),              # False, and what is read only
                select=(*Tint.text_selection(), .4),
                caret=(*Tint.cursor_tint(), 1.))
        finally:
            manager.pop_tint_fields(held)
    return table


def box(draw_list, table, width, height, fill=None):
    """A field's box, which every editable value starts with. Returns the y its text goes at."""
    draw_list.add_rect_filled(0., 0., width, height, fill or table.field, ROUND)
    draw_list.add_rect(.5, .5, width - .5, height - .5, table.outline, ROUND, 0, RING)
    return max(0., (height - imgui.core._box_text().y) * .5)


# --- typing ------------------------------------------------------------------
def warm():
    """Load the editor's session code off the render thread, once: the first click into a field
    should not wait for the import."""
    if not WARM:
        WARM.append(threading.Thread(target=lambda: __import__('meltygui.editor.editor'), name='field-warm', daemon=True))
        WARM[0].start()


class Field:
    """A value being typed: a single line session of the editor (editor/editor.py) and how it is
    drawn inside a value view. `node` is the view it was made in (`cache.current`): a view that went
    out of sight and came back is another node and starts without it. `first` is the text it started
    with, `gave` the text its view last returned, `shift` the pixels the text is scrolled left to
    keep the caret in the box."""
    __slots__ = ('session', 'desk', 'node', 'first', 'gave', 'shift')

    def __init__(self, text, node, whole=True):
        from meltygui.editor import keys
        from meltygui.editor.editor import Editor
        self.node = node
        self.session = Editor(text, None, False)
        self.session.doc.record = None                  # what is typed here is no undo step of the editor's
        self.desk = keys.Desk(True, True, None, imgui.set_clipboard_text, imgui.get_clipboard_text)
        self.first = self.gave = text
        self.shift = 0.
        if whole:
            self.session.doc.select(len(text), 0)       # all of it selected: typing replaces it

    text = property(lambda self: self.session.doc.text)

    def load(self, text):
        """The caller passed another text than the one typed: show that one."""
        doc = self.session.doc
        doc.replace(0, doc.size, text)
        self.gave = text

    def index(self, x):
        """The caret position nearest to `x` pixels into the text."""
        text = self.text
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            if imgui.core._box_text(text[:middle]).x <= x:
                low = middle
            else:
                high = middle - 1
        if low < len(text):
            before, after = imgui.core._box_text(text[:low]).x, imgui.core._box_text(text[:low + 1]).x
            low += x - before > after - x
        return low

    def pointer(self, event):
        """A left press or drag at `event.x` of the view: the caret goes there (two presses take the
        word, three everything), a drag selects."""
        from meltygui.editor import edit
        doc = self.session.doc
        if event.left_mouse_down():
            index = self.index(event.x - PAD + self.shift)
            if event.clicks == 2:
                edit.select_word(doc, index)
            elif event.clicks == 3:
                edit.select_all(doc)
            else:
                edit.move(doc, index, select=event.shift)
        if event.left_mouse_drag():
            index = self.index(event.x - PAD + self.shift)
            doc.select(index, doc.anchor)

    def typed(self, pressed, text):
        """Run the key presses (`event.keys()`) and the typed text (`event.text()`) of one run.
        Returns 'take' for Enter, 'drop' for Escape, else None."""
        from meltygui.editor import keys
        doc = self.session.doc
        pending = text
        for key, mods in pressed:
            if keys.printable(key, mods):
                # The character itself arrives as text; keep both in press order.
                if pending:
                    doc.replace(*doc.selection, pending[0])
                    pending = pending[1:]
            elif key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
                return 'take'
            elif key == glfw.KEY_ESCAPE:
                return 'drop'
            else:
                keys.press(self.session, self.desk, key, mods)
        if pending:
            doc.replace(*doc.selection, pending.split('\n')[0])
        return None

    def paint(self, draw_list, table, width, height, y):
        """The text, its selection and the caret, scrolled so that the caret is in the box."""
        doc = self.session.doc
        text, (low, high) = self.text, doc.selection
        across = lambda index: imgui.core._box_text(text[:index]).x
        caret, room = across(doc.caret), width - 2 * PAD
        self.shift = max(min(self.shift, caret), caret - room, 0.)
        left = PAD - self.shift
        draw_list.push_clip_rect(PAD - 1., 0., width - PAD + 2., height, True)
        if low < high:
            draw_list.add_rect_filled(left + across(low), 2., left + across(high), height - 2., table.select, 2.)
        draw_list.add_text(left, y, table.text, text)
        draw_list.add_rect_filled(left + caret, 3., left + caret + 1.5, height - 3., table.caret)
        draw_list.pop_clip_rect()


# --- views -------------------------------------------------------------------
@is_default_for(type(None))
@gui(listen=(), height=None)
def draw_none(input_value: type(None) = None, height=0., canvas=None):
    height = high(height, canvas, 0)
    imgui.get_window_draw_list().add_text(PAD, (height - imgui.core._box_text('', 0).y) * .5, NONE, 'None')


@is_default_for(object)
@gui(listen=(), height=None)
def draw_value(input_value: object = None, width=0., height=0., canvas=None):
    """A value without a view of its own: a bounded `repr`, read only."""
    height = high(height, canvas, 0)
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0., 0., width, height, True)
    draw_list.add_text(PAD, (height - imgui.core._box_text('', 0).y) * .5, look(SLATE).dim, REPR.repr(input_value))
    draw_list.pop_clip_rect()


@is_default_for(bool)
@gui(cursor=mouse_cursor.HAND, height=None)
def draw_bool(input_value: bool, editable=True, width=0.0, height=0.0, canvas=None, event=None):
    """A chip as wide as its label; a press on it flips the value."""
    height = high(height, canvas)
    table = look(BOOL)
    draw_list = imgui.get_window_draw_list()
    on = f" True"
    off = f" False"
    # Lever: the chip's width. Both labels are measured so that a flip does not move its edge.
    wide = min(max(imgui.core._box_text(on).x, imgui.core._box_text(off).x) + 2.0 * PAD, width)
    # The chip is the view's, the rest of the box the window's; a chip that cannot be edited takes nothing.
    event.reach(0.0, 0.0, wide if editable else 0.0, height)
    flipped = editable and event.left_mouse_down()
    value = input_value
    if flipped:
        value = not value
    y = box(draw_list, table, wide, height, table.on if value else table.field)
    draw_list.add_text(PAD, y, table.text if value else table.dim, on if value else off)
    return flipped, value


def clamp(value, low, high):
    """`value` held inside `low` and `high`; a bound that is None does not hold."""
    if high is not None and value > high:
        value = high
    if low is not None and value < low:
        value = low
    return value


def places(step):
    """Decimals that show a multiple of `step` without float noise (0.01 -> 3)."""
    step = abs(step)
    return max(0, math.ceil(-math.log10(step)) + 1) if 0. < step < 1. else 0


def number(value, tint, shown, moved, low, high, editable, width, height, cache, draw_state, field, start, event):
    """The body `draw_int` and `draw_float` share: returns the value after this run's input, of the
    type it came in. `shown(value)` is its text, `moved(base, pixels)` the value a drag of `pixels`
    makes of `base`. `field` is the typing session, `start` a held press: (the value it counts from,
    the `total_dx` it counts from). A drag past `low` or `high` moves `start` to the bound and to the
    pointer, so turning back moves the value at once."""
    kind = type(value)
    was = field
    began = start
    node = cache.current
    if field is not None and field.node != node:
        field = None

    def take():
        """The number typed, or the value as it was."""
        try:
            return kind(clamp(kind(field.text.strip()), low, high))
        except ValueError:
            return value

    # Input. The keys are asked for on every run: the press that opens the field gives this view
    # the keyboard only if it had asked before.
    pressed = event.keys()
    text = event.text()
    event.reach(0.0, 0.0, width if editable else 0.0, height)
    if event.focus_lost() and field is not None:
        value = take()
        field = None
    if editable and field is not None:
        field.pointer(event)
    elif editable:
        if event.left_mouse_down():
            start = (value, 0.)
        if event.left_mouse_drag() and start is not None:
            base, at = start
            free = moved(base, event.total_dx - at)
            value = kind(clamp(free, low, high))
            if value != free:
                start = (value, event.total_dx)     # held at the bound: count again from here
        if event.left_mouse_clicked():
            field = Field(repr(value), node)    # a click: type the number
        if event.left_mouse_up():
            start = None
    if field is not None and (pressed or text):
        done = field.typed(pressed, text)
        if done == 'take':
            value = take()
        if done is not None:
            field = None
    if field is not was:
        draw_state.field = field
    if start is not began:
        draw_state.start = start
    table = look(tint)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if field is not None:
        field.paint(draw_list, table, width, height, y)
    else:
        draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
        draw_list.add_text(PAD, y, table.text, shown(value))
        draw_list.pop_clip_rect()
    return value


@is_default_for(int)
@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field', 'start'), height=None)
def draw_int(input_value: int, editable=True, min_value=None, max_value=None, speed=None, field=None, start=None,
             width=0.0, height=0.0, canvas=None, draw_state=None, cache=None, event=None):
    """A whole number: drag sideways to change it (one per NOTCH pixels, or `speed` per pixel), click
    to type it."""
    warm()
    height = high(height, canvas)
    rate = 1. / NOTCH if speed is None else speed
    value = number(input_value, INT, str, lambda base, pixels: base + int(pixels * rate), min_value, max_value,
                   editable, width, height, cache, draw_state, field, start, event)
    return value != input_value, value


@is_default_for(float)
@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field', 'start'), height=None)
def draw_float(input_value: float, editable=True, min_value=None, max_value=None, speed=None, field=None,
               start=None, width=0.0, height=0.0, canvas=None, draw_state=None, cache=None, event=None):
    """A number: drag sideways to change it by hundredths of what it was (or `speed` per pixel),
    click to type it."""
    warm()
    height = high(height, canvas)
    if speed is None:
        moved = lambda base, pixels: base + int(pixels / NOTCH) * max(abs(base), 1.) * FINE
    else:
        digits = places(speed)
        moved = lambda base, pixels: round(base + pixels * speed, digits)
    value = number(input_value, FLOAT, lambda value: format(value, DIGITS), moved, min_value, max_value,
                   editable, width, height, cache, draw_state, field, start, event)
    return value != input_value, value


def slider(value, tint, shown, low, high, editable, width, height, cache, draw_state, field, event):
    """The body `draw_int_slider` and `draw_float_slider` share: a track from `low` to `high`. A press
    puts the value under the pointer and a drag follows it (past an end it holds there, and turns
    back with the pointer); a double click types a value. Returns the value of the type it came in."""
    kind = type(value)
    was = field
    node = cache.current
    if field is not None and field.node != node:
        field = None
    low, high = min(low, high), max(low, high)
    span = high - low
    room = max(width - 2. * PAD, 1.)            # the track's pixels: PAD at each end reaches a bound

    def at(x):
        """The value under `x` pixels into the view."""
        free = low + clamp((x - PAD) / room, 0., 1.) * span
        return kind(round(free)) if isinstance(value, int) else kind(round(free, places(span / room)))

    def take():
        try:
            return kind(clamp(kind(field.text.strip()), low, high))
        except ValueError:
            return value

    pressed = event.keys()
    text = event.text()
    event.reach(0.0, 0.0, width if editable else 0.0, height)
    if event.focus_lost() and field is not None:
        value = take()
        field = None
    if editable and field is not None:
        field.pointer(event)
    elif editable:
        if event.left_mouse_double_clicked():
            field = Field(repr(value), node)    # a double click: type the number
        elif event.left_mouse_down() or event.left_mouse_drag():
            value = at(event.x)
    if field is not None and (pressed or text):
        done = field.typed(pressed, text)
        if done == 'take':
            value = take()
        if done is not None:
            field = None
    if field is not was:
        draw_state.field = field
    table = look(tint)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if field is not None:
        field.paint(draw_list, table, width, height, y)
        return value
    # Lever: the filled part of the track and its grab.
    grab = PAD + clamp((value - low) / span if span else 0., 0., 1.) * room
    draw_list.add_rect_filled(0., 0., grab, height, table.select, ROUND)
    draw_list.add_rect_filled(grab - 1., 2., grab + 1., height - 2., table.caret, 1.)
    label = shown(value)
    x = max(PAD, (width - imgui.core._box_text(label).x) * .5)
    draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
    draw_list.add_text(x, y, table.text, label)
    draw_list.pop_clip_rect()
    return value


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field',), height=None)
def draw_int_slider(input_value: int, min_value=0, max_value=100, editable=True, field=None, width=0.0, height=0.0,
                    canvas=None, draw_state=None, cache=None, event=None):
    """A whole number on a track from `min_value` to `max_value`: press or drag to set it, double
    click to type it."""
    warm()
    height = high(height, canvas)
    value = slider(input_value, INT, str, min_value, max_value, editable, width, height, cache, draw_state, field,
                   event)
    return value != input_value, value


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field',), height=None)
def draw_float_slider(input_value: float, min_value=0.0, max_value=1.0, editable=True, field=None, width=0.0,
                      height=0.0, canvas=None, draw_state=None, cache=None, event=None):
    """A number on a track from `min_value` to `max_value`: press or drag to set it, double click to
    type it."""
    warm()
    height = high(height, canvas)
    value = slider(input_value, FLOAT, lambda value: format(value, DIGITS), min_value, max_value, editable, width,
                   height, cache, draw_state, field, event)
    return value != input_value, value


@is_default_for(str)
@gui(cursor=mouse_cursor.TEXT, no_save=('field',), height=None)
def draw_str(input_value: str, editable=True, field=None, width=0.0, height=0.0, canvas=None, draw_state=None,
             cache=None, event=None):
    """A line of text: click to type. A text of several lines, or a very long one, is shown read only."""
    warm()
    height = high(height, canvas)
    value = input_value
    was = field
    lines = value.count('\n') + 1 if len(value) <= LONG else 0
    typing = editable and lines == 1
    if field is not None and field.node != cache.current:
        field = None
    elif field is not None and value != field.gave:
        field.load(value)
    # Input. The keys are asked for on every run: the press that opens the field gives this view
    # the keyboard only if it had asked before.
    pressed = event.keys()
    text = event.text()
    event.reach(0.0, 0.0, width if typing else 0.0, height)
    if event.focus_lost():
        field = None
    if typing:
        if field is None and event.left_mouse_down():
            field = Field(value, cache.current, whole=False)
        if field is not None:
            field.pointer(event)
    if field is not None and (pressed or text):
        done = field.typed(pressed, text)
        # (Escape brings the text back that the field started with.)
        value = type(input_value)(field.first if done == 'drop' else field.text)
        field.gave = value
        if done is not None:
            field = None
    if field is not was:
        draw_state.field = field
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if field is not None:
        field.paint(draw_list, table, width, height, y)
    else:
        first = value[:SHOWN].split(chr(10))[0]
        if lines == 1:
            shown = value[:SHOWN]
        elif lines:
            shown = f'{first}   ({lines} lines)'
        else:
            shown = f'{first}   ({len(value)} characters)'
        draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
        draw_list.add_text(PAD, y, table.text if lines == 1 else table.dim, shown)
        draw_list.pop_clip_rect()
    return value != input_value, value
