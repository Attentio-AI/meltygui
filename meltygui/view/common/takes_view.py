"""Takes: a recorder's takes as a strip of buttons, the active one lit; a press picks another.

    picked, deck['active'] = draw_takes(deck['active'], key=name, options=deck['takes'], label=caption)

- `input_value` is the active take's id, `options` the ids in the order they are shown, `label(id)`
  a take's caption. The ids are what the strip keys and returns, so two takes with one caption stay
  two buttons, and a reorder moves each button with its take.
- Each button is a `draw_button` (button_view.py), keyed by its take; the lit one is drawn under
  `LIT`. The strip is as high as its rows: a button that would pass the right edge starts a new row.
- `label` runs once per take each time the strip runs, which is only when its arguments change or a
  button is pressed. One that raises shows its error beside the strip and that take reads as its id.
- Each call site is a strip of its own: give one per recorder its own `key=`.

Keep `options` and `label` objects that change only when the takes do: a tuple or a bound method
built in the caller's body is a new argument on every run. Replace the tuple to reorder, or call
`cache.invalidate(options)` after an edit in place, and after a caption changes.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.styling.relative_style import style
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.error_view import show_error
from meltygui.view.common.value_view import PAD, box_row

GAP = 4.0                       # between two buttons, across and down


class Lit:
    """The active take's button, added to the stock button's look. A style class: `style_editor(Lit)`
    beside a strip tunes it live."""
    background = (0.10, 0.30, 0.42)     # added to the button's fill
    outline = 1.0                       # added to its ring


LIT = style(Lit)
PLAIN = style()


def caption(take, label, cache):
    """`label(take)` as text; its error is shown beside the strip, and the take reads as its id."""
    try:
        return str(label(take))
    except Exception as error:
        show_error(f'label({take!r})  {type(error).__name__}: {error}', cache, name=f'label {take!r}')
        return str(take)


@gui(height=None, listen=())
def draw_takes(input_value: int, options=(), label=str, width=0.0, cache=None):
    """Returns (True, id) in the run another take is pressed. Width fills by default; `width=None`
    is one row as wide as its buttons, as far as the room goes."""
    value = input_value
    right = 0.0                         # where the row so far ends
    for take in options:
        text = caption(take, label, cache)
        wide = imgui.core._box_text(text).x + 2.0 * PAD     # the button's own width (button_view.py)
        if right > 0.0 and right + GAP + wide <= width:
            imgui.same_line(spacing=GAP)
            right += GAP + wide
        else:
            if right > 0.0:
                imgui.dummy(0.0, GAP)
            right = wide
        look = PLAIN
        if take == input_value:
            look = LIT
        with look:
            pressed, _ = draw_button(text, key=take, width=None)
        if pressed:
            value = take
    if not options:
        imgui.dummy(0.0, box_row())     # an empty strip keeps its row, so the first take does not move what is below
    return value != input_value, value
