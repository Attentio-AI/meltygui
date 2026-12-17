"""Trial: a paragraph held to a number of lines, ending in an ellipsis, beside the full draw_text.

    .venv/bin/python examples/text_lines.py

Drag the divider: the left pane grows with its text, the right keeps `LINES` lines and cuts the rest.
"""
from meltygui import columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_text

LINES = 2                                   # how many lines the clamped paragraph keeps
PARAGRAPH = ('Long text wraps at the width of its pane. Narrow the pane and the lines rewrap; '
             'the view grows taller and the controls stacked under it move down with it.')


def clamp(text, width, lines):
    """The longest start of `text` that, with an ellipsis, wraps into `lines` lines at `width`."""
    room = lines * imgui.get_text_line_height() + .5
    if imgui.calc_text_size(text, wrap_width=width).y <= room:
        return text
    low, high = 0, len(text)
    while low < high:                       # a binary search: about 8 measures for this paragraph
        middle = (low + high + 1) // 2
        if imgui.calc_text_size(text[:middle].rstrip() + '...', wrap_width=width).y <= room:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + '...'


@gui(height=None)
def clamped(input_value: str, lines=LINES, width=0.):
    draw_text(clamp(input_value, max(width, 1.), lines), name='text')


@gui(scroll=True)
def pane(input_value: str, lines=0):
    if lines:
        clamped(input_value, name='body', lines=lines)
    else:
        draw_text(input_value, name='body')
    draw_button('Under the text', name='under', width=None)


def text_lines():
    with columns(('full', 'clamped'), mins=80, padding=8) as panes:
        with panes.cell('full'):
            pane(PARAGRAPH, name='full')
        with panes.cell('clamped'):
            pane(PARAGRAPH, name='clamped', lines=LINES)


if __name__ == "__main__":
    os_window(text_lines, min_width=240, min_height=200)
