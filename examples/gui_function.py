"""`draw_function`, and views that build the parameters nobody passes them.

    .venv/bin/python examples/gui_function.py

What to look at:
- `app`: `draw_function(add)` shows the parameters of `add` and a button that calls it.
- `counter`: `count: int` has no default and `app` passes none, so its type builds the 0 it
  starts at. It is the view's state from then on, saved with the session.
- `shot`: `camera: Camera` needs arguments. Until its button has built one, the view shows
  `draw_function(Camera)` in its own place.
"""
from meltygui import gui, os_window, imgui
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_function

# Levers: sizes in logical pixels, colours.
PAD = 8.0
SPACE = 8.0                             # room above and below a line of text
LEAST = 180.0                           # the counter's width, unless its text needs more
FACE = (0.20, 0.24, 0.30)     # the counter
HOT = (0.28, 0.36, 0.48)      # the counter under the pointer
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)
NOTES = []                              # what `add` appends to


def add(title: str = 'Buy milk', times: int = 1):
    """Any function: its parameters are the form."""
    for _ in range(times):
        NOTES.append(title)


class Camera:
    """A type that cannot be built without arguments."""
    def __init__(self, zoom: float, name: str = 'main'):
        self.zoom = zoom
        self.name = name


@gui(listen=())
def notes(input_value: list, width=0.0, height=0.0):
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_text(0.0, SPACE * 0.5, DIM, f'{len(input_value)} notes: {", ".join(input_value[-4:])}')
    draw_list.pop_clip_rect()


@gui(cursor=mouse_cursor.HAND, width=None)
def counter(count: int, height=0.0, event=None):
    """Nobody passes `count`: `int()` built it, and a press writes the next one to the view's state."""
    pressed = event.left_mouse_down()
    face = HOT if event.is_hovered() else FACE
    if pressed:
        count += 1
    text = f'Pressed {count} times'
    width = max(LEAST, imgui.calc_text_size(text).x + 2.0 * PAD)
    imgui.dummy(width, height)          # the box is a draw list shape: this is what a wrapping width measures
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, face, 5.0)
    draw_list.add_text(PAD, (height - imgui.get_text_line_height()) * 0.5, TEXT, text)
    return pressed, count


@gui(listen=())
def shot(camera: Camera, width=0.0, height=0.0):
    """Runs once a `Camera` is there: passed by the caller, or built with the form in this view's place."""
    imgui.get_window_draw_list().add_text(0.0, 4.0, TEXT, f'Camera {camera.name} at zoom {camera.zoom:g}')


@os_window(name='Function', app_id='meltygui-function', width=420, height=360, min_width=300, min_height=240,
           use_cache=False)
def app(width=None, height=None, cache=None):
    wide = width - 2.0 * PAD
    tall = imgui.get_text_line_height() + SPACE     # a line of text, at the font in force
    top = PAD
    ran, _, form = draw_function(add, name='add', left=PAD, top=top, width=wide, return_extras=True)
    if ran:
        cache.invalidate(NOTES)         # changed in place, outside the view that shows it
    top += form.height + PAD            # the form wraps its parameters and button: its height is known after the call
    notes(NOTES, name='notes', left=PAD, top=top, width=wide, height=tall)
    top += tall + PAD
    counter(name='counter', left=PAD, top=top, height=tall)
    top += tall + PAD
    shot(name='shot', left=PAD, top=top, width=wide, height=height - top)
