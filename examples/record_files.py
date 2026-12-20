"""Two finders on one live folder. Run .venv/bin/python examples/record_files.py.

Type Alpha, swap its ID, pick the result. Try Job Z4999 in both panes.
Direct does the same filter on each read. Shared keeps eight answers per folder.
Pass --pages to try independently cached 256-record pages with the same views.
"""
import os
import sys
from bisect import bisect_right
from collections.abc import MutableMapping
from functools import lru_cache
from itertools import accumulate
from pathlib import Path

if __name__ == "__main__":
    paged = "--pages" in sys.argv
    home = Path(__file__).resolve().parents[1] / ".venv" / ("record-pages" if paged else "record-files")
    for kind in ("STATE", "CACHE", "CONFIG", "DATA"):
        os.environ[f"XDG_{kind}_HOME"] = str(home / kind.lower())

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.core.rendering.gui_readers import Readers
from meltygui.rust import draw_button, draw_str, draw_tabs
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look


class Folder(MutableMapping):
    """Own nested dicts with immutable leaves. A held folder follows its path.

    Use on the render thread. Assign through the folder, including whole subtrees.
    A detached folder reads empty until the same path contains a dict again.
    """

    def __init__(self, data, parent=None):
        self._parent = parent
        self._children = {}
        self._files = {}
        self._readers = Readers()
        self._data = {}
        self._follow(data)

    def __getitem__(self, key):
        self._readers.note()
        return self._data[key]

    def __iter__(self):
        self._readers.note()
        return iter(self._data)

    def __len__(self):
        self._readers.note()
        return len(self._data)

    def values(self):
        self._readers.note()
        return self._data.values()

    def items(self):
        self._readers.note()
        return self._data.items()

    def _put(self, key, value):
        child = self._children.get(key)
        if isinstance(value, dict):
            if child is None:
                child = self._children[key] = Folder(value, self)
            else:
                child._follow(value)
            return child
        if child is not None:
            child._follow(None)
        return value

    def _follow(self, data):
        self._present = data is not None
        data = data or {}
        for key in self._children.keys() - data.keys():
            self._children[key]._follow(None)
        self._data.clear()
        self._data.update((k, self._put(k, v)) for k, v in data.items())
        self._invalidate()

    def __setitem__(self, key, value):
        if not self._present:
            raise KeyError(key)
        self._data[key] = self._put(key, value)
        self._changed()

    def __delitem__(self, key):
        del self._data[key]
        if key in self._children:
            self._children[key]._follow(None)
        self._changed()

    def _changed(self):
        branch = self
        while branch is not None:
            branch._invalidate()
            branch = branch._parent

    def _invalidate(self):
        for files in self._files.values():
            files.read.cache_clear()
        if self._readers.found:
            self._readers.wake()

    def files(self, compute, limit=8):
        """Virtual files indexed by argument. Compute a pure result from this subtree."""
        key = compute, limit
        if key not in self._files:
            self._files[key] = Files(self, compute, limit)
        return self._files[key]


class Files:
    def __init__(self, folder, compute, limit):
        self.folder = folder
        self.read = lru_cache(limit)(lambda key: compute(folder, key))

    def __getitem__(self, key):
        self.folder._readers.note()  # A hit must subscribe the second view too.
        return self.read(key)


def records():
    jobs = {0: (31, "Alpha"), 1: (49, "Beta")}
    for i in range(2, 10_000):
        jobs[i] = (10_000 + i if i in (31, 49, 72) else i, f"Job Z{i // 2}")
    return jobs


def find(jobs, query):
    if not query:
        return tuple(jobs.values())
    return tuple(row for row in jobs.values() if query in row[1].casefold())


def pages(jobs):
    groups = {}
    for slot, record in jobs.items():
        groups.setdefault(slot // 256, {})[slot] = record
    return groups


class PageMatches:
    """Index the pages by cumulative hit count. A changed page can shift every later row."""
    def __init__(self, parts):
        self.parts = tuple(parts)
        self.ends = tuple(accumulate(map(len, self.parts), initial=0))

    def __len__(self):
        return self.ends[-1]

    def __getitem__(self, at):
        if not 0 <= at < len(self):
            raise IndexError(at)
        page = bisect_right(self.ends, at) - 1
        return self.parts[page][at - self.ends[page]]


def find_pages(groups, query):
    return PageMatches(group.files(find)[query] for group in groups.values())


def scan_pages(groups, query):
    return PageMatches(find(group, query) for group in groups.values())


@gui
def row(input_value: str, number=0, selected=False, width=0., height=0., event=None):
    ink, colors = imgui.get_window_draw_list(), look(SLATE)
    if event.is_hovered() or selected:
        ink.add_rect_filled(0., 0., width, height, colors.select if selected else colors.on, ROUND)
    y = (height - imgui.core._box_text().y) / 2
    tag = f"#{number}"
    x = max(PAD, width - PAD - imgui.core._box_text(tag).x)
    ink.push_clip_rect(0., 0., max(PAD, x - PAD), height, True)
    ink.add_text(PAD, y, colors.caret, input_value)
    ink.pop_clip_rect()
    ink.add_text(x, y, colors.text if selected else colors.dim, tag)
    return event.left_mouse_clicked(), input_value


@gui(listen=())
def extent(input_value=None):
    imgui.dummy(1., 1.)


@gui(scroll=True, no_save=("options",))
def draw_list(input_value=None, options=(), width=0., height=0., scroll_offset=(0., 0.), event=None):
    event.scrolled()
    pitch = box_row()
    total = len(options) * pitch
    top = min(scroll_offset[1], max(0., total - height))
    first = max(0, int(top // pitch) - 2)
    last = min(len(options), int((top + height) // pitch) + 3)
    value = input_value
    for i in range(first, last):
        number, label = options[i]
        picked, _ = row(label, number=number, selected=number == input_value, key=number,
                        left=0., top=i * pitch, width=width, height=pitch)
        if picked:
            value = number
    if options:
        extent(left=0., top=total - 1., width=1., height=1.)
    return value != input_value, value


@gui(no_save=("options",))
def draw_finder(input_value=None, options=None, query="", draw_state=None):
    imgui.text("Find")
    imgui.same_line()
    changed, text = draw_str(query)
    if changed:
        draw_state.query = text
    matches = options[text.casefold()] if options is not None else ()
    count = len(matches)
    imgui.text_disabled(f"{count:,} matches" if count > 1 else "1 match" if count else "No matches")
    return draw_list(input_value, options=matches, **({"scroll_offset": (0., 0.)} if changed else {}))


@gui
def editor(input_value: Folder, selection=None):
    jobs = input_value["jobs"]
    if jobs:
        first = jobs[0] if paged else jobs
        number, label = first[0]
        other = 72 if number == 31 else 31
        swap, _ = draw_button(f"Swap #{number} to #{other}", width=None)
        imgui.same_line()
        clear, _ = draw_button("Empty", width=None)
        imgui.same_line()
        imgui.text("Label")
        imgui.same_line()
        edited, text = draw_str(label)
        if clear:
            Sample.first = None
            input_value["jobs"] = {}
        elif swap or edited:
            Sample.first = first[0] = (other if swap else number, text)
        return clear or (swap and selection == number), input_value
    if draw_button("Restore 10,000")[0]:
        Sample.first = (31, "Alpha")
        input_value["jobs"] = sample()
    return False, input_value


MODES = ("Shared", "Direct")


@gui
def toolbar(input_value: str, selection=None):
    changed, mode = draw_tabs(input_value, options=MODES, width=None)
    imgui.same_line()
    imgui.text("No selection" if selection is None else f"Picked #{selection}")
    if paged:
        imgui.same_line()
        imgui.text_disabled("256 rows per page")
    return changed, mode


if __name__ == "__main__":
    @save(str(home / "sample.pkl"))
    class Sample:
        first = (31, "Alpha")

    def sample():
        if Sample.first is None:
            return {}
        data = records()
        data[0] = Sample.first
        return pages(data) if paged else data

    data = Folder({"jobs": sample()})
    jobs = data["jobs"]
    sources = {"Shared": jobs.files(find_pages if paged else find),
               "Direct": jobs.files(scan_pages if paged else find, limit=0)}

    @os_window
    def record_files(split: list, selection=None, mode="Shared", draw_state=None):
        bar = box_row() + 16
        with rows(("mode", "edit", "search"), fixed=(bar, bar, None), padding=6) as layout:
            with layout.cell("mode"):
                changed, mode = toolbar(mode, selection=selection)
                if changed:
                    draw_state.mode = mode
            with layout.cell("edit"):
                reset, _ = editor(data, selection=selection)
                if reset:
                    draw_state.selection = selection = None
            with layout.cell("search"), columns(("First", "Second"), sizes=split or None, mins=156, padding=4) as panes:
                for side in ("First", "Second"):
                    with panes.cell(side):
                        changed, value = draw_finder(selection, options=sources[mode], key=side)
                        if changed:
                            draw_state.selection = value
                split[:] = panes.sizes()
