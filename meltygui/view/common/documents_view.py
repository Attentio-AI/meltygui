"""Documents: open notes as tabs over the active note's full text, read only.

    changed, Notes.open = draw_documents(Notes.open, options=IDS, label=title, content=text)

`options` are the notes' IDs, `label(id)` a tab's title, `content(id)` the note's text. The value is
the active ID; a tab press returns another. With no value (or one not in `options`) the first is active.

- The tabs are `draw_tabs`, the text `draw_editor` read only (no numbers, no code tints): any length
  costs the same, it selects and copies, Ctrl+F finds. Each note is its own editor (`key=id`), so a
  note keeps its scroll and selection while another is shown.
- Keep `options`, `label` and `content` module constants: a new object each run is a new argument.

The levers: `READER` the editor's arguments, `active` which note an unknown value shows.
"""
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.editor_view import draw_editor
from meltygui.view.common.tabs_view import current, draw_tabs

READER = dict(editable=False, line_numbers=False, language=None, widgets=False, scopes=False,
              fold_defaults=False, complete=False)


def active(options, value):
    """The ID shown: `value` when it is one of `options`, else the first; None with no options."""
    at = current(options, value)
    if at >= 0:
        return options[at]
    return options[0] if options else None


@gui
def draw_documents(input_value=None, options=(), label=str, content=str, width=0.0, height=0.0, canvas=None):
    """Returns (True, id) in the run another note is picked, or when `input_value` was not a note."""
    shown = active(options, input_value)
    picked, shown = draw_tabs(shown, name='tabs', options=options, label=label, width=width)
    if shown is not None:
        text = None if canvas.height is None else 1e8
        draw_editor(content(shown), name='text', key=shown, width=width, height=text, **READER)
    return picked or shown is not input_value, shown
