"""Which literal is which control: a view about the two stock views of an app that is not changed.

    .venv/bin/python examples/views_about_views_editor.py [file.py]

Runs examples/gui_editor_tree.py as it is, on a disposable copy of .essential/transfer/twin_keys.py
(`LEFT = {"gain": 12, "bias": 12}`, `RIGHT = {"gain": 12, "bias": 12}`: every control shows 12).
Open LEFT and RIGHT in the right pane. `which` ties each control to its literal in the code, in
one colour, before anything is edited. Drag a number on either side: the tie follows.

What `which` reads, all of it there without a change to either stock view:
- the tree's controls are parts keyed by their path (`control.key.parts == ('LEFT', 'gain')`),
- the editor's literals are parts keyed `(row, column)` inside its blocks,
- the source says where a path is written (`tree_span`): that joins the two.

The app's own delta would be this one call at the end of its root. Here it is attached from
outside instead (`AFTER`, the lever `@context_menu` uses), so the example file stays as it is.
"""
import runpy
import sys
from pathlib import Path

from meltygui import gui, imgui, shown
from meltygui.core.rendering.gui_prototype import AFTER
from meltygui.rust import draw_collection, draw_editor

HERE = Path(__file__).resolve().parent
# One colour per tie, in turn (extended sRGB, above white where the display has it).
TIES = ((1.30, 0.55, 0.15), (0.25, 0.80, 1.20), (1.10, 0.35, 0.75), (0.45, 1.05, 0.40), (1.15, 0.95, 0.20),
        (0.65, 0.50, 1.25))


def literals(editor):
    """{(line, column): part} of the literals the editor draws as controls of their own, from 0."""
    found = {}
    for block in editor.parts.get('pane', editor).parts.values():
        first = max(getattr(block.state, 'first', 1) or 1, 1) - 1
        for key, item in block.parts.items():
            if isinstance(key, tuple) and len(key) == 2 and isinstance(key[0], int):
                found[first + key[0], key[1]] = item
    return found


def written(scope, path):
    """(line, column) where the value at `path` of the scope a tree shows is written, or None."""
    try:
        source = scope.file
        tree = source.tree.tree
        entry, _, _ = tree.spot(tree.under(tuple(scope.key_path) + tuple(path[:-1])), path[-1])
        return tuple(source.native.tree_span(entry)[:2])
    except (KeyError, AttributeError, TypeError):
        return None


@gui(listen=(), through=True)
def which(editor, tree):
    """Paints over both: a view about views that covers the ones it reads is declared `through`."""
    editor, tree = shown(editor), shown(tree)
    if not (editor and tree):
        return
    code, ink = literals(editor), imgui.get_window_draw_list()
    order = {place: at for at, place in enumerate(sorted(code))}     # a literal keeps its colour as rows open and close
    clip, edge = editor.rect, tree.rect.left
    for control in tree.parts.values():
        place = written(tree.value, control.key.parts) if getattr(control.key, 'parts', None) else None
        literal = code.get(place)
        if literal is None:
            continue
        colour = TIES[order[place] % len(TIES)]
        here, there = literal.rect, control.rect
        if not (clip.top <= here.top and here.bottom <= clip.bottom and tree.rect.top <= there.top and there.bottom <= tree.rect.bottom):
            continue                                    # one end is scrolled out of its pane
        ink.add_rect_filled(here.left, here.bottom - 3.0, here.right, here.bottom - 1.0, colour)
        ink.add_rect_filled(there.left - 6.0, there.top + 2.0, there.left - 3.0, there.bottom - 2.0, colour)
        # The thread stops at the tree's edge: the row itself leads on to the control.
        middle, y = (here.right + edge) * 0.5, there.center[1]
        ink.add_bezier_cubic(here.right + 2.0, here.bottom - 2.0, middle, here.bottom - 2.0, middle, y, edge, y, (*colour, 0.55), 1.5)
        ink.add_rect_filled(edge, y - 2.0, edge + 4.0, y + 2.0, colour)


AFTER['__main__:app'] = lambda cache: which(draw_editor, draw_collection, left=0.0, top=0.0)
sys.argv[1:] = sys.argv[1:] or [str(HERE.parent / '.essential' / 'transfer' / 'twin_keys.py')]
runpy.run_path(str(HERE / 'gui_editor_tree.py'), run_name='__main__')
