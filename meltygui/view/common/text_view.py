"""Text to read: a label or a paragraph that wraps at the width it has.

    draw_text('Exposure')                                   # a label, as wide as its pane
    draw_text(notes)                                        # a paragraph: narrow the pane and it wraps
    draw_text('Saved', width=None)                          # as wide as its text, wrapped at the room
    with style(font_size=4, weight=600):                    # the caller's look, through `style`
        draw_text('Header')
    draw_text('Warning', color=(1.6, 0.4, 0.2))             # extended sRGB, above white is allowed

Width fills by default and height wraps to the wrapped lines, so a stack of views under it
moves down as the pane narrows. Font, size, weight, margin and background come from `style`;
`color=` is the text's own colour, the theme's text colour when None.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui


@gui(height=None)
def draw_text(input_value: str, color: tuple = None, width=0.0):
    """Draw text wrapped at the view's width. Height follows the lines it wraps to.
    `color` is an (r, g, b[, a]) tuple; None keeps the theme's text colour."""
    if color is not None:
        imgui.push_style_color(imgui.COLOR_TEXT, *color)
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()
        if color is not None:
            imgui.pop_style_color(1)
