"""Text: `draw_text` (meltygui/view/common/text_view.py) as labels and paragraphs in two panes.

    .venv/bin/python examples/text.py

Drag the divider left past the paragraphs: each rewraps and the controls under it move down.
The left pane is a plain stack; the right pane changes the look from the caller with `style`
and `color=`. Importing this file opens nothing: the window is declared under the main guard.
"""
from meltygui import columns, gui, os_window, style
from meltygui.rust import draw_button, draw_float, draw_text

# Levers: the text shown, and the look of the right pane.
PARAGRAPH = ('Long text wraps at the width of its pane. Narrow the pane and the lines break again, '
             'the paragraph grows taller and every control stacked under it moves down with it.')
NOTE = 'A second paragraph under the controls, to see the stack keep its order while it reflows.'
GLOW = (1.6, 0.55, 0.2)                   # extended sRGB: above white on an HDR display
HEADER = style(font_size=6, weight=700)   # relative to the font around it


@gui
def stack(input_value: float):
    draw_text('Exposure')
    draw_text(PARAGRAPH, name='paragraph')
    reset, _ = draw_button('Reset', width=None)
    changed, value = draw_float(input_value)
    draw_text(NOTE, name='note')
    if reset:
        return True, 0.0
    return changed, value


@gui
def styled():
    with HEADER:
        draw_text('Header from the caller', name='header')
    draw_text(PARAGRAPH, name='body')
    with style(font='JetBrains Mono', font_size=-2):
        draw_text('Monospace, two points smaller', name='mono')
    draw_text('Brighter than white', name='glow', color=GLOW)
    draw_text('Saved', name='chip', width=None, tint=(0.1, 0.25, 0.2, 1.0))


def text(split: list, exposure=0.5, draw_state=None):
    with columns(('stack', 'styled'), sizes=split or None, padding=8) as panes:
        with panes.cell('stack'):
            changed, value = stack(exposure)
            if changed:
                draw_state.exposure = value
        with panes.cell('styled'):
            styled()
        split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=240, min_height=200)(text)
