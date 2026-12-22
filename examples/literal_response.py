"""Point at a literal or at its control and see the other one, then drag either. Run from the checkout with
.venv/bin/python examples/literal_response.py
"""
from bisect import bisect_left

from meltygui import LiveDict, Source, columns, gui, imgui, os_window
from meltygui.rust import draw_any, draw_editor
from meltygui.view.common.dict_view import pitch

TEXT = '''LEFT = {"gain": 12, "bias": 12}
RIGHT = {"gain": 12, "bias": 12}

LIMIT = 12

class Palette:
    size = 12
    offset = (0.5, 0.5, 0.5)


def normalize(n):
    return n / LIMIT
'''
INK = (.35, 1.25, 1.05)


def literals(branch, pane, height):
    """{key path: box} of the values written on the visible rows, in the editor's coordinates."""
    ed, (across, down) = pane.ed, pane.scroll
    first, last = ed.rows.line(int(down // ed.lh)), ed.rows.line(int((down + height) // ed.lh))
    found = {}

    def visit(branch):
        keys, spot = branch.keys(), branch.tree.spot
        # A class or function ends at its header here, so the one before the first in view can reach into it.
        start = bisect_left(keys, ed.doc.start(first), key=lambda key: spot(branch, key)[2])
        for i in range(max(start - 1, 0), len(keys)):
            _, low, high = spot(branch, keys[i])
            line = ed.doc.place(low)[0]
            if line > last:
                break
            if line >= first and not ed.rows.hidden(line):
                x, y = ed.where(low)
                end, stop = ed.doc.place(high)
                right = ed.x(line, stop if end == line else len(ed.doc.line(line)))
                found[(*branch.path, keys[i])] = x - across, y - down, max(right, x + ed.cw) - across, y - down + ed.lh
            value = branch[keys[i]]
            if hasattr(value, "tree"):
                visit(value)

    try:
        visit(branch)
    except (KeyError, IndexError):
        pass  # the code is mid-edit: the next reading runs this again
    return found


def rows(tree, top, width, height):
    """{key path: box} of the visible rows of a collection, in its own coordinates."""
    line = pitch()
    return {(*node.path, node.keys[i]): (0, row*line - top, width, (row + 1)*line - top)
            for row, node, i in tree.rows.window(int(top // line), int(height // line) + 2)}


def pick(boxes, event, hot):
    """The innermost box under the pointer. A drag keeps the one it started on."""
    if event.mouse_moved():
        under = [path for path, (x, y, right, bottom) in boxes.items()
                 if x <= event.x < right and y <= event.y < bottom]
        return max(under, key=len, default=None)
    return hot if event.is_hovered() else None


@gui(no_save=("marks", "hot"))
def code(input_value: object, marks: LiveDict, width, height, event, draw_state, hot=None):
    """The stock editor, publishing where each value is written."""
    changed, value, view = draw_editor(input_value, return_extras=True)
    boxes = literals(input_value.tree, view.state.pane, height)
    draw_state.hot = hot = pick(boxes, event, hot)
    marks["plot"] = tuple(boxes.items()), hot
    return changed, value


@gui(no_save=("marks", "hot"))
def controls(input_value: object, marks: LiveDict, width, height, event, draw_state, hot=None):
    """The stock inspector, publishing where each control is."""
    changed, value, view = draw_any(input_value, expand=2, return_extras=True)
    boxes = rows(view.tree, view.scroll_offset[1], width, height)
    draw_state.hot = hot = pick(boxes, event, hot)
    marks["plot"] = tuple(boxes.items()), hot
    return changed, value


def show(view, value):
    """Draw a publishing view. Returns its marks and where it is."""
    _, _, state = view(value, return_extras=True)
    return state.marks, (*imgui.get_item_rect_min(), *imgui.get_item_rect_max())


def join(a, b):
    """Box the hovered path on both sides and connect the boxes. A closed branch stands for what is in it
    and a pane's edge for what it cuts off."""
    (boxes, i), (others, j) = a[0]["plot"], b[0]["plot"]
    path, ends = j if i is None else i, []
    if path is None:
        return
    pen = imgui.get_window_draw_list()
    for found, (left, top, far, low) in ((dict(boxes), a[1]), (dict(others), b[1])):
        near = next((path[:n] for n in range(len(path), 0, -1) if path[:n] in found), None)
        if near is not None:
            x, y, right, bottom = found[near]
            box = min(left + x, far), max(top + y, top), min(left + right, far), min(top + bottom, low)
            pen.add_rect(*box, INK, 3, thickness=1.5)
            ends.append(box)
    if len(ends) == 2:
        (_, _, u, v), (p, top, _, bottom) = ends
        q = (top + bottom)/2
        pen.add_bezier_cubic(u, v, (u + p)/2, v, (u + p)/2, q, p, q, INK, 1.5)


if __name__ == "__main__":
    source = Source(TEXT, "literal_sample.py")

    @os_window(name="Literal response", app_id="meltygui-literal-response", width=1100, height=560)
    def app(split: list):
        with columns(("code", "properties"), sizes=split or (620, None)) as panes:
            with panes.cell("code"):
                a = show(code, source)
            with panes.cell("properties"):
                b = show(controls, source)
            split[:] = panes.sizes()
        join(a, b)
