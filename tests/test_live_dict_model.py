"""LiveDict ownership, live paths and the readers of shared computations."""
import gc
import pickle
import weakref

import pytest
from editor_host import Host

from meltygui import LiveDict, gui
from meltygui.rust import draw_any, draw_button
from meltygui.view.common.dict_view import Tree


def test_held_path_and_held_views():
    root = LiveDict({"a": {"b": {"id": 31}}})
    held = root["a"]["b"]
    keys, values, items = held.keys(), held.values(), held.items()
    ids = held.computed(lambda jobs, _: list(values))
    assert ids[0] == (31,)
    root["a"] = 0
    assert not held and not ids[0] and not keys
    with pytest.raises(KeyError):
        held["id"] = 10
    root["a"] = {"b": {"id": 72}}
    assert held is root["a"]["b"]
    assert ids[0] == (72,) and dict(items) == {"id": 72}
    del root["a"]
    gc.collect()
    root["a"] = {"b": {"id": 103}}
    assert ids[0] == (103,)


def test_ownership():
    original = {"id": 31, "tags": ["one", {"nested": [5]}]}
    data = LiveDict({"a": original})
    data["b"] = original
    original["tags"][1]["nested"].append(6)
    original["id"] = 72
    data["a"]["id"] = 9
    assert data["b"]["id"] == 31
    assert data["a"]["tags"][1]["nested"] == (5,)
    with pytest.raises(TypeError):
        data["a"]["tags"][1]["nested"] = 99
    data["a"]["tags"] += ("two",)
    assert len(data["a"]["tags"]) == 3
    with pytest.raises(TypeError):
        data["a"] = {"id": 2, "bad": bytearray(b"alpha")}
    assert data["a"]["id"] == 9
    extra = data.setdefault("extra", {})
    extra["job"] = 72
    assert data.pop("extra") == {"job": 72}
    assert not extra


def test_derived_ownership_and_purity():
    data = LiveDict({"n": 1})
    result = [{"numbers": [1]}]
    values = data.computed(lambda d, q: result)
    held = values["key"]
    result[0]["numbers"].append(2)
    assert values["key"] is held and held[0]["numbers"] == (1,)
    with pytest.raises(TypeError):
        held[0]["numbers"] = ()
    with pytest.raises(TypeError):
        data.computed(lambda d, q: object())[0]
    with pytest.raises(RuntimeError):
        data.computed(lambda d, q: d.update(n=2))[0]
    assert data["n"] == 1
    data["n"] = 3
    assert data["n"] == 3


def test_nested_hits_misses_and_unrelated_writes():
    root = LiveDict({"a": {"n": 1}, "b": {}})
    other = LiveDict()
    calls = []

    def inner(data, key):
        calls.append("inner")
        return data["a"][key] + other.get(key, 0)

    numbers = root.computed(inner)

    def outer(data, key):
        calls.append("outer")
        return numbers[key] * 2

    twice = root.computed(outer)
    assert numbers["n"] == 1 and twice["n"] == 2
    root["b"]["n"] = 3
    root["a"]["z"] = 4
    assert twice["n"] == 2 and calls == ["inner", "outer"]
    other["n"] = 2
    assert twice["n"] == 6
    root["a"]["n"] = 4
    assert twice["n"] == 12
    assert calls == ["inner", "outer", "outer", "inner", "outer", "inner"]


def test_failed_read_in_outer():
    data = LiveDict()
    numbers = data.computed(lambda d, k: d[k])

    def read(d, k):
        try:
            return numbers[k]
        except KeyError:
            return -1

    maybe = data.computed(read)
    assert maybe["x"] == -1
    data["x"] = 4
    assert maybe["x"] == 4


def test_presence_and_order_are_independent_of_values():
    data = LiveDict({"a": 1})
    calls = []

    def layout(source, key):
        calls.append(key)
        return key in source, list(source.keys())

    answers = data.computed(layout)
    assert answers is data.computed(layout)
    assert answers["a"] == (True, ("a",))
    data["a"] = 2
    assert answers["a"] == (True, ("a",)) and calls == ["a"]
    data["b"] = 3
    assert answers["a"] == (True, ("a", "b"))
    del data["a"]
    assert answers["a"] == (False, ("b",))


def test_eviction_keeps_outer_and_live_snapshots_current():
    source = LiveDict({"record": {"id": 31}})
    inner = source.computed(lambda d, key: d["record"]["id"] + key)
    outer = LiveDict().computed(lambda d, key: inner[key])
    assert outer[0] == 31
    for i in range(1, 20):
        assert inner[i] == 31 + i
    snapshot = source.computed(lambda d, k: d[k])["record"]
    source["record"]["id"] = 72
    assert snapshot["id"] == 31 and outer[0] == 72


def test_bounded_lifetime():
    data = LiveDict({"jobs": {}})
    held = weakref.ref(data["jobs"])
    del data["jobs"]
    gc.collect()
    assert held() is None
    calls = []

    def compute(d, k):
        calls.append(k)
        return k

    for i in range(16):
        assert data.computed(compute)[i] == i
    assert data.computed(compute)[15] == 15
    assert data.computed(compute)[0] == 0
    assert len(calls) == 17


def test_direct_and_derived_readers():
    data = LiveDict({"a": 31, "b": 49})
    selected = LiveDict({"key": "a"})
    numbers = data.computed(lambda d, key: d[key])
    result = data.computed(lambda d, key: numbers[key])
    assert result["a"] == 31
    seen = []

    @gui
    def read(input_value: str):
        key = selected["key"]
        seen.append((input_value, data[key] if input_value == "direct" else result[key]))

    @gui
    def pair(input_value=None):
        read("direct", width=100, height=30)
        read("cached", width=100, height=30)

    host = Host(pair, width=200, height=120)
    try:
        assert sorted(seen) == [("cached", 31), ("direct", 31)]
        data["b"] = 55
        host.frame()
        assert len(seen) == 2
        selected["key"] = "b"
        host.frame()
        assert sorted(seen[2:]) == [("cached", 55), ("direct", 55)]
        data["a"] = 72
        host.frame()
        assert len(seen) == 4
        data["b"] = 72
        host.frame()
        assert sorted(seen[4:]) == [("cached", 72), ("direct", 72)]
    finally:
        host.close()


def test_edit_from_sibling_and_clear():
    root = LiveDict({"slot": {"id": 31}})
    held = root["slot"]
    answers = held.computed(lambda d, k: d.get(k))
    seen = []

    @gui
    def read(input_value=None):
        seen.append(answers["id"])

    @gui
    def edit(input_value=None):
        root["slot"]["id"] = 72

    @gui
    def pair(input_value=None):
        read(height=30)
        edit(height=30)

    host = Host(pair, width=200, height=80)
    try:
        assert seen == [31] and not host.cache.executor.end_frame()
        host.frame()
        assert seen == [31, 72] and not host.cache.executor.end_frame()
        with pytest.raises(RuntimeError):
            root.computed(lambda d, k: d.clear())[0]
        root.clear()
        host.frame()
        assert not held and seen == [31, 72, None]
        root.update(slot={"id": 105})
        host.frame()
        assert seen[-1] == 105
    finally:
        host.close()


def test_unchanged_writes_and_type_changes():
    data = LiveDict({"id": 31, "row": (31, "Alpha"), "metadata": {"n": 2}})
    seen = []

    @gui
    def show(input_value=None):
        seen.append((data["id"], data["row"], data["metadata"]["n"]))

    host = Host(show, width=200, height=120)
    try:
        data["id"] = 31
        data["row"] = [31, "Alpha"]
        data["metadata"] = {"n": 2}
        host.frame()
        assert len(seen) == 1
        data["row"] = (31.0, "Alpha")
        host.frame()
        assert len(seen) == 2 and type(seen[-1][1][0]) is float
    finally:
        host.close()


def records():
    return {0: (31, "Alpha"), 1: (49, "Beta"),
            **{i: (10_000 + i, f"Job Z{i // 2}") for i in range(2, 10_000)}}


def find(data, query):
    return tuple(row for row in data.values() if query in row[1].casefold())


def test_many_matches():
    data = LiveDict(records())
    answers = data.computed(find)
    for query in ("j", "jo", "job", "job ", "job z"):
        result = answers[query]
        assert len(result) == 9998
        assert result is answers[query]


def test_two_finders():
    jobs = LiveDict(records())
    calls = []

    def search(data, query):
        calls.append(query)
        return find(data, query)

    answers = jobs.computed(search)
    visible = {}

    @gui
    def finder(input_value=None, side=0):
        visible[side] = answers["alpha"]
        number, label = visible[side][0]
        if draw_button(label)[0]:
            return True, number
        return False, input_value

    @gui
    def pair(input_value=None):
        first = finder(input_value, side=0, key=0, width=260, height=36, left=0, top=0)
        second = finder(input_value, side=1, key=1, width=260, height=36, left=270, top=0)
        return first if first[0] else second

    host = Host(pair, input_value=None, width=540, height=80)
    try:
        assert not host.cache.executor.end_frame()
        assert calls == ["alpha"]
        jobs[0] = (72, "Alpha")
        host.frame()
        assert not host.cache.executor.end_frame()
        assert calls == ["alpha", "alpha"]
        assert visible[0] is visible[1] and visible[0] == ((72, "Alpha"),)
        host.click(290, 9)
        assert host.arguments["input_value"] == 72
        for _ in range(5):
            host.frame(position=(-50, -50))
        runs = host.cache.executor.runs
        for _ in range(60):
            host.frame()
        assert runs == host.cache.executor.runs
    finally:
        host.close()


def test_save_keeps_data_without_readers_or_cached_functions():
    data = LiveDict({"part": {"cost": 10, "rows": [{"n": 2}]}})
    result = data.computed(lambda d, k: d["part"][k])
    assert result["cost"] == 10
    new = pickle.loads(pickle.dumps(data))
    assert new["part"]["rows"][0]["n"] == 2
    new["part"]["cost"] = 15
    assert new["part"]["cost"] == 15 and data["part"]["cost"] == 10


def test_inspector_follows_a_reordered_branch_even_with_the_same_keys():
    data = LiveDict({"records": {"a": 1, "b": 2}})
    tree = Tree()

    def keys():
        return [node.keys[i] for _, node, i in tree.rows.window(0, 10)]

    host = Host(draw_any, input_value=data, expand=2, tree=tree, width=300, height=150)
    try:
        host.frame()
        assert keys() == ["records", "a", "b"]
        data["records"] = {"b": 2, "a": 1}
        host.frame()
        assert keys() == ["records", "b", "a"]
        data["records"].clear()
        host.frame()
        assert keys() == ["records"]
    finally:
        host.close()
