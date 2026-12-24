"""Show one traceback frame in the regular editor and value inspector."""
import os
import re
from pathlib import Path

from meltygui import Source, columns, context_menu, gui, imgui, rows
from meltygui.editor.marks import Mark, Marks
from meltygui.model.error_model import Frame
from meltygui.rust import draw_any, draw_button, draw_dropdown, draw_editor
from meltygui.state.editor_state import EditorState


class Inspection:
    def __init__(self):
        self.location = self.source = self.marks = self.caret = None
        self.choices = {}
        self.start = 0

    def visit(self, frame):
        site = frame.path, frame.line, frame.column, frame.end_column
        if site == self.location:
            return
        self.location = site
        self.editor = EditorState()
        self.source = Source(Path(frame.path)).file if os.path.isfile(frame.path) else None
        self.marks = self.caret = None

    def open(self, frame):
        from meltygui.view.common.editor_view import session

        source = self.source
        source.ready()
        if not source.loaded or self.marks is not None:
            return
        ed = session(self.editor, source, 'python', False, None, source.path)
        line = min(frame.line, ed.doc.lines) - 1
        text = ed.doc.line(line).encode()
        start = len(text[:frame.column].decode(errors='ignore'))
        stop = len(text[:frame.end_column].decode(errors='ignore'))
        self.marks = {'failure': Marks([(line, Mark('under', start, stop))])}
        self.start = start
        ed.handle.jump(frame.line, column=start, flash=False)

    def symbol(self, frame):
        ed = self.editor.editor
        if ed is None or ed.standin or self.caret == ed.doc.caret:
            return
        self.caret = ed.doc.caret
        line, column = ed.doc.place(self.caret)
        for word in re.finditer(r'\w+', ed.doc.line(line)):
            if word.start() <= column <= word.end() and word.group() in frame.locals:
                return word.group()


def _external(input_value):
    from meltygui.editor.lookup import external

    if input_value is not None and os.path.isfile(input_value.path):
        external(input_value.path, input_value.line)


@context_menu({'Open in external editor': _external})
@gui(no_save=('inspection',))
def draw_frame(input_value: Frame | None, inspection: Inspection, variable='', draw_state=None, width=0., cache=None):
    """Edit the source at a traceback frame and inspect a read-only snapshot of its locals."""
    if input_value is None:
        return
    frame = input_value
    inspection.visit(frame)
    if inspection.source is not None:
        inspection.open(frame)
    location = f'{os.path.basename(frame.path)}:{frame.line}'
    pressed, _ = draw_button(location, width=min(width * .46, imgui.calc_text_size(location).x + 24))
    if pressed and inspection.editor.pane:
        inspection.editor.pane.jump(frame.line, column=inspection.start)
    imgui.same_line()
    pin, _ = draw_button('Pin', name='pin', width=None)
    imgui.same_line()
    choices = {'All locals': '', **{name: name for name in frame.locals}}
    if choices != inspection.choices:
        inspection.choices = choices
    if variable not in frame.locals:
        variable = ''
    changed, variable = draw_dropdown(variable, choices=inspection.choices)
    if changed:
        draw_state.variable = variable
    if pin and frame.locals:
        from meltygui.model.error_pin import Pin

        window = cache.geometry.portal(cache.current)
        owner = cache.graph.parent(window) if window else 0
        key = owner, frame.path, frame.line, variable
        if key not in cache.error_pins:
            cache.error_pins[key] = Pin(frame, variable, owner)
    picked, symbol = _contents(variable, frame=frame, inspection=inspection)
    if picked:
        draw_state.variable = symbol


@gui
def _contents(input_value: str, frame=None, inspection=None, cache=None):
    variable = input_value
    code, variables = rows(1, 1, mins=(48, 44))
    with code:
        if inspection.source is None:
            imgui.text('Source unavailable')
        else:
            _, _, handle = draw_editor(inspection.source, state=inspection.editor, marks=inspection.marks,
                                       fold_defaults=False, return_extras=True)
            cache.watch(handle)
    with variables:
        if frame.locals:
            draw_any({variable: frame.locals[variable]} if variable else frame.locals, expand=2 if variable else 1,
                     editable=False)
        else:
            imgui.text('No local variables')
    symbol = inspection.symbol(frame)
    if symbol and symbol != variable:
        return True, symbol


@gui(tint=(.04, .05, .07, 1.))
def _pinned(input_value, after=None):
    pin = input_value
    remove, _ = draw_button('Unpin', width=None)
    imgui.same_line()
    imgui.text(pin.label)
    _values(pin.before, after=after)
    return remove, pin


@gui
def _values(input_value: dict, after=None):
    if after is None:
        _sample(input_value, name='At failure')
        return
    for pane, name, values in zip(columns(2), ('At failure', 'On return'), (input_value, after)):
        with pane:
            _sample(values, name=name, key=name)


@gui
def _sample(input_value: dict, name=''):
    imgui.text(name)
    draw_any(input_value, expand=2, editable=False)


def pins(cache):
    # The surface owns these windows so recovery can retire the failed view.
    width, height = imgui.get_io().display_size
    for i, (key, pin) in enumerate(tuple(cache.error_pins.items())):
        size = min(596., width), min(260., max(1., height - cache.origin[1]))
        initial = {'left': max(0., width - size[0] - 12.), 'top': 14. + i * 32., 'width': size[0], 'height': size[1]}
        remove, _ = _pinned(pin, after=pin.after, key=key, melty_window=True, initial=initial, content_offset=(0., 0.))
        if remove:
            cache.error_pins.pop(key).close()
            if cache.request_frame:
                cache.request_frame()
