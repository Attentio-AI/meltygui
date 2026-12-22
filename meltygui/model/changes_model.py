"""`Changes`: what differs between two sources, as pairs of spans. Experimental (links between views).

    changes = Changes(old, new)          # two `Source`s, held by the app
    link(changes)                        # in a view's body: ribbons between whatever shows the two

It knows nothing of a view. `pairs()` names each changed run of lines in both texts:

    ('changed', (old, Span), (new, Span))    lines that read differently
    ('removed', (old, Span), (new, Span))    lines only the old text has: the new span is the empty one where they were
    ('added',   (old, Span), (new, Span))    lines only the new text has

A span holds whole lines, by character offset. Whoever shows a text places them (an editor: its
rows), so the same pairs serve any two views of the two sources (core/rendering/gui_render.py).

Cost: the lines are compared when either text's version moved, never on a frame that only draws.
Each comparison copies both texts: fine for files, not for a 100,000 line log (Not here yet: a
comparison off the render thread, moved lines, changes inside a line).
"""
from difflib import SequenceMatcher

from meltygui.core.rendering.named import Span

KINDS = {'replace': 'changed', 'delete': 'removed', 'insert': 'added'}


def starts(lines):
    """The offset each line starts at, and the one after the last."""
    found, at = [], 0
    for line in lines:
        found.append(at)
        at += len(line)
    found.append(at)
    return found


class Changes:
    def __init__(self, old, new):
        # (A `Scope`, the code of a class or a path, is shown by its file's text: `Source(path)`.)
        self.old, self.new = getattr(old, 'file', old), getattr(new, 'file', new)
        self.seen = None           # the two versions the pairs were found for
        self.found = ()

    def pairs(self):
        old, new = self.old, self.new
        seen = (old.head, new.head, old.native.size, new.native.size)
        if seen != self.seen:
            self.seen = seen
            before, after = old.text.splitlines(True), new.text.splitlines(True)
            low, high = starts(before), starts(after)
            self.found = tuple(
                (KINDS[tag], (old, Span(low[a], low[b])), (new, Span(high[c], high[d])))
                for tag, a, b, c, d in SequenceMatcher(None, before, after, autojunk=False).get_opcodes()
                if tag != 'equal')
        return self.found
