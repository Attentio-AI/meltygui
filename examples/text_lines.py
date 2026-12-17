"""Trial beside examples/text.py: a paragraph held to a few lines, cut with an ellipsis.

    .venv/bin/python examples/text_lines.py

Narrow the left pane: the plain `draw_text` grows and pushes the button down, the clamped one
stays `LINES` high and ends in an ellipsis. The clamp lives here until a second user wants it.
"""
import meltygui_imgui as imgui

from meltygui import columns, gui, os_window
from meltygui.rust import draw_button, draw_text

# Levers: the text, and how many lines the clamped copy keeps.
PARAGRAPH = ('Long text wraps at the width of its pane. Narrow the pane and the lines break again, '
             'the paragraph grows taller and every control stacked under it moves down with it.')
LINES = 2
ELLIPSIS = '…'


def clamped(text, lines, width):
    """The longest prefix of `text` that wraps to at most `lines` lines at `width`, ellipsis included."""
    tall = lines * imgui.get_text_line_height() + 0.5
    if imgui.calc_text_size(text, wrap_width=width).y <= tall:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if imgui.calc_text_size(text[:middle].rstrip() + ELLIPSIS, wrap_width=width).y <= tall:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + ELLIPSIS


@gui(height=None)
def lines(input_value: str, count: int = LINES, width=0.0):
    draw_text(clamped(input_value, count, width), name='cut')


@gui
def compare():
    draw_text('Plain', name='plain label')
    draw_text(PARAGRAPH, name='plain')
    draw_button('Below plain', width=None)
    draw_text(f'Clamped to {LINES} lines', name='clamp label')
    lines(PARAGRAPH, name='clamped')
    draw_button('Below clamped', width=None)


def text_lines():
    with columns(('compare', 'rest'), padding=8) as panes:
        with panes.cell('compare'):
            compare()
        with panes.cell('rest'):
            draw_text('Drag the divider left.', name='hint')


if __name__ == '__main__':
    os_window(min_width=240, min_height=200)(text_lines)
