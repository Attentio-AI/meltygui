"""Which literal is which control: a third view over the stock editor and its tree of values.

    .venv/bin/python examples/relate_editor_tree.py

This runs examples/gui_editor_tree.py as it is, on a sample where LEFT and RIGHT hold the same keys
and the same numbers, and draws `links(source)` over it. The view is given the source both stock
views are given and asks where each is drawn (`shown`): the tree's rows are its parts, named by
their keys, and the source says where each key's literal stands in the text.

Try: every control in sight has a faint wire to its literal. Point at a control, or put the caret
in a literal, and that one lights up: four controls show 12 and each goes to its own 12. Open LEFT
and RIGHT (the arrows in the tree) to see their items. Then drag or type one number: only its
literal changes, and the wires stay on their keys. The pointer still works everywhere: the view
only paints, and a view that only paints takes nothing from the views under it.

What it costs the app: nothing here (the last line hangs the view on the stock root). In an app's
own code it is one call after the others: `links(source, left=0., top=0.)`.
"""
import runpy
import sys
from pathlib import Path

from meltygui import gui, imgui, shown, shows
from meltygui.core.rendering.gui_prototype import AFTER, _renderer_name
from meltygui.rust import draw_collection, draw_editor

FAINT, LIT = (.55, .7, 1., .28), (1., .78, .25, 1.)     # every connection in sight, and the one pointed at
PIECES = 24                                              # pieces a wire's curve is drawn in


def literal(tree, path):
    """(line, column, last line, end column) of the literal under the keys `path`, or None when the code lost it."""
    try:
        for key in path[:-1]:
            tree = tree[key]
        return tree.where(path[-1])
    except (KeyError, TypeError, AttributeError):
        return None


def wire(dl, start, end, color, thick):
    """A curve that leaves `start` and arrives at `end` level."""
    ease = [(part / PIECES) ** 2 * (3 - 2 * part / PIECES) for part in range(PIECES + 1)]
    dl.add_polyline([(start[0] + (end[0] - start[0]) * part / PIECES, start[1] + (end[1] - start[1]) * ease[part])
                     for part in range(PIECES + 1)], color, 0, thick)


@gui(listen=())
def links(input_value, width=0., height=0.):
    """A wire from each control of the tree in sight to its literal in the editor; the one the pointer or the caret
    is on is lit. `input_value`: the source both views show."""
    editors, trees = shown(input_value, draw_editor), shown(input_value, draw_collection)
    pane = editors[0].state.pane if editors else None
    if pane is None or not trees:
        return
    editor, tree, code = editors[0], trees[0], input_value.tree
    # The literal of every control in sight, by the keys that lead to it: never by its value.
    spans = {path: span for path in tree.parts() if (span := literal(code, path)) is not None}
    line, column = pane.caret
    held = [path for path, span in spans.items() if (span[0], span[1]) <= (line - 1, column) <= (span[2], span[3])]
    lit = tree.pointed if tree.pointed in spans else max(held, key=len, default=None)
    dl, lh, cw = imgui.get_window_draw_list(), pane.line_height, pane.char_width
    low, high = editor.top, editor.top + editor.height
    for path, part in sorted(tree.parts().items(), key=lambda item: item[0] == lit):
        if path not in spans or not tree.top <= part.top + part.height * .5 <= tree.top + tree.height:
            continue
        first, start, last, end = spans[path]
        x, y = pane.x(first + 1, start), pane.y(first + 1)
        if x is None or y is None:
            continue
        color, thick = (LIT, 2.) if path == lit else (FAINT, 1.)
        box = editor.left + x, editor.top + y, editor.left + x + (end - start if last == first else 1) * cw, editor.top + y + lh
        folded = pane.line(pane.row(first + 1)) != first + 1       # inside a closed fold: the wire goes to the fold's row
        if low <= box[1] and box[3] <= high and not folded:
            dl.add_rect(box[0] - 2, box[1], box[2] + 2, box[3], color, 3., 0, thick)
            shows(path, box[0], box[1], box[2] - box[0], lh)        # (what this view drew, for a view that relates it)
        if path == lit:
            dl.add_rect(part.left - 2, part.top - 1, part.left + part.width + 2, part.top + part.height + 1, color, 3., 0, thick)
        # (A literal out of sight: the wire goes to the editor's edge it is past.)
        wire(dl, (box[2] + 2, min(max(box[1] + lh * .5, low), high)), (part.left - 2, part.top + part.height * .5), color, thick)


HERE = Path(__file__).parent
sys.argv[1:] = [str(HERE / 'relate_editor_tree_sample.py')]
stock = runpy.run_path(str(HERE / 'gui_editor_tree.py'))                # the stock example, as it is
AFTER[_renderer_name(stock['app'].__gui_definition__[0])] = lambda cache: links(stock['source'], left=0., top=0.)
