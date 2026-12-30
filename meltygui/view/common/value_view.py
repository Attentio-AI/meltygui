"""The built in value views of `draw_any` (core/rendering/gui_any.py): one `@gui` view per plain type.

    changed, value = draw_float(value, name='gain', width=160)

- `draw_bool`: a chip; a press flips it.
- `draw_int`, `draw_float`: drag sideways to change the number, click to type one. Enter takes what was
  typed, Escape drops it, so does leaving the field with something that is no number.
- `draw_str`: click to type; every keystroke is returned, Escape brings back the text it started with.
- `draw_none` and `draw_value` (whatever has no view of its own): read only.
- An enum's view is its own file (enum_view.py), a colour's (color_picker_view.py) and a
  class's (class_view.py) too.

Each view fills its box and subscribes to input through `event` (core/input/event.py).
Idle views reuse their drawing. Input, changes to values or layout, and other invalidations
can wake a view. An edit returns a value of the input's own type.

The pointer is a view's only where it has a gesture of its own (`event.reach`): the chip of a
boolean, the field of a number or a text that can be edited. Everywhere else, and over every value
that is read only, a left drag moves the window the value is in (docs/WINDOW_COLLISION_COLUMNS.md,
"Gestures").

To add a view for another type, put `@is_default_for(type)` above `@gui`.
Keep colours in the drawing function. Typing uses a single line editor session
(`Field`), made when a field is first clicked.

A value view is as high as its text (`row()`: the line of the font in force and `LEAD` around it)
unless its caller gives a height, so it follows a font rule (`style(font_size=...)`). A view that lays
value views out in rows measures them with `row()` in its body; `ROW` is that height at the UI
font, for code with no frame to measure in.
"""
import reprlib
import threading

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui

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


def box(draw_list, width, height, fill=None, outline=None):
    """Draw a field and return the top of its text."""
    if fill is None:
        fill = (.013396, .022372, .0306, 1.)
    if outline is None:
        outline = (-.000348, -.000636, -.0009, 1.)
    draw_list.add_rect_filled(0., 0., width, height, fill, ROUND)
    draw_list.add_rect(.5, .5, width - .5, height - .5, outline, ROUND, 0, RING)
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

    def paint(self, draw_list, width, height, y, ink, selection, cursor):
        """The text, its selection and the caret, scrolled so that the caret is in the box."""
        doc = self.session.doc
        text, (low, high) = self.text, doc.selection
        across = lambda index: imgui.core._box_text(text[:index]).x
        caret, room = across(doc.caret), width - 2 * PAD
        self.shift = max(min(self.shift, caret), caret - room, 0.)
        left = PAD - self.shift
        draw_list.push_clip_rect(PAD - 1., 0., width - PAD + 2., height, True)
        if low < high:
            draw_list.add_rect_filled(left + across(low), 2., left + across(high), height - 2., selection, 2.)
        draw_list.add_text(left, y, ink, text)
        draw_list.add_rect_filled(left + caret, 3., left + caret + 1.5, height - 3., cursor)
        draw_list.pop_clip_rect()


# --- views -------------------------------------------------------------------
@is_default_for(type(None))
@gui(listen=(), height=None)
def draw_none(input_value: type(None) = None, height=0., canvas=None):
    height = high(height, canvas, 0)
    ink = (.164, .389, .197, .8)
    imgui.get_window_draw_list().add_text(PAD, (height - imgui.core._box_text('', 0).y) * .5, ink, 'None')


@is_default_for(object)
@gui(listen=(), height=None)
def draw_value(input_value: object = None, width=0., height=0., canvas=None):
    """A value without a view of its own: a bounded `repr`, read only."""
    height = high(height, canvas, 0)
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0., 0., width, height, True)
    dim = (.270788, .368516, .4581, .45)
    draw_list.add_text(PAD, (height - imgui.core._box_text('', 0).y) * .5, dim, REPR.repr(input_value))
    draw_list.pop_clip_rect()


@is_default_for(bool)
@gui(cursor=mouse_cursor.HAND, height=None)
def draw_bool(input_value: bool, editable=True, width=0.0, height=0.0, canvas=None, event=None):
    """A chip as wide as its label; a press on it flips the value."""
    height = high(height, canvas)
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
    fill = (.0088236, .060048, .088236, 1.) if value else (0., .035836, .055556, 1.)
    ink = (0., 1.119875, 1.736125, 1.) if value else (.1663412, .59553, .831706, .45)
    y = box(draw_list, wide, height, fill, (0., -.001054, -.001634, 1.))
    draw_list.add_text(PAD, y, ink, on if value else off)
    return flipped, value


def number(value, integer, editable, width, height, cache, draw_state, field, start, event):
    """Drag or type a number, preserving its Python type."""
    kind = type(value)
    was = field
    began = start
    node = cache.current
    if field is not None and field.node != node:
        field = None

    def take():
        """The number typed, or the value as it was."""
        try:
            return kind(field.text.strip())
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
            start = value
        if event.left_mouse_drag() and start is not None:
            step = 1 if integer else max(abs(start), 1.) * FINE
            value = kind(start + int(event.total_dx / NOTCH) * step)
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
    if integer:
        fill = (0., .0306, .0578, 1.)
        outline = (0., -.0009, -.0017, 1.)
        ink = (0., .95625, 1.80625, 1.)
        selection = (0., .31764706, .6, .4)
        cursor = (.1034943, 1.3532532, 2.46415, 1.)
    else:
        fill = (0.0572160848233391, 0.0663934906159106, 0.0678718185997985, 0.44)
        outline = (0., -.00124, -.00144, 1.)
        ink = (0., 1.3175, 1.53, 1.)
        selection = (0., .51666667, .6, .4)
        cursor = (.08766576, 1.8095558, 2.08728, 1.)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, width, height, fill, outline)
    if field is not None:
        field.paint(draw_list, width, height, y, ink, selection, cursor)
    else:
        draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
        draw_list.add_text(PAD, y, ink, str(value) if integer else format(value, DIGITS))
        draw_list.pop_clip_rect()
    return value


@is_default_for(int)
@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field', 'start'), height=None)
def draw_int(input_value: int, editable=True, field=None, start=None, width=0.0, height=0.0, canvas=None,
             draw_state=None, cache=None, event=None):
    """A whole number: drag sideways to change it, click to type it."""
    warm()
    height = high(height, canvas)
    value = number(input_value, True, editable, width, height, cache, draw_state, field, start, event)
    return value != input_value, value


@is_default_for(float)
@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('field', 'start'), height=None)
def draw_float(input_value: float, editable=True, field=None, start=None, width=0.0, height=0.0, canvas=None,
               draw_state=None, cache=None, event=None):
    """A number: drag sideways to change it by hundredths of what it was, click to type it."""
    warm()
    height = high(height, canvas)
    value = number(input_value, False, editable, width, height, cache, draw_state, field, start, event)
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
    ink = (0.561530523291071, 0.610978413053554, 0.663697136248947, 1.)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, width, height)
    if field is not None:
        selection = (.19734667, .40742667, .6, .4)
        cursor = (.66578434, .99905338, 1.30455, 1.)
        field.paint(draw_list, width, height, y, ink, selection, cursor)
    else:
        first = value[:SHOWN].split(chr(10))[0]
        if lines == 1:
            shown = value[:SHOWN]
        elif lines:
            shown = f'{first}   ({lines} lines)'
        else:
            shown = f'{first}   ({len(value)} characters)'
        draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
        if lines != 1:
            ink = (.270788, .368516, .4581, .45)
        draw_list.add_text(PAD, y, ink, shown)
        draw_list.pop_clip_rect()
    return value != input_value, value
