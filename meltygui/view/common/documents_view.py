"""Browse open notes: a tab for each, and below the tabs the current note's whole text to read.

    _, Desk.current = draw_documents(Desk.current, options=Desk.open, label=title, content=read)

`options` holds the note IDs, `label(id)` names a tab and `content(id)` returns the note's text.
When the current ID is not among `options` the first note is shown and returned, so a closed
note never leaves a blank page. Each note keeps its own scroll position.
Levers: `MARGIN` for the room around the text, `CHUNK` for the lines in each drawn piece.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.tabs_view import draw_tabs
from meltygui.view.common.text_view import draw_text, wrap

MARGIN = 8.0
CHUNK = 200                     # lines per child view: a view is at most 8192 px tall, and the scroller culls whole views


@gui(scroll=True)
def page(input_value: str, width=0.0):
    """One note's text, wrapped at the page's width and drawn in pieces the wheel scrolls through."""
    across = width - 2 * MARGIN
    lines = wrap(input_value, max(across, 1.))
    pitch = imgui.get_text_line_height()
    for start in range(0, len(lines), CHUNK):
        piece = lines[start:start + CHUNK]
        draw_text('\n'.join(piece), key=start, left=MARGIN, top=MARGIN + start * pitch,
                  width=across, height=len(piece) * pitch)


@gui
def draw_documents(input_value: object = None, options=(), label=str, content=str):
    """Switch notes with the tabs and read the current one below them. Returns (changed, id).
    `content(id)` is the note's text, read again when the arguments change."""
    value = input_value if input_value in options else next(iter(options), None)
    _, value = draw_tabs(value, options=options, label=label)
    if value is not None:
        text = label(value)
        page(content(value), key=value if type(value) in (str, int) else text, height=1e8)
    return value != input_value, value
