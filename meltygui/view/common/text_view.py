"""Text that wraps to its pane: a label or a paragraph.

    draw_text('Gain', width=None)                   # a label, as wide as its text
    draw_text(notes)                                # a paragraph: fills across, wraps, as high as its lines
    with style(font_size=4, weight=300, font='JetBrains Mono'):
        draw_text(notes)                            # the caller's look

Width fills by default, so a narrower pane rewraps the lines and the controls below move with
them. Height always follows the lines. The font comes from the style in force; the colour is the
theme's text colour.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui


@gui(height=None, listen=())
def draw_text(input_value: str = '', width=0.0):
    """Draw `input_value`, wrapped at `width`. Use width=None for a label that is only as wide as
    its text, up to the room it has. Read only: returns nothing."""
    imgui.push_text_wrap_pos(max(1.0, width))
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()
