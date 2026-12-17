"""Text: a label or a paragraph that wraps at the width it is given.

    draw_text('Exposure')                                   # fills across, as high as its lines
    draw_text(notes, width=None)                            # as wide as its longest line, up to the room
    draw_text('Warning', color=(1.4, .6, .2, 1.))           # an HDR colour, kept above 1.0
    with style(font_size=4, weight=600):                    # font, size, weight, margin and background
        draw_text('Heading')                                # come from the caller's style

Narrow the pane and the lines rewrap; the view grows taller and the views below it move down.
`wrap=False` keeps each line whole (it clips at the edge). The text is read only: a left drag on
it moves the window it is in.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui

COLOR = None                    # the text colour of the style in force; pass `color=(r, g, b[, a])` for another


@gui(height=None)
def draw_text(input_value: str, color=COLOR, wrap=True, width=0., height=0., canvas=None):
    """Draw `input_value` wrapped at `width`. Width fills by default, `width=None` hugs the
    longest line. Height wraps by default; a fixed height clips the lines past it."""
    if color is not None:
        imgui.push_style_color(imgui.COLOR_TEXT, *color)
    # A wrap position is in the view's own space: its right edge. 0 would mean the window's edge.
    imgui.push_text_wrap_pos(max(width, 1.) if wrap else -1.)
    try:
        imgui.text_unformatted(input_value)
    finally:
        imgui.pop_text_wrap_pos()
        if color is not None:
            imgui.pop_style_color()
