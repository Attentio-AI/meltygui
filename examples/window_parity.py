"""A view called inline and the same call with `os_window=True`, side by side.

    .venv/bin/python examples/window_parity.py

Each row draws one view inline; the button before it also opens that call as a desktop window.
- spaced: both show the gap `with style(margin=...)` left between their rows. Drag the margin.
- tally: every +1 edits one dict in place. The inline view and both windows follow each other.
- counter: called with no value. `window returned` is what the call in the window gave the root.
- field: `field('Amount', 42)`, a second parameter that happens to be named `value`.
Closing a window with its own button shuts the row's toggle too.
"""
from meltygui import gui, imgui, os_window, style
from meltygui.rust import draw_button, draw_int

# Levers: the size a window opens with, and the one object every `tally` edits in place.
SIZE = {'width': 280, 'height': 120}
MODEL = {'count': 0}


@gui(width=200, height=None)
def spaced(input_value: int = 0):
    """Two rows and the gap the styles around the call left between them."""
    imgui.text('first row')
    above = imgui.get_item_rect_max()[1]
    imgui.text('second row')
    gap = imgui.get_item_rect_min()[1] - above
    imgui.text(f'gap {gap:g} px')


@gui(width=200, height=None)
def tally(input_value: dict):
    pressed, _ = draw_button('+1', width=None)
    imgui.same_line()
    imgui.text(f"count {input_value['count']}")
    if pressed:
        input_value['count'] += 1
        return True, input_value


@gui(width=200, height=None)
def counter(count: int = 8):
    pressed, _ = draw_button('+1', width=None)
    imgui.same_line()
    imgui.text(f'count {count}')
    return pressed, count + pressed


@gui(width=200, height=None)
def field(label, value=0):
    imgui.text(f'{label} {value}')


@os_window
def window_parity(shown: dict, margin: int = 4, draw_state=None):
    def window(name):
        """The row's toggle and what a window of it is opened with, or None while it is shut."""
        pressed, _ = draw_button(f'close {name}' if shown.get(name) else f'open {name}', name=name, width=None)
        if pressed:
            shown[name] = not shown.get(name)
        imgui.same_line()
        if shown.get(name):
            return {'name': name, 'os_window': True, 'initial': SIZE, 'open_requested': pressed,
                    'on_close': lambda surface: shown.pop(name, None)}

    changed, value = draw_int(margin, name='margin', width=80, height=None)
    if changed:
        draw_state.margin = value
    imgui.same_line()
    imgui.text('margin')
    opened = window('spaced')
    with style(margin=margin):
        spaced()
        if opened:
            spaced(**opened)

    opened, second = window('tally'), window('tally 2')
    tally(MODEL)
    if opened:
        tally(MODEL, **opened)
    if second:
        tally(MODEL, **second)

    opened = window('counter')
    counter()
    if opened:
        _, count = counter(**opened)
        imgui.same_line()
        imgui.text(f'window returned {count}')

    opened = window('field')
    field('Amount', 42)
    if opened:
        field('Amount', 42, **opened)
