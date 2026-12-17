"""`meltygui.inspection_gui(view)`: right click any `@gui` view to see and edit what its caller
passes it, in the code that determines it.

    @gui(width=None, height=None)
    def draw_inspection_popover(input_value: dict):
        return draw_any(input_value, expand=1, width=None, height=None)

    meltygui.inspection_gui(draw_inspection_popover)        # once, at module level

The view is an ordinary `@gui` view. It is handed an `Inputs` (model/inputs_model.py): a dict of the
clicked view's arguments whose writes go to the code and the running app.

The inspection is the surface's, not the clicked view's: no view is wrapped, given a step or run
again to host it.
- A right click (the router's release without travel, `ImGuiInput.right_click`) reaches
  `context_menu.click`, which calls `rows` here for the views from the hit one outward. Each view
  that has inputs is a row of the context menu, under the options of `@context_menu`, innermost first.
- The menu is declared by the surface (`Menu.node` 0, as for an immediate root), so it opens the
  same whether or not a view under the pointer has options. `Focus.over` tells the popup rules
  which view it was opened on: a popup under the pointer stays open with it.
- The registered view is the pane beside the menu (`pane`, called by `draw_context_menu`): open
  from the first frame for the innermost view, and for another view when its row is pressed.
- It lives while the menu does: a press outside or Escape ends it, and the `Inputs` go with `Menu`.

Cost: with a view registered a frame pays the router's look at the right button, as with any
`@context_menu` in the app; without one, one truth test of `VIEW`. Nothing is recorded per view.
A click reads the source of the functions on the way out (`Inputs`): see tests/benchmark_gui_inspection.py.

Levers: `VIEW` (the one registered view), `rows` (which views are listed and what a row is called),
`LEAST` and `MOST` (the pane's width), `CUT` and `fitting` (how a long key is shortened to fit it).
"""
# Levers: the pane is at least and at most this wide, and this far from the menu when it is below or above it.
LEAST, MOST = 240.0, 640.0
GAP = 2.0
# Lever: what stands where a key was cut to fit the pane (`fitting`).
CUT = '..'
# The registered view, at most one. Empty: no inspection.
VIEW = []
# The "view" the menu's inspection section belongs to: no node of any graph.
SECTION = -1


class Inspect:
    """A row of the context menu that shows the inputs of one view."""
    __slots__ = ('inputs', 'place')

    def __init__(self, inputs):
        self.inputs = inputs
        self.place = None           # where its pane stands since it opened: (left, top, width, room, held to it)


def inspection_gui(view):
    """Show `view` beside the context menu of every `@gui` view, with the clicked view's inputs as
    its value. `view` is a `@gui` function of a dict; None takes the inspection off again."""
    if view is not None and not getattr(view, '__gui__', False):
        raise TypeError('inspection_gui takes a @gui view of a dict')
    VIEW[:] = [] if view is None else [view]
    return view


def rows(cache, hit):
    """{label: Inspect} of the views from `hit` outward that have inputs: what a right click adds
    to the menu. A view is named as its function is; a second one of the same name is numbered."""
    import traceback
    from meltygui.model.inputs_model import Inputs
    records, parent = cache.records, cache.graph.parent
    fit = fitting(cache)
    found = {}
    node = hit
    while node:
        record = records.get(node)
        if record is not None:
            try:
                inputs = Inputs(cache, node, fit)
            except Exception:
                traceback.print_exc()       # a view whose code cannot be read is not listed, and the click goes on
                inputs = None
            if inputs:
                label, at = record[2].__name__, 1
                while label in found:
                    at += 1
                    label = f'{record[2].__name__} {at}'
                found[label] = Inspect(inputs)
        node = parent(node)
    return found


def fitting(cache):
    """How a key is cut to what the pane's key column shows in this window: fit(text, middle) is
    `text`, or as much of it as fits with `CUT` where the rest was. A place's label (`middle`)
    keeps its last part: `Look.me..['space']`. Asked once a click, so a key stays what it is
    while the pane is open."""
    import meltygui_imgui as imgui
    from meltygui.view.common.dict_view import ARROW, SPLIT
    from meltygui.view.common.value_view import PAD
    room = imgui.get_io().display_size[0] - cache.origin[0]
    budget = min(MOST, room) * SPLIT - ARROW - 2.0 * PAD

    def wide(text):
        return imgui.core._box_text(text).x

    def fit(text, middle=False):
        if wide(text) <= budget:
            return text
        tail = ''
        if middle:
            cut = max(text.rfind('.'), text.rfind('['))
            if cut > 0 and wide(CUT + text[cut:]) <= budget * 0.7:
                tail = text[cut:]
        low, high = 0, len(text) - len(tail)
        while low < high:
            half = (low + high + 1) // 2
            if wide(text[:half] + CUT + tail) <= budget:
                low = half
            else:
                high = half - 1
        return text[:low] + CUT + tail
    return fit


def pane(option, at, fresh, width, height, cache):
    """Declare the registered view as the pane of the menu row `at`: called by `draw_context_menu`
    (`width` by `height`) in its run. `fresh` opens it; the popup rules keep and close it.
    It stands right of the menu, else left of it, else below or above it, and never over the
    menu's rows. Where it stands is settled when it opens and kept while it is open, and it is
    placed by the flow, not by `left=` / `top=`: a popup placed by those is fitted into the surface
    each time it is declared anew (`RetainedGui._fit`), which moved a pane that had grown (a branch
    opened in it) up over the menu. It grows downwards as any wrapping popup does, and the window
    with it; above the menu it is held to the room it has there (`max_height`)."""
    import meltygui_imgui as imgui
    from meltygui.view.common.dict_view import ARROW, SPLIT, pitch
    from meltygui.view.common.value_view import PAD
    inputs = option.inputs
    if fresh or option.place is None:
        room, deep = imgui.get_io().display_size
        room, deep = room - cache.origin[0], deep - cache.origin[1]
        # As wide as its longest key needs beside a value: a wrapping popup would be laid out in the menu's width.
        longest = max(imgui.core._box_text(str(key)).x for key in inputs) + ARROW + 2.0 * PAD
        wide = min(max(longest / SPLIT, LEAST), MOST, room)
        tall = len(inputs) * pitch()                    # its rows with every branch shut
        x, y = cache.position(cache.current)            # (in the root's space, as `room` and `deep` are)
        below, above = deep - (y + height + GAP), y - GAP
        hold = False
        if x + width + wide <= room or x >= wide:
            # Beside the menu, from its top; moved up when it needs more than is below that.
            left = width if x + width + wide <= room else -wide
            top = min(0.0, max(deep - y - tall, -y))
            cap = deep - y - top
        elif below >= tall or below >= above:
            left, top, cap = min(max(0.0, -x), room - wide - x), height + GAP, below
        else:
            # Above the menu it stands on the menu's top edge: no taller than that, for as long as it is open.
            cap = min(tall, above)
            left, top, hold = min(max(0.0, -x), room - wide - x), -cap - GAP, True
        option.place = left, top, wide, max(cap, pitch()), hold
    left, top, wide, cap, hold = option.place
    # Placed by the flow (`left=None, top=None` at the cursor), which is not fitted into the surface.
    cursor = imgui.get_cursor_screen_pos()
    imgui.set_cursor_screen_pos((left, top))
    VIEW[0](inputs, key=at, popup=fresh, left=None, top=None, width=wide, **({'max_height': cap} if hold else {}))
    imgui.set_cursor_screen_pos(cursor)
