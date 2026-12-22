"""Equal literals keep their own controls: pairs come from key paths, never from the values."""
import pytest

from editor_host import Host
from examples.literal_pairs import Links, control_ports, literal_pairs, literal_ports
from meltygui.editor import syntax
from meltygui.model.source_model import Source

TEXT = '''LEFT = {"gain": 12, "bias": 12}
RIGHT = {"gain": 12, "bias": 12}

LIMIT = 12


def normalize(n):
    return n / LIMIT
'''
PAIRS = [("LEFT", "gain"), ("LEFT", "bias"), ("RIGHT", "gain"), ("RIGHT", "bias"), ("LIMIT",)]


@pytest.fixture
def show():
    syntax.tools()
    hosts = []

    def make(text=TEXT):
        links = Links(Source(text, "twins.py"))
        host = Host(lambda: literal_pairs(links, stamp=links.stamp(), width=1000., height=500.))
        host.links = links
        hosts.append(host)
        settle(host)
        return host
    yield make
    for host in hosts:
        host.close()
        host.links.source.close()


def settle(host):
    host.links.source.settle()
    for _ in range(4):
        host.frame()


def node(host, name):
    return next(n for n, record in host.cache.records.items() if record[2].__name__ == name)


def ends(host):
    """({path: point}, {path: point}) of both ends of the traces, on the window."""
    cache, links = host.cache, host.links
    x, y = cache.position(node(host, "traces"))
    peer = node(host, "draw_collection")
    width = cache.position(peer)[0] - x
    return ({path: (x + 1, y + at) for path, at in literal_ports(links, links.code.pane, 9999)},
            {path: (x + width - 1, y + at) for path, at in control_ports(peer, links.rows, cache, 9999)})


def test_every_end_names_its_own_pair_and_a_click_selects_that_literal(show):
    host = show()
    left, right = ends(host)
    assert list(host.links.found) == PAIRS
    assert len({y for _, y in left.values()}) == len(PAIRS), "literals on one line have ports of their own"
    for path in PAIRS:
        for point in (left[path], right[path]):
            host.frame((-100, -100))
            host.frame(point)
            host.frame()
            assert host.links.active == path
        host.click(*right[path])
        host.frame()
        doc = host.links.code.editor.doc
        line, column = doc.place(min(doc.caret, doc.anchor))
        assert (line, column) == host.links.found[path][2][:2]
        assert abs(doc.caret - doc.anchor) == 2


def test_an_edit_of_one_twin_keeps_all_pairs(show):
    host = show()
    branch, key, _ = host.links.found["RIGHT", "gain"]
    branch[key] = 12345
    settle(host)
    assert host.links.source.text.splitlines()[:2] == ['LEFT = {"gain": 12, "bias": 12}',
                                                       'RIGHT = {"gain": 12345, "bias": 12}']
    assert list(host.links.found) == PAIRS
    left, _ = ends(host)
    host.frame(left["RIGHT", "bias"])
    host.frame()
    assert host.links.active == ("RIGHT", "bias")


def test_scroll_and_fold_move_the_traces_and_idle_runs_nothing(show):
    host = show("\n".join(f"v{n} = 12" for n in range(80)))
    cache, traces = host.cache, node(host, "traces")
    runs = lambda: {n: cache.graph.info(n)["executions"] for n in cache.records}
    before, count = ends(host), runs()
    for _ in range(5):
        host.frame()
    assert runs() == count
    host.frame((60., 60.), wheel=-3.)
    settle(host)
    assert ends(host)[0] != before[0] and ends(host)[1] == before[1]
    assert runs()[traces] > count[traces]

    host = show()
    chevron = next(n for n, record in host.cache.records.items() if record[2].__name__ == "branch")
    x, y = host.cache.position(chevron)
    host.click(x + 5., y + 8.)
    settle(host)
    left, right = ends(host)
    assert ("LEFT", "gain") in left and ("LEFT", "gain") not in right and ("RIGHT", "gain") in right
    host.frame(right["RIGHT", "gain"])
    host.frame()
    assert host.links.active == ("RIGHT", "gain"), "the traces moved with the rows"


def test_a_repeated_key_leaves_one_control_and_no_guess(show):
    """The counterexample: the inspector shows such a dict as one text field, so neither 12 has a control."""
    host = show('TWICE = {"gain": 12, "gain": 12}\n')
    left, right = ends(host)
    assert not left and list(right) == [("TWICE",)]
