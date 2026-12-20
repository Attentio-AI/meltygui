"""Find runs among many, shortlist several, and keep the shortlist while searching.

    _, chosen_names = draw_run_picker(chosen_names, options=runs)

`options` is a dict name -> floats, `input_value` the list of selected names, edited in place.
The search narrows the list only: a selected run stays selected, and the runs it hides from the
list wait as chips above it. A press on a row adds or removes its run; the x of a chip removes
it. A press never moves the list: the rows it shows carry their own tick. Levers: `SPARK` width of a row's curve, `CHECK` and `LIFT` of a row.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.chips_view import draw_chips
from meltygui.view.common.lines_view import draw_lines, hue
from meltygui.view.common.readout_view import cut
from meltygui.view.common.search_view import draw_search, match
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

SPARK = 72.0                    # width of the curve at a row's right end
CHECK = ''                     # Font Awesome check, in the box of a selected row
LIFT = 4.0                      # a row is this much higher than a text row
BOX = 12.0                      # side of a row's check box
GAP = 6.0                       # between the search, the chips and the list


@gui(cursor=mouse_cursor.HAND)
def run_row(input_value: str, values=(), selected=False, width=0.0, height=0.0, event=None):
    """One run: its check box, colour, name and curve. Returns (pressed, name)."""
    pressed = event.left_mouse_down()
    hot = event.is_hovered()
    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    if selected or hot:
        ink.add_rect_filled(0.0, 0.0, width, height, colors.select if selected else colors.on, ROUND)
    middle = height * 0.5
    ink.add_rect(PAD, middle - BOX * 0.5, PAD + BOX, middle + BOX * 0.5, colors.outline, 3.0, 0, 1.5)
    if selected:
        mark = imgui.core._box_text(CHECK)
        ink.add_text(PAD + (BOX - mark.x) * 0.5, middle - mark.y * 0.5, colors.caret, CHECK)
    if selected:                                # a run takes its colour when it is picked
        ink.add_circle_filled(PAD + BOX + 2.0 * PAD, middle, 4.0, hue(input_value))
    left = PAD + BOX + 3.0 * PAD + 4.0
    right = width - SPARK - 2.0 * PAD
    label = cut(input_value, right - left)
    text = imgui.core._box_text(label)
    ink.add_text(left, middle - text.y * 0.5, colors.caret if selected else colors.text, label)
    if right > left:
        draw_lines({input_value if selected else None: values}, name='spark', left=width - SPARK - PAD, top=2.0,
                   width=SPARK, height=height - 4.0)
    return pressed, input_value


@gui(scroll=True)
def run_list(input_value: list, options=None, query='', width=0.0, height=0.0):
    """The runs that match `query`, each a `run_row`. Returns (changed, selection)."""
    step = box_row() + LIFT
    changed = False
    shown = [name for name in options if match(query, name)]
    for at, name in enumerate(shown):
        selected = name in input_value
        pressed, _ = run_row(name, key=name, values=options[name], selected=selected,
                             left=0.0, top=at * step, width=width, height=step)
        if pressed:
            if selected:
                input_value.remove(name)
            else:
                input_value.append(name)
            changed = True
    return changed, input_value


@gui
def draw_run_picker(input_value: list, options=None, query='', width=0.0, height=0.0, draw_state=None):
    """Returns (changed, selection): the list of selected names, edited in place."""
    options = options or {}
    typed, query = draw_search(query, name='search')
    if typed:
        draw_state.query = query                # saved with the view: the search survives a restart
    imgui.dummy(0.0, GAP)
    hidden = [name for name in input_value if not match(query, name)]
    removed, kept = draw_chips(hidden, name='chips')
    if removed:
        input_value[:] = [name for name in input_value if name in kept or match(query, name)]
    if hidden:
        imgui.dummy(0.0, GAP)
    picked, _ = run_list(input_value, name='list', options=options, query=query, height=1e8)
    return removed or picked, input_value
