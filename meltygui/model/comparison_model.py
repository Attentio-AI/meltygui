"""Comparison: the line blocks that differ between two sources.

    changes = Comparison(Source(path, at='HEAD'), Source(path))   # hold it: the sources hold it weakly

While it lives, editors of the two texts in one window are joined by ribbons (core/rendering/links.py
finds it through `Source.models`: there is nothing to call in a frame). `changes.changes` is
[(tag, first, stop, first, stop)] in lines from 0: difflib's opcodes without the equal ones.

Lever: `work` (how lines are matched). It runs whole on a thread and reads both texts whole, without
giving way to frames: examples/links_cost_diff.py says what that costs on large texts.
"""
import threading


class Comparison:
    def __init__(self, before, after):
        self.files = tuple(getattr(source, 'file', source) for source in (before, after))
        self.versions, self.changes, self.busy = None, (), False
        for file in self.files:
            file.models.add(self)

    def feed(self):
        """A source moved on (`Source.tell`). The next presentation compares the versions: nothing to do."""

    def read(self, wake):
        """The changes last found. Texts that moved on since are compared on a thread, which calls `wake`."""
        versions = tuple(file.native.version for file in self.files)
        if versions != self.versions and not self.busy:
            self.busy = True
            threading.Thread(target=self.work, args=(versions, wake), name='source-comparison', daemon=True).start()
        return self.changes

    def work(self, versions, wake):
        from difflib import SequenceMatcher
        try:
            a, b = (file.native.texts(0, file.native.lines) for file in self.files)
            # (difflib's own heuristic keeps repeated lines such as blank ones from costing a square: leave it on.)
            found = SequenceMatcher(None, a, b).get_opcodes()
            self.changes, self.versions = [code for code in found if code[0] != 'equal'], versions
        finally:
            self.busy = False
        wake()
