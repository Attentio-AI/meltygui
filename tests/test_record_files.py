"""Run with .venv/bin/python -m pytest -qs tests/test_record_files.py on a reserved desktop."""
from statistics import median, quantiles
from time import perf_counter

import pytest
from editor_host import Host as EditorHost
from OpenGL import GL

from examples.record_files import (
    Folder,
    draw_finder,
    draw_list,
    find,
    find_pages,
    pages,
    records,
    row,
)
from meltygui import gui
from meltygui.core.windowing import window_constants as keys
from meltygui.view.common.value_view import box_row


class Host(EditorHost):
    def frame(self, *args, **kwargs):
        result = super().frame(*args, **kwargs)
        assert not self.cache.executor.end_frame()
        return result


def test_held_path():
    original = {0: (31, "Alpha"), 1: (49, "Beta")}
    root = Folder({"a": {"b": original}, "other": {}})
    held = root["a"]["b"]
    files = held.files(find)
    answer = files["alpha"]
    assert answer == ((31, "Alpha"),)
    root["other"][0] = 1
    assert held.files(find)["alpha"] is answer
    held[0] = (72, "Alpha")
    assert files["alpha"] == ((72, "Alpha"),)
    del root["a"]
    assert not held and not files["alpha"]
    with pytest.raises(KeyError):
        held[0] = (31, "Alpha")
    root["a"] = {"b": original}
    assert root["a"]["b"] is held and files["alpha"] == answer
    for i in range(12):
        assert files[str(i)] == ()
    assert files.read.cache_info().currsize == 8


def nodes(host, view):
    return [n for n, r in host.cache.records.items() if r[2] is view.__gui_definition__[0]]


def idle(host):
    for _ in range(5):
        host.frame(position=(-20, -20))
    before = host.cache.executor.runs
    for _ in range(60):
        host.frame()
    return host.cache.executor.runs - before


@pytest.mark.parametrize("limit", [0, 8])
def test_pick(limit):
    root = Folder({"jobs": {0: (31, "Alpha"), 1: (49, "Beta")}})
    jobs = root["jobs"]
    files = jobs.files(find, limit)
    host = Host(draw_finder, input_value=None, options=files, left=0, top=0, width=280, height=200)
    try:
        host.click(94, 9)
        host.frame(text="Alpha")
        host.frame()
        assert host.cache.states[nodes(host, draw_finder)[0]].query == "Alpha"
        jobs[0] = (72, "Alpha")
        host.cache.invalidate(jobs)
        host.frame()
        top = host.cache.position(nodes(host, draw_list)[0])[1]
        host.click(20, top + 8)
        assert host.arguments["input_value"] == 72
        root["jobs"] = {}
        host.frame()
        root["jobs"] = {0: (103, "Alpha"), 1: (104, "Alpha")}
        host.frame()
        host.click(20, top + box_row() + 8)
        assert host.arguments["input_value"] == 104
        for w in (300, 210, 150, 210, 300):
            host.frame(width=w, resizing=True)
            host.frame()
            assert host.cache.graph.rect(nodes(host, draw_list)[0])[2] == w
        assert idle(host) == 0
    finally:
        host.close()


def test_standalone_list():
    source = Folder({0: (31, "Alpha"), 1: (49, "Beta")})
    files = source.files(find)

    @gui
    def choices(input_value=None):
        return draw_list(input_value, options=files["alpha"])

    host = Host(choices, input_value=None, width=280, height=200)
    try:
        source[0] = (72, "Alpha")
        host.frame()
        host.click(18, 9)
        assert host.arguments["input_value"] == 72
        assert idle(host) == 0
    finally:
        host.close()


def measure(label, values):
    print(f"{label} ms median/p95 {median(values):.3f}/{quantiles(values, n=20)[18]:.3f}")


def timed(fn, *args, **kwargs):
    start = perf_counter()
    fn(*args, **kwargs)
    return (perf_counter() - start) * 1000


@pytest.mark.parametrize("limit", [0, 8])
def test_input(limit):
    files = Folder(records()).files(find, limit)
    host = Host(draw_finder, input_value=None, options=files, left=0, top=0, width=300, height=220)
    try:
        print("limit", limit, GL.glGetString(GL.GL_RENDERER).decode())
        host.click(95, 10)
        typing, repeat = [], []
        for _ in range(5):
            files.read.cache_clear()
            for letter in "Job Z49":
                typing.append(timed(host.frame, text=letter))
            for _ in range(7):
                repeat.append(timed(host.frame, keys=[(keys.KEY_BACKSPACE, 0)]))
        measure("typing", typing)
        measure("backspace", repeat)
        assert not host.cache.states[nodes(host, draw_finder)[0]].query
        host.frame(text="Job")
        host.frame()
        before = files.read.cache_info()
        measure("wheel", [timed(host.frame, position=(18, 104), wheel=-1.) for _ in range(50)])
        assert host.cache.states[nodes(host, draw_list)[0]].scroll_offset[1] > 1000
        assert files.read.cache_info() == before
        host.click(180, 10)
        host.frame(text=" Z4999")
        host.frame()
        top = host.cache.position(nodes(host, draw_list)[0])[1]
        assert host.cache.states[nodes(host, draw_finder)[0]].query == "Job Z4999"
        assert host.cache.states[nodes(host, draw_list)[0]].options == ((9998, "Job Z4999"), (9999, "Job Z4999"))
        cost = []
        for i in range(30):
            cost.append(timed(host.click, 20, top + box_row() * (i % 2 + .5)))
            assert host.arguments["input_value"] == 9998 + i % 2
        measure("pick (press and release)", cost)
        assert idle(host) == 0
    finally:
        host.close()


@pytest.mark.parametrize("limit, paged", [(0, False), (8, False), (8, True)])
def test_two_readers(limit, paged):
    jobs = Folder(pages(records()) if paged else records())
    first = jobs[0] if paged else jobs
    files = jobs.files(find_pages if paged else find, limit)
    reads = []

    @gui
    def pair(input_value=None):
        for i in range(2):
            draw_finder(None, options=files, query="Alpha", key=i, width=260, height=200, left=i * 270, top=0)

    host = Host(pair, width=540, height=200)
    try:
        assert len(jobs._readers.found) == 2
        assert files.read.cache_info().misses == (1 if limit else 2)

        def edit(number):
            first[0] = (number, "Alpha")
            host.frame()

        for i in range(40):
            number = 31 if i % 2 else 72
            reads.append(timed(edit, number))
            assert all(tuple(host.cache.states[n].options) == ((number, "Alpha"),) for n in nodes(host, draw_list))
            assert len(nodes(host, draw_list)) == 2
            assert files.read.cache_info().misses == (1 if limit else 2)
        measure(f"edit with two readers, limit {limit}, paged {paged}", reads)
        if paged:
            assert jobs[1].files(find).read.cache_info().hits == 40
            assert first.files(find).read.cache_info().misses == 1
        assert idle(host) == 0
    finally:
        host.close()


@gui(scroll=True)
def all_rows(input_value=None, options=(), width=0.):
    pitch = box_row()
    for i, (number, label) in enumerate(options):
        row(label, number=number, key=number, left=0., top=i * pitch, width=width, height=pitch)


def test_page_edges():
    groups = Folder(pages(records()))
    files = groups.files(find_pages)
    assert files[""][256] == (256, "Job Z128")
    assert tuple(files["job z4999"]) == ((9998, "Job Z4999"), (9999, "Job Z4999"))
    groups[0][0] = (72, "Job Z4999")
    assert tuple(files["job z4999"]) == ((72, "Job Z4999"), (9998, "Job Z4999"), (9999, "Job Z4999"))
    del groups[0]
    assert files[""][0] == (256, "Job Z128")


def test_declarations():
    options = tuple(records().values())
    for view in (draw_list, all_rows):
        start = perf_counter()
        host = Host(view, options=options, left=0, top=0, width=300, height=220)
        try:
            count = len(nodes(host, row))
            print(view.__name__, count, "declared, mount ms", round((perf_counter() - start) * 1000, 3))
            assert count == 10_000 if view is all_rows else 0 < count < 20
            fresh = [tuple(iter(options)) for _ in range(5)]
            costs = [timed(host.frame, options=result) for result in fresh]
            print(view.__name__, "same rows, fresh tuple, median ms", round(median(costs), 3))
            assert idle(host) == 0
        finally:
            host.close()
