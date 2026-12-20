"""Switch between open notes and close the current one.

    _, Desk.current = draw_switcher(Desk.current, options=Desk.open, label=title)

`options` is the caller's list of open IDs. The close button edits it in place: the current ID
leaves and its right neighbour is selected, or the left one at the end, or None when none are left.
Tabs are keyed by ID, so two notes with the same title stay two tabs.
Levers: `CLOSE` for the button's icon, `GAP` for the room between it and the tabs.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_tabs

CLOSE = f''           # Font Awesome's times
GAP = 4.0


@gui(height=None)
def draw_switcher(input_value: object = None, options=(), label=str):
    """Pick an ID from `options` or close the current one. Returns (changed, current).
    The button comes first, so it stays put while closing note after note."""
    changed, value = False, input_value
    if input_value in options:
        closed, _ = draw_button(CLOSE, name='close', width=None)
        imgui.same_line(spacing=GAP)
        if closed:
            at = options.index(input_value)
            del options[at]
            value = options[min(at, len(options) - 1)] if options else None
            changed = True
    picked, chosen = draw_tabs(value, options=options, label=label)
    if picked:
        changed, value = True, chosen
    return changed, value
