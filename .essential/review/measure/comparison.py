"""Two independent stock panes for checking the scroll trial."""
from meltygui import Source, gui, columns, os_window
from meltygui.rust import draw_editor
from scroll_sample import revisions


left, right = (Source(s, n) for s, n in zip(revisions(), ('left.py', 'right.py')))


@os_window
def independent():
    with columns(("a", "b"), padding=32) as pair:
        with pair.cell("a"):
            draw_editor(left, name="old")
        with pair.cell("b"):
            draw_editor(right, name="new")
