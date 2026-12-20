"""The documents example with a position rail: see where you are in a long note, press or drag
the rail on the right to jump anywhere in it.

    .venv/bin/python examples/documents_rail.py

An idea tried beside draw_documents (examples/documents.py stays as it was): the reader here draws
a thumb over its own right edge. RAIL is its width, THUMB the smallest thumb.
"""
import meltygui_imgui as imgui

from meltygui import gui, os_window, save
from meltygui.rust import draw_tabs
from meltygui.view.common.documents_view import PAD, Pages

RAIL = 16.0
EDGE = 6.0          # the window's resize border (Toggles.resize_border): the thumb stays left of it
THUMB = 24.0
TRACK = (1.0, 1.0, 1.0, 0.04)
GRIP = (1.0, 1.0, 1.0, 0.22)
HOT = (1.0, 1.0, 1.0, 0.40)

LOREM = ('Gradients flow backwards through the graph, one vector-Jacobian product per node. '
         'A tensor of shape (batch, channel, depth, height, width) changes with respect to each input '
         'along every axis at once, and the question is which slice to look at. ')

NOTES = {
    'plan': ('Plan', 'Read the derivative of the volume with respect to the camera.\n\n'
                     'Then compare two steps of the optimizer side by side.'),
    'log': ('Training log', '\n\n'.join(f'Step {i}: loss {1 / (i + 1):.5f}. ' + LOREM * (1 + i % 3)
                                        for i in range(2000))),
    'empty': ('Empty note', ''),
}


def title(id):
    return NOTES[id][0]


def text(id):
    return NOTES[id][1]


@gui(height=None, listen=())
def page(input_value: str, width=0.0):
    """A piece of the text, wrapped. Returns its height: the rail adds them up for its reach."""
    imgui.push_text_wrap_pos(max(1.0, width))
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()
    return False, imgui.get_item_rect_max()[1]


@gui(scroll=True, no_save=('pages',))
def reader(input_value: str, pages: Pages, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None,
           draw_state=None):
    event.scrolled()                        # the wheel runs this body, so the thumb follows it
    event.reach(width - RAIL, 0.0, width - EDGE, height)
    press, drag = event.left_mouse_down(), event.left_mouse_drag()
    imgui.dummy(0.0, PAD)
    wide = max(1.0, width - 2 * PAD - RAIL)
    tall, gap = 2 * PAD, imgui.get_style().item_spacing.y
    for i, piece in enumerate(pages.cut(input_value, wide)):
        _, high = page(piece, key=i, left=PAD, width=wide)
        tall += (high or 0.0) + gap
    imgui.dummy(0.0, PAD)
    reach = max(tall - height, 0.0)
    if not reach:
        return
    size = max(height * height / (reach + height), THUMB)
    y = scroll_offset[1]
    if press or drag:
        # The thumb's middle goes to the pointer: a press jumps, a drag follows.
        y = min(max((event.y - size / 2) / max(height - size, 1.0) * reach, 0.0), reach)
        draw_state.scroll_offset = (scroll_offset[0], y)
    top = (height - size) * y / reach
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(width - RAIL, 0.0, width - EDGE, height, TRACK)
    ink.add_rect_filled(width - RAIL + 2, top, width - EDGE - 2, top + size, HOT if press or drag else GRIP, 3.0)


@gui()
def documents(input_value: object = None, options=(), label=str, content=str):
    changed, value = draw_tabs(input_value, options=options, label=label)
    if value in options:
        reader(content(value), key=value if type(value) in (str, int) else None)
    return changed, value


@save
class Rail:
    open = ['plan', 'log', 'empty']
    current = 'log'


@os_window
def documents_rail():
    _, Rail.current = documents(Rail.current, options=Rail.open, label=title, content=text)
