"""A dropdown: the current choice in a box; a press opens the list of `choices` under it.

    picked, size = draw_dropdown(size, name='size', choices=SIZES, left=8.0, top=8.0, width=160.0)

`choices` is one of two things:

    SIZES = ('Small', 'Medium', 'Large')                            # the choices themselves
    SIZES = {'Small': 1, 'Large': 3, 'More': {'Huge': 9}}           # {label: choice}

In a dict a value that is a dict (and not empty) is a submenu: its row has a chevron and opens
beside the list, to any depth. The value is always a leaf, whichever list it was picked from.

- `draw_dropdown`: the box. Input first, then the list, then the drawing.
- `options`: the list, a temporary popup (`popup=`). The pointer or the arrows and Enter pick, typing jumps to a row, a
  press outside or Escape closes it. Nobody keeps an open flag. A submenu is the same view, called
  by the list for the row that is selected: Right or the pointer opens it, Left closes it, and it
  goes when the selection moves on, since the list then no longer calls it.
- `entries`, `submenu`, `extent`, `shown`: what a list's rows are, which of them open one, how
  large it is, and the label of a value. The context menu uses them too (context_menu_view.py).
Keep `choices` as a module constant: a tuple built in the caller's body is a new argument on every
run. Choices in a sequence that are not text (functions, objects) are named by `label=`, a function
of one choice that is a module constant too. The colours are `look(tint)` of the value views
(value_view.py).
"""
from time import monotonic

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, fit, look, row

TINT = SLATE                    # the tint the box's and the list's colours are made from
GAP = 2.0                       # between the box and the list
ARROW = ''                     # Font Awesome's chevron, at the box's right end
MORE = ''                      # and the one at the right end of a row that opens a submenu
NARROWEST = 120.0               # a submenu is at least this wide
WIDEST = 420.0                  # and at most this: a longer label is cut
NOTCH = 3.0                     # rows one step of the wheel scrolls a list that is taller than its room
BURST = 0.8                     # seconds between typed characters that still make one prefix


def entries(choices, label=str):
    """The rows of `choices` as [(text, choice)]: a dict's keys name its values, `label` the rest."""
    if isinstance(choices, dict):
        return [(str(text), choice) for text, choice in choices.items()]
    return [(label(choice), choice) for choice in choices]


def submenu(choices, choice):
    """Whether the row of `choice` opens a list of its own: a dict in a dict. To nest other
    containers (a tuple in a dict), this is the test to widen."""
    return isinstance(choices, dict) and isinstance(choice, dict) and bool(choice)


def extent(choices, label=str):
    """(width, height) of the list of `choices` at the font in force: as wide as its longest
    label, and a chevron's room more when a row opens a submenu."""
    found = entries(choices, label)
    width = 2.0 * PAD
    if found:
        width += max(imgui.core._box_text(text).x for text, _ in found)
    if any(submenu(choices, choice) for _, choice in found):
        width += PAD + imgui.core._box_text(MORE).x
    return min(max(width, NARROWEST), WIDEST), len(found) * box_row()


def shown(choices, value, label=str):
    """The text of `value`: its key in a dict of choices, in whichever submenu it is; what `label`
    says of it in a sequence, or when the dict does not have it."""
    found = None
    if isinstance(choices, dict):
        found = named(choices, value)
    if found is None:
        return label(value)
    return found


def named(choices, value):
    """The label of `value` in the dict `choices` or a submenu of it; None when it is in none."""
    for text, choice in choices.items():
        if submenu(choices, choice):
            found = named(choice, value)
            if found is not None:
                return found
        elif choice == value:
            return str(text)
    return None


burst = ['', 0.0]               # the prefix typed in the open list, and when its last character came


def jump(found, index, text):
    """The row selected after `text` was typed in a list whose row `index` is selected: the next row (around
    the end) whose label starts with the burst's characters, ignoring case. The row selected stays when it
    still starts them; a letter typed again goes on to the next row with that letter. The clock is read
    only here, when text arrives."""
    now = monotonic()
    prefix, then = burst
    if now - then > BURST:
        prefix = ''
    for char in filter(str.isprintable, text):
        if prefix and prefix.lower() == char.lower() * len(prefix):
            start = index + 1                   # the same letter again: cycle
        else:
            prefix += char
            start = max(index, 0) if len(prefix) > 1 else index + 1
        for step in range(len(found)):
            at = (start + step) % len(found)
            if found[at][0].lower().startswith(prefix.lower()):
                index = at
                break
    burst[:] = prefix, now
    return index


def place(cache, box_height, full):
    """(top, height) of a list `full` high for the box above it, `box_height` high: under the box, or over it
    when there is more room there, and no higher than that room: the rest of the rows scroll."""
    tall = imgui.get_io().display_size[1] - cache.origin[1]
    y = cache.position(cache.current)[1]
    below = tall - (y + box_height + GAP)
    above = y - GAP
    if full <= below or below >= above:
        return box_height + GAP, min(full, max(below, box_row()))
    down = min(full, max(above, box_row()))
    return -down - GAP, down


@gui(cursor=mouse_cursor.HAND, no_save=('index', 'offset'))
def options(input_value, choices=(), label=str, index=None, offset=0.0, width=0.0, height=0.0, draw_state=None, cache=None, event=None):
    """The list under a dropdown, and each submenu of it. Returns (True, choice) in the run one is
    picked, here or in a submenu. A list higher than `height` shows the rows from `offset` on: the
    wheel scrolls it, and the keys keep the selected row in view. Typed text selects the next row it starts."""
    found = entries(choices, label)
    line = box_row()
    reach = max(len(found) * line - height, 0.0)    # the furthest `offset`
    reveal = index is None          # just opened: the selected row is in view
    if index is None:               # just opened: `index` is not saved. -1: no row is selected
        index = -1
        burst[0] = ''
        for at, (_, choice) in enumerate(found):
            if not submenu(choices, choice) and choice == input_value:
                index = at
    chosen = False                  # Enter or a press: the selected row is picked, or its submenu opens
    opened = False                  # Right, or the pointer came to the row: only its submenu opens
    back = False                    # Left: this list closes
    # The keyboard. Asking for the keys is what gives the open list the keyboard.
    for key, mods in event.keys():
        if key == glfw.KEY_DOWN:
            index = (index + 1) % len(found)
            reveal = True
        elif key == glfw.KEY_UP:
            index = (max(index, 0) - 1) % len(found)
            reveal = True
        elif key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
            chosen = True
        elif key == glfw.KEY_RIGHT:
            opened = True
        elif key == glfw.KEY_LEFT:
            back = True
    text = event.text()             # typed text jumps to the row it starts
    if text and found:
        index = jump(found, index, text)
        reveal = True
    if reveal and index >= 0:
        offset = min(max(offset, (index + 1) * line - height), index * line)
    wheel = event.mouse_wheel()
    offset = min(max(offset - wheel * NOTCH * line, 0.0), reach)
    # The pointer: the row it moves over is selected, a press picks it. The wheel moves the rows under it.
    pressed = event.left_mouse_down()
    if pressed or wheel or event.mouse_moved():
        over = min(max(int((event.y + offset) // line), 0), len(found) - 1)
        if over != index:
            opened = True
        index = over
    if pressed:
        chosen = True
    draw_state.index = index
    draw_state.offset = offset
    picked = False
    value = input_value
    if index >= 0:
        text, choice = found[index]
        if submenu(choices, choice):
            # The selected row's own list, beside it. Another row selected: this call is not made, and it closes.
            across, down = extent(choice, label)
            near = min(max(index * line - offset, 0.0), max(height - line, 0.0))     # its row, kept on the list
            picked, value = options(input_value, key=text, popup=chosen or opened, choices=choice, label=label,
                                    left=width, top=near, width=across,
                                    height=min(down, imgui.get_io().display_size[1] - cache.origin[1]))
        elif chosen:
            picked = True
            value = choice
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    box(draw_list, table, width, height)
    y = (line - imgui.core._box_text().y) * .5
    more = width - PAD - imgui.core._box_text(MORE).x
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    for at in range(int(offset // line), min(len(found), int((offset + height) // line) + 1)):
        text, choice = found[at]
        top = at * line - offset
        if at == index:
            draw_list.add_rect_filled(0.0, top, width, top + line, table.select, ROUND)
        draw_list.add_text(PAD, top + y, table.text, text)
        if submenu(choices, choice):
            draw_list.add_text(more, top + y, table.dim, MORE)
    if reach:                       # a thin thumb at the right edge: where in the list the rows are
        thumb = max(height * height / (reach + height), 2.0 * ROUND)
        start = offset / reach * (height - thumb)
        draw_list.add_rect_filled(width - 4.0, start, width - 1.0, start + thumb, table.dim, ROUND)
    draw_list.pop_clip_rect()
    if picked or back:
        cache.focus.close()         # the keyboard returns to whoever had it
    return picked, value


@gui(cursor=mouse_cursor.HAND, height=None)
def draw_dropdown(input_value, choices=(), label=str, width=0.0, height=0.0, canvas=None, cache=None, event=None):
    """Returns (True, choice) in the run another one is picked. The box shows what the list
    returned, so a pick is seen in the run it is made in."""
    # A wrapping width is the longest label (a pick never moves the edge) and the arrow.
    longest = max((text for text, _ in entries(choices, label)), key=lambda text: imgui.core._box_text(text).x, default='')
    if canvas.width is None and imgui.core._box_text(shown(choices, input_value, label)).x > imgui.core._box_text(longest).x:
        longest = shown(choices, input_value, label)
    width, height = fit(width, height, canvas, longest, extra=PAD + imgui.core._box_text(ARROW).x)
    pressed = event.left_mouse_down()
    hot = event.is_hovered()
    top, down = place(cache, height, len(choices) * max(row(1), box_row()))
    picked, value = options(input_value, name='options', popup=pressed, choices=choices, label=label,
                            left=0.0, top=top, width=width, height=down)
    table = look(TINT)
    fill = table.field
    if hot:
        fill = table.on
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height, fill)
    arrow = width - PAD - imgui.core._box_text(ARROW).x
    draw_list.push_clip_rect(0.0, 0.0, arrow - PAD, height, True)
    draw_list.add_text(PAD, y, table.text, shown(choices, value, label))
    draw_list.pop_clip_rect()
    draw_list.add_text(arrow, y, table.dim, ARROW)
    return picked, value
