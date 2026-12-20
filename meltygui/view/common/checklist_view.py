"""A tall scrolling list of checkable rows: the values to keep among many.

    changed, picked = draw_checklist(picked, options=names, color=ink, width=240, height=400)

- `options`: a sequence (named by `label=`) or a {caption: value} dict, as in draw_tabs. Keep
  `label=` and `color=` module level functions, so the call does not change on every run.
- `color`: value -> RGBA; a swatch of it sits between the box and the caption.
- A press toggles the value in `picked` IN PLACE (the list stays the same object) and returns
  `(True, picked)`. Shift-press adds the visible rows from the last toggled row to this one.
- Values of `picked` that are not in `options` (hidden by a search) are never touched.
- `picked=None` is read only: nothing checked, `(False, None)`.
- Only the rows in view are called (as dict_view.py does), each a child keyed by its value, so
  filtering and reordering keep identity and 10,000 options scroll. The levers are below.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, ROUND, SLATE, look, row

BOX = .62                       # the check box, as a share of the row
SWATCH = 10.                    # the colour swatch's width
BAR = 6.                        # the scroll thumb's room at the right
EMPTY = 'No matches'


@gui(width=None, height=None, cursor=mouse_cursor.HAND, no_save=('shift',))
def draw_check(input_value: str, checked=False, tone=None, width=0.0, height=0.0, event=None,
               draw_state=None, shift=False):
    """One row of draw_checklist: the check box, a swatch when `tone` is given, the caption.
    Returns (pressed, caption). Style it with the (draw_checklist, draw_check) selector."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift
    imgui.dummy(width, height)
    colors, ink = look(SLATE), imgui.get_window_draw_list()
    hot = event.is_hovered()
    if checked:
        ink.add_rect_filled(0., 0., width, height, colors.select)
    elif hot:
        ink.add_rect_filled(0., 0., width, height, colors.field)
    side = round(height * BOX)
    top = (height - side) * .5
    ink.add_rect_filled(PAD, top, PAD + side, top + side, colors.on if checked else colors.field, ROUND)
    ink.add_rect(PAD + .5, top + .5, PAD + side - .5, top + side - .5, colors.outline, ROUND, 0, 1.5)
    if checked:
        x, y = PAD + side * .2, top + side * .52
        ink.add_line(x, y, PAD + side * .42, top + side * .76, colors.caret, 2.)
        ink.add_line(PAD + side * .42, top + side * .76, PAD + side * .82, top + side * .26, colors.caret, 2.)
    x = PAD * 2 + side
    if tone is not None:
        ink.add_rect_filled(x, top, x + SWATCH, top + side, tone, 2.)
        x += SWATCH + PAD
    ink.push_clip_rect(x, 0., width, height, True)
    ink.add_text(x, (height - imgui.core._box_text(input_value).y) * .5, colors.caret, input_value)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(listen=())
def draw_check_end(input_value):
    """Nothing: its position is the last row, which gives the list its scroll range."""


class Anchor:
    """The value last toggled, where a shift-press starts its range."""
    def __init__(self):
        self.key = None


def ident(choice, text):
    """A row's key: the value when it is text or a number, else its caption."""
    return choice if type(choice) in (str, int) else text


@gui(scroll=True, no_save=('anchor',))
def draw_checklist(input_value: object, anchor: Anchor, options=(), label=str, color=None,
                   width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    """Check values among `options`. Returns (changed, selection); a list is edited in place."""
    event.scrolled()                # a scroll runs this body, which calls the rows that came into view
    choices = entries(options, label)
    keys, seen = [], {}
    for text, choice in choices:    # equal captions of one kind still get distinct identities
        key = ident(choice, text)
        count = seen[key] = seen.get(key, -1) + 1
        keys.append((key, count))
    colors, ink = look(SLATE), imgui.get_window_draw_list()
    line = row()
    ink.add_rect_filled(0., 0., width, height, colors.field, ROUND)
    if not choices:
        ink.add_text(PAD, (line - imgui.core._box_text(EMPTY).y) * .5, colors.dim, EMPTY)
        return False, input_value
    top = scroll_offset[1]
    first = max(int(top // line), 0)
    last = min(first + int(height // line) + 2, len(choices))
    wide = width - BAR
    editable = isinstance(input_value, list)
    changed = False
    for i in range(first, last):
        text, choice = choices[i]
        checked = editable and choice in input_value
        tone = color(choice) if color else None
        pressed, _, item = draw_check(text, checked=checked, tone=tone, key=keys[i], left=0., top=i * line,
                                      width=wide, height=line, return_extras=True)
        if not pressed or not editable:
            continue
        before = anchor.key
        anchor.key = keys[i]
        if item.shift and before in keys:
            for _, between in choices[min(keys.index(before), i):max(keys.index(before), i) + 1]:
                if between not in input_value:
                    input_value.append(between)
        elif checked:
            input_value.remove(choice)
        else:
            input_value.append(choice)
        changed = True
    draw_check_end(None, name='end', left=0., top=(len(choices) - 1) * line, width=1., height=line)
    reach = len(choices) * line - height
    if reach > 0:
        size = max(height * height / (reach + height), 24.)
        at = (height - size) * min(top / reach, 1.)
        ink.add_rect_filled(width - BAR + 2, at, width - 2, at + size, colors.outline, 3.)
    return changed, input_value
