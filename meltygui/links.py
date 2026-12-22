"""What `style(link=...)` takes: which things on screen are joined by ribbons.

    from meltygui import links, style

    with style(link=links.diff):
        draw_editor(old)
        draw_editor(new)

`same` joins the places that show one thing (the default: the thing under the pointer),
`diff` compares the views in its scope, `none` joins nothing. Call one for a variant:
`links.same(show='always')`, `links.diff(color=(1.2, 0.8, 0.2))`.
A type that is a part of something else says so with `linked_as`, a view that paints the
parts of its value itself with `Places` (core/styling/links.py).
"""
from meltygui.core.styling.links import AFTER, INSIDE, LINES, Places, Relation, diff, linked_as, none, rooted, same

__all__ = ['same', 'diff', 'none', 'Relation', 'Places', 'linked_as', 'rooted', 'LINES', 'AFTER', 'INSIDE']
