"""Text that reads: a label or a paragraph that wraps at the width it is given.

    draw_text('Exposure')                                   # fills across, wraps at the pane's edge
    draw_text(notes, color=(1.6, 1.2, .4))                  # HDR: channels above white are kept
    draw_text('Gain', width=None)                           # as wide as its longest line
    with style(font_size=6, weight=200):                    # the font is the caller's style
        draw_text('Heading')

Read only, so a left drag on it moves its window. Width fills by default and height wraps the
lines. Levers: `COLOR` for the default colour, `wrap` for where a line breaks.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, look

COLOR = None                    # None: the text colour of the value views (`look(SLATE).text`)


def wrap(text, width):
    """The lines of `text` broken at spaces to fit `width`, in the font in force. A word wider
    than `width` breaks between characters. Newlines are kept."""
    lines = []
    measure = lambda s: imgui.calc_text_size(s).x
    for paragraph in text.split('\n'):
        line = ''
        for word in paragraph.split(' '):
            candidate = f'{line} {word}' if line else word
            if measure(candidate) <= width or not line and not word:
                line = candidate
                continue
            if line:
                lines.append(line)
            while word and measure(word) > width:
                low, high = 1, len(word)                    # the longest head of the word that fits, at least a letter
                while low < high:
                    middle = (low + high + 1) // 2
                    low, high = (middle, high) if measure(word[:middle]) <= width else (low, middle - 1)
                lines.append(word[:low])
                word = word[low:]
            line = word
        lines.append(line)
    return lines


@gui(listen=(), height=None)
def draw_text(input_value: str = '', color=COLOR, width=0., height=0., canvas=None):
    """Draw read-only text wrapped at `width`. `color` is RGB or RGBA, extended Rec. 2020
    channels kept above white. Use width=None for the width of the longest line."""
    lines = wrap(input_value, max(width, 1.))
    pitch = imgui.get_text_line_height()
    across = max(imgui.calc_text_size(line).x for line in lines)
    if canvas.width is None:
        width = min(width, across)
    if canvas.height is None:
        height = min(height, pitch * len(lines))
    imgui.dummy(width, height)          # the lines are draw list text: this is what a wrapping size measures
    tint = look(SLATE).text if color is None else color
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0., 0., width, height, True)
    for at, line in enumerate(lines):
        if at * pitch >= height:
            break
        draw_list.add_text(0., at * pitch, tint, line)
    draw_list.pop_clip_rect()
