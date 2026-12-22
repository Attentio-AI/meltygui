"""Two views of one dict by different authors, and views that relate their parts.

    .venv/bin/python examples/relate_parts.py

`levels` is a plain dict. `fields` edits it with a number field a key, in the dict's order. `bars`
paints it largest first, by hand. gain and bias are both 12, so the two orders differ and a value
says nothing about which bar is which field: a part is known by its key.

What each author wrote for this: `fields` nothing (its parts are views, named by the `name=` each
call has anyway); `bars` one `shows(key, ...)` a bar, because it paints its parts itself.

Three more ordinary views use that, and none is passed anything but `levels`:

- `wires` draws a wire from each field to its bar, over both, with a bead on it. It only paints,
  so the pointer goes through it. Drag the `bars` window by its title or resize it with a right
  drag: the wires follow. Change gain to 13 and its bar moves to the top, wire and all.
- `ledger`, a window of its own: a row a connection with the place each end has in its view as it
  is drawn now (gain is row 1 of the fields and row 2 of the bars), and the number to edit it.
- `tap` takes `wires` itself as a subject, with `fields`: drag it over the beads and it lists the
  connections whose bead is inside it, top to bottom as they are drawn, with each one's number and
  the way to its field. What it shows depends on what `wires` drew and where, not on the dict.
"""
import math

from meltygui import gui, imgui, os_window, shown, shows
from meltygui.rust import draw_int

levels = {'gain': 12, 'bias': 12, 'trim': 3, 'tone': 7}

ROW = 26.           # height of a row in every view here
LABEL = 64.         # width kept for a key's name
PIECES = 24         # pieces a wire's curve is drawn in
BEAD = 5.           # radius of the bead on a wire
INK = (.78, .82, .88, 1.)
TINTS = ((1., .62, .2), (.35, .8, 1.), (.6, .9, .4), (.95, .5, .85))     # a connection's colour, by its key's place in the dict


def tint(data, key, alpha=1.):
    return (*TINTS[list(data).index(key) % len(TINTS)], alpha)


# --- the first author: number fields, in the dict's order ---------------------------------------------------------
@gui
def fields(input_value: dict, width=0.):
    changed = False
    for key in input_value:
        imgui.text(key)
        imgui.same_line(LABEL)
        edited, input_value[key] = draw_int(input_value[key], name=key, width=width - LABEL - 8., height=ROW - 4.)
        changed |= edited
    return changed, input_value


# --- the second author: bars, largest first, painted by hand -------------------------------------------------------
@gui(listen=())
def bars(input_value: dict, width=0.):
    dl, most = imgui.get_window_draw_list(), max(max(input_value.values()), 1)
    for row, key in enumerate(sorted(input_value, key=lambda key: (-input_value[key], key))):
        top = row * ROW
        dl.add_rect_filled(LABEL + 20., top + 5., LABEL + 20. + (width - LABEL - 28.) * max(input_value[key], 0) / most, top + ROW - 5.,
                           (.3, .5, .75, 1.), 3.)
        dl.add_text(8., top + 4., INK, f'{key}  {input_value[key]}')
        shows(key, 0., top, width, ROW)         # what the relation costs this author


# --- a third view: wires over both --------------------------------------------------------------------------------
@gui(listen=())
def wires(input_value: dict):
    """A wire from each field to its bar, by key, with a bead in the middle. It says where each bead is, so a view
    that relates this one can use what it drew."""
    a, b = shown(input_value, fields), shown(input_value, bars)
    if not a or not b:
        return
    dl, starts, ends = imgui.get_window_draw_list(), a[0].parts(), b[0].parts()
    for at, (key, start) in enumerate(starts.items()):
        end = ends.get(key)
        if end is None or not b[0].top <= end.top + end.height * .5 <= b[0].top + b[0].height:
            continue                # (no bar, or one its view is too small to show: a wire would end in nothing)
        x0, y0, x1, y1 = start.left + start.width, start.top + start.height * .5, end.left, end.top + end.height * .5
        ease = [(part / PIECES) ** 2 * (3 - 2 * part / PIECES) for part in range(PIECES + 1)]
        dl.add_polyline([(x0 + (x1 - x0) * part / PIECES, y0 + (y1 - y0) * ease[part]) for part in range(PIECES + 1)],
                        tint(input_value, key, .9), 0, 2.)
        along = (at + 1) / (len(starts) + 1)                   # (each bead at its own place along its wire)
        x, y = x0 + (x1 - x0) * along, y0 + (y1 - y0) * along * along * (3 - 2 * along)
        dl.add_circle_filled(x, y, BEAD, tint(input_value, key))
        shows(key, x - BEAD, y - BEAD, BEAD * 2, BEAD * 2)


# --- another third view: a ledger of the same connections, in a window of its own ----------------------------------
@gui
def ledger(input_value: dict, width=0.):
    a, b = shown(input_value, fields), shown(input_value, bars)
    if not a or not b:
        imgui.text('one of the two views is not drawn')
        return False, input_value
    # The place each part has in its view as it is drawn now, top to bottom.
    order = [sorted((key for key in parts if view.top <= parts[key].top + parts[key].height * .5 <= view.top + view.height),
                    key=lambda key: parts[key].top) for view, parts in ((a[0], a[0].parts()), (b[0], b[0].parts()))]
    changed = False
    for key in order[0]:
        there = order[1].index(key) + 1 if key in order[1] else None        # (None: its bar is out of sight)
        imgui.text_colored(key, *tint(input_value, key))
        imgui.same_line(LABEL)
        imgui.text(f'field {order[0].index(key) + 1}   bar {there or "none"}' + ('' if there == order[0].index(key) + 1 else '   crossed'))
        imgui.same_line(width - 70.)
        edited, input_value[key] = draw_int(input_value[key], name=key, width=62., height=ROW - 4.)
        changed |= edited
    return changed, input_value


# --- one more view, whose subjects are the third view and an original ---------------------------------------------
@gui
def tap(input_value: dict, width=0., height=0.):
    drawn, origin = shown(input_value, wires), shown(input_value, fields)
    beads = drawn[0].parts() if drawn else {}
    # The connections `wires` drew a bead for inside this view, top to bottom as they are on screen.
    caught = sorted((key for key, bead in beads.items() if 0 <= bead.left + BEAD < width and 0 <= bead.top + BEAD < height),
                    key=lambda key: beads[key].top)
    if not caught:
        imgui.text('drag me over the beads')
        return False, input_value
    changed, dl = False, imgui.get_window_draw_list()
    for key in caught:
        imgui.text_colored(key, *tint(input_value, key))
        field = origin[0].part(key) if origin else None
        if field is not None:
            # The way to its field, from the bead: an arrow and how far.
            dx, dy = field.left + field.width * .5 - beads[key].left, field.top + field.height * .5 - beads[key].top
            far = math.hypot(dx, dy) or 1.
            imgui.same_line(LABEL)
            x, y = imgui.get_cursor_pos()
            dl.add_line(x + 10. - dx / far * 8., y + 9. - dy / far * 8., x + 10. + dx / far * 8., y + 9. + dy / far * 8., tint(input_value, key), 2.)
            dl.add_circle_filled(x + 10. + dx / far * 8., y + 9. + dy / far * 8., 3., tint(input_value, key))
            imgui.dummy(22., ROW - 8.)
            imgui.same_line()
            imgui.text(f'{far:.0f} px')
        imgui.same_line(width - 70.)
        edited, input_value[key] = draw_int(input_value[key], name=key, width=62., height=ROW - 4.)
        changed |= edited
    return changed, input_value


@os_window(name='Parts of two views', app_id='meltygui-relate-parts', width=1100, height=640)
def parts():
    fields(levels, left=40., top=70., width=250., height=ROW * len(levels) + 8.)
    bars(levels, name='bars', melty_window=True, initial={'left': 620., 'top': 60., 'width': 330., 'height': ROW * len(levels) + 8.})
    wires(levels, left=0., top=0.)
    ledger(levels, name='ledger', melty_window=True, initial={'left': 40., 'top': 330., 'width': 380., 'height': ROW * len(levels) + 16.})
    tap(levels, name='tap', melty_window=True, initial={'left': 400., 'top': 420., 'width': 300., 'height': 130.})
