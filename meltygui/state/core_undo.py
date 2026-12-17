"""The framework's undo timeline: Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y (core/melty.py hotkeys).

A view pushes `Change` subclasses on `UndoManager.stack`; each re-applies
itself (`apply`), so the stack never inspects change kinds. Changes from one
user action share a `group_id` and undo as a unit. The native editor's steps
are editor/history.py. To add another timeline, make an `UndoStack` and wire
something to its `undo()` / `redo()`.
"""
import collections


class Change:
    """One recorded edit: a target moving from `old` to `new`. `t` is the
    wall clock time of the last edit folded in; `direction` 'insert',
    'delete', 'replace' or None. A typing run also keeps `edit_end` (where
    the run's caret edge is) and `edge_char` (the last character typed, in
    typing order). `sealed` closes the change to further folding: an
    undo / redo seals the top group (`UndoStack.seal_top`). `frame` is the
    frame the change last touched, which decides group membership."""

    def __init__(self, draw_state, old, new, t=0.0, direction=None, group_id=0, frame=0,
                 edit_end=None, edge_char='', sealed=False):
        self.draw_state = draw_state     # the target that re-applies the change (an `Editor` for a text step)
        self.old, self.new = old, new
        self.t = t
        self.direction = direction
        self.edit_end = edit_end
        self.edge_char = edge_char
        self.sealed = sealed
        self.group_id = group_id
        self.frame = frame

    @property
    def display_name(self):
        return getattr(self.draw_state, 'name', None) or '?'

    def apply(self, undo):
        """Re-apply one side: `old` on undo, `new` on redo. Every change kind says how."""
        raise NotImplementedError


class UndoStack:
    """One independent undo/redo timeline of `Change`s, grouped by `group_id`."""

    def __init__(self, name, maxlen=128):
        self.name = name
        self.history = collections.deque(maxlen=maxlen)
        # undo() moves a popped group here; redo() moves it back. A fresh push clears it.
        self.redo_stack = collections.deque(maxlen=maxlen)
        self._next_group_id = 0

    def new_group_id(self):
        self._next_group_id += 1
        return self._next_group_id

    def push(self, change):
        self.redo_stack.clear()
        self.history.append(change)

    def can_undo(self):
        return bool(self.history)

    def can_redo(self):
        return bool(self.redo_stack)

    def _pop_group(self):
        """Pop the newest group (the trailing changes sharing its group_id), newest first."""
        if not self.history:
            return []
        gid = self.history[-1].group_id
        group = []
        while self.history and self.history[-1].group_id == gid:
            group.append(self.history.pop())
        return group

    def seal_top(self):
        """Close the newest group to further folding: after an undo / redo the
        next keystroke is a fresh step, never a continuation of the one the
        replay exposed (IntelliJ flushes its command merger the same way)."""
        if not self.history:
            return
        gid = self.history[-1].group_id
        for change in reversed(self.history):
            if change.group_id != gid:
                break
            change.sealed = True

    def undo(self):
        group = self._pop_group()
        if not group:
            return
        self.redo_stack.append(group)
        for change in group:
            change.apply(undo=True)
        self.seal_top()

    def redo(self):
        if not self.redo_stack:
            return
        group = self.redo_stack.pop()
        for change in reversed(group):   # the original append order
            self.history.append(change)
        # Replayed in recorded order: two changes of one group on the same
        # target end where the later one left it.
        for change in reversed(group):
            change.apply(undo=False)
        self.seal_top()


class UndoManager:
    """The edit timeline. Lever: `MAX_HISTORY` steps kept."""
    MAX_HISTORY = 128
    stack = UndoStack('edits', maxlen=MAX_HISTORY)
    # Changes whose frames are within this many frames of the previous one
    # join its group: one user action seen by several views undoes as one.
    GROUP_FRAME_WINDOW = 2

    @classmethod
    def undo(cls):
        cls.stack.undo()

    @classmethod
    def redo(cls):
        cls.stack.redo()
