"""The editor's undo steps, on the framework's undo stack.

The editor keeps no history of its own. Every edit becomes a `Step`, a
`Change` like any other view's, pushed on `UndoManager.stack`; Ctrl+Z is the
framework's hotkey, which pops the stack and has each change re-apply itself.
A step holds the splices of one command, never whole texts, so a keystroke in
a multi megabyte buffer records a few characters.

Typing folds into the step before it as IntelliJ merges commands: same
direction, at the run's caret edge (`edge`), until a new word starts
(`word_starts`). Importing this module loads the undo manager; `syntax.warm`
does that off the render thread.
"""
import time

from meltygui.core.rendering.core_decoration import Core
from meltygui.state.core_undo import Change, UndoManager


def edge(kind, pos, text, prev_end):
    """(edit_end, edge_char) of a typing run once a `kind` edit of `text`
    at offset `pos` joins it: the caret after the edit, and the last
    character typed in typing order (a Backspace run's first removed, a
    Delete run's last). A run's first delete reads as Backspace."""
    if kind == 'insert':
        return pos + len(text), text[-1]
    backspace = prev_end is None or pos + len(text) == prev_end
    return pos, (text[0] if backspace else text[-1])


def word_starts(run):
    """A new word starts inside `run` (a non-space right after whitespace):
    each word is its own undo step. `run` is the step's edge char and the new
    keystrokes in typing order."""
    return any(run[at - 1].isspace() and not run[at].isspace() for at in range(1, len(run)))


class Step(Change):
    """`parts` are (offset, old text, new text) in the order they were made;
    `before` and `after` the (caret, anchor) around them. `version` is the
    document version the step left: typing only folds into a step the
    document has not moved on from."""

    def __init__(self, ed, part, before, after, kind, group):
        low, old, new = part
        end, char = edge(kind, low, new or old, None) if kind else (None, '')
        super().__init__(ed, old, new, t=time.time(), direction=kind or 'replace', group_id=group,
                         frame=Core.melty.frame_count, edit_end=end, edge_char=char, sealed=kind is None)
        self.parts, self.before, self.after = [part], before, after
        self.version = ed.doc.version
        self.drag = None           # the offset of the token an inline widget is dragging

    @property
    def display_name(self):
        return 'text'

    def apply(self, undo):
        self.draw_state.replay(self, undo)


def typing(old, new):
    """'insert' or 'delete' for a keystroke-sized edit, None for a standalone one."""
    from meltygui.core.runtime.toggles import Toggles
    text = new or old
    if (old and new) or not text or '\n' in text or len(text) > Toggles.CodeEditor.undo_typing_max_chars:
        return None
    return 'insert' if new else 'delete'


def record(ed, low, old, new, before, after):
    """Put one splice of `ed`'s document on the undo stack: into the step of
    the running command, into the typing run before it, or as a new step."""
    stack, doc = UndoManager.stack, ed.doc
    top = stack.history[-1] if stack.history else None
    mine = isinstance(top, Step) and top.draw_state is ed and top.version == doc.version - 1
    stack.redo_stack.clear()
    if mine and top is ed.step:
        # A later splice of the same command: one step, never a typing run.
        if ed.dragging and top.drag == low == top.parts[-1][0]:
            # An inline widget dragging its token on: the step keeps the text the drag started from.
            top.parts[-1] = (low, top.parts[-1][1], new)
        else:
            top.parts.append((low, old, new))
        top.new, top.after, top.version, top.sealed = new, after, doc.version, True
        return
    kind = typing(old, new)
    if mine and kind and not top.sealed and top.direction == kind and len(top.parts) == 1:
        start, was, now = top.parts[0]
        text = new or old
        if kind == 'insert' and low == top.edit_end:
            part, typed = (start, was, now + text), text
        elif kind == 'delete' and low + len(text) == top.edit_end:      # Backspace
            part, typed = (low, text + was, now), text[::-1]
        elif kind == 'delete' and low == top.edit_end:                  # Delete key
            part, typed = (start, was + text, now), text
        else:
            part = None
        from meltygui.core.runtime.toggles import Toggles
        if part is not None and not (Toggles.CodeEditor.undo_word_steps and word_starts(top.edge_char + typed)):
            top.parts[0] = part
            top.edit_end, top.edge_char = edge(kind, low, text, top.edit_end)
            top.old, top.new, top.after, top.version = part[1], part[2], after, doc.version
            top.t, top.frame = time.time(), Core.melty.frame_count
            ed.step = top
            return
    # A new step. It joins the group of a change another view recorded for
    # the same user action (a frame or two ago: `UndoManager.GROUP_FRAME_WINDOW`).
    group = None
    if top is not None and Core.melty.frame_count - top.frame <= UndoManager.GROUP_FRAME_WINDOW:
        group = top.group_id
        for change in reversed(stack.history):
            if change.group_id != group:
                break
            if change.draw_state is ed:
                group = None
                break
    ed.step = Step(ed, (low, old, new), before, after, kind, stack.new_group_id() if group is None else group)
    if ed.dragging:
        ed.step.drag, ed.step.sealed = low, True
    stack.history.append(ed.step)


def rebase(source, low, high, size):
    """The text of `source` changed without a step (someone who is no
    editor replaced `text[low:high]` by `size` characters): move the offsets
    of the steps on that text that are still exact, newest first, and drop
    the ones the change reaches into, with every older one. Redone steps on
    the text go as well. The steps of every session on the source are meant."""
    stack = UndoManager.stack
    on = lambda change: isinstance(change, Step) and change.draw_state.source is source
    for group in list(stack.redo_stack):
        group[:] = [change for change in group if not on(change)]
        if not group:
            stack.redo_stack.remove(group)
    delta, lost = size - (high - low), False
    # A caret kept with a step stays on its character, like a session's own.
    moved = lambda carets: tuple(at + delta if at >= high else min(at, low + size) for at in carets)
    for change in [change for change in reversed(stack.history) if on(change)]:
        change.after = moved(change.after)
        for at in range(len(change.parts) - 1, -1, -1):
            start, old, new = change.parts[at]
            if lost:
                break
            if start + len(new) <= low:
                # The part is before the change: seen from before the part, the change sits elsewhere.
                low, high = low + len(old) - len(new), high + len(old) - len(new)
            elif start >= high:
                change.parts[at] = (start + delta, old, new)
            else:
                lost = True
        change.before = moved(change.before)
        if lost:
            stack.history.remove(change)
