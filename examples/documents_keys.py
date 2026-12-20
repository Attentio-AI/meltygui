"""The documents example with keys to move through a long note: click the text, then
End for the latest lines of the log, Home for the top, PageDown and PageUp a page at a time.

    .venv/bin/python examples/documents_keys.py

examples/documents.py stays the plain `draw_documents` call; this one composes the same tabs
with a page of its own, to try whether jumping belongs in the view. The notes are the same.
"""
from pathlib import Path

from meltygui import gui, imgui, os_window, save
from meltygui.core.windowing import window_constants as glfw
from meltygui.rust import draw_tabs, draw_text
from meltygui.view.common.documents_view import CHUNK, MARGIN
from meltygui.view.common.text_view import wrap

DOCS = Path(__file__).resolve().parent.parent / 'docs'
LOG = 'log'
NOTES = (LOG, *sorted(str(path) for path in DOCS.glob('*.md')))
LINES = 5000
STEPS = {glfw.KEY_HOME: -1e9, glfw.KEY_END: 1e9, glfw.KEY_PAGE_UP: -1., glfw.KEY_PAGE_DOWN: 1.}   # in pages


@save
class Keys:
    current = None


def title(note):
    return 'Training log' if note == LOG else Path(note).stem.replace('_', ' ').capitalize()


def read(note):
    if note == LOG:
        return '\n'.join(f'step {step}: loss {1 / (1 + step):.6f}, grad norm {step % 7 / 3:.3f}, '
                         f'lr {3e-4 * .999 ** step:.2e}' for step in range(LINES))
    return Path(note).read_text()


@gui(scroll=True, no_save=('wrapped',))
def page(input_value: str, wrapped=None, width=0.0, height=0.0, event=None, draw_state=None):
    """The text of note `input_value`; the keys of `STEPS` move it once it has the keyboard (a left
    press on it). The wrapped lines are kept, so a key does not wrap the note again."""
    across = width - 2 * MARGIN
    if wrapped is None or wrapped[0] != across:
        wrapped = draw_state.wrapped = (across, wrap(read(input_value), max(across, 1.)))
    lines = wrapped[1]
    pitch = imgui.get_text_line_height()
    bottom = max(0., 2 * MARGIN + len(lines) * pitch - height)
    for key, _ in event.keys():
        if key in STEPS:
            x, y = draw_state.scroll_offset
            draw_state.scroll_offset = (x, min(max(y + STEPS[key] * (height - pitch), 0.), bottom))
    for start in range(0, len(lines), CHUNK):
        piece = lines[start:start + CHUNK]
        draw_text('\n'.join(piece), key=start, left=MARGIN, top=MARGIN + start * pitch,
                  width=across, height=len(piece) * pitch)


@os_window(name='Documents with keys', app_id='meltygui-documents-keys', width=760, height=560)
def documents_keys():
    current = Keys.current if Keys.current in NOTES else NOTES[0]
    _, Keys.current = draw_tabs(current, options=NOTES, label=title)
    page(Keys.current, key=Keys.current, height=1e8)
