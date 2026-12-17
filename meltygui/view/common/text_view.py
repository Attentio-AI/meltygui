"""Text: a label or a paragraph, wrapped at the room it is given.

    draw_text('Saved')                                      # a label, as large as its text
    draw_text(paragraph, width=1e8)                         # fills the pane and rewraps as it is resized
    with style(font_size=4, weight=200):                    # face, size, weight and margin come from the caller
        draw_text('Heading', color=(1.2, 0.9, 0.4))         # colour: extended sRGB, above 1.0 is HDR

Both axes wrap by default: the text is as wide as its longest line, wrapped at the width the parent
leaves, and as high as its lines. A fixed or filling width wraps the text at that width.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui


@gui(width=None, height=None)
def draw_text(input_value: str, color=None, width=0.0, height=0.0):
    """Draw `input_value`, wrapped at `width`. `color` is (r, g, b[, a]); None keeps the
    text colour of the theme. Returns (False, input_value): text is read only."""
    if color is not None:
        imgui.push_style_color(imgui.COLOR_TEXT, *color)
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value or '')
    finally:
        imgui.pop_text_wrap_pos()
        if color is not None:
            imgui.pop_style_color()
    return False, input_value
