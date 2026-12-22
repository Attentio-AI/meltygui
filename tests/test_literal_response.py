"""examples/literal_response.py through a hidden window (reserved desktop)."""
import pytest
from editor_host import Host
from examples import literal_response as demo
from meltygui import Source, columns, gui

INSET = 8.  # ImGui's window padding, where Host puts its root view
TWINS = [(name, key) for name in ("LEFT", "RIGHT") for key in ("gain", "bias")]


@pytest.fixture
def host():
    source, seen = Source(demo.TEXT, "literal_sample.py"), {"runs": 0}

    @gui
    def app(input_value: object):
        with columns(("code", "properties")) as panes:
            with panes.cell("code"):
                a = demo.show(demo.code, input_value)
            with panes.cell("properties"):
                b = demo.show(demo.controls, input_value)
        demo.join(a, b)
        seen.update(sides=(a, b), runs=seen["runs"] + 1)

    host = Host(app, input_value=source, width=900., height=600.)
    host.source, host.seen = source, seen
    settle(host)
    yield host
    host.close()
    source.close()


def settle(host):
    host.source.settle()
    for _ in range(3):
        host.frame()


def at(host, side, path, across=.5):
    marks, (left, top, *_) = host.seen["sides"][side]
    x, y, right, bottom = dict(marks["plot"][0])[path]
    return INSET + left + x + (right - x)*across, INSET + top + (y + bottom)/2


def hot(host, side):
    return host.seen["sides"][side][0]["plot"][1]


@pytest.mark.parametrize("side", (0, 1))
def test_equal_literals_keep_their_own_match(host, side):
    for path in TWINS:
        host.frame(at(host, side, path))
        host.frame()
        assert hot(host, side) == path and hot(host, 1 - side) is None
        assert all(path in dict(marks["plot"][0]) for marks, _ in host.seen["sides"])


def test_the_match_survives_an_edit_of_the_control(host):
    path = "RIGHT", "bias"
    x, y = at(host, 1, path, .7)
    host.frame((x, y))
    host.frame((x, y), True)
    for step in range(1, 5):
        host.frame((x + 100*step, y), True)
        assert hot(host, 1) == path
    host.frame((x + 400, y), False)
    settle(host)
    value = host.source["RIGHT"]["bias"]
    assert value > 99 and [host.source[a][b] for a, b in TWINS[:3]] == [12]*3
    left, _, right, _ = dict(host.seen["sides"][0][0]["plot"][0])[path]
    twin = dict(host.seen["sides"][0][0]["plot"][0])["RIGHT", "gain"]
    assert (right - left)/(twin[2] - twin[0]) == len(str(value))/2      # the box follows the longer literal


def test_typing_above_moves_the_match_and_idle_runs_nothing(host):
    path = "LEFT", "gain"
    before = at(host, 0, path)
    host.source.splice(0, 0, "A = 1\n")
    settle(host)
    host.frame(at(host, 0, path))
    host.frame()
    assert at(host, 0, path)[1] > before[1] and hot(host, 0) == path
    host.source.splice(6, host.source.native.size, "LEFT = {")            # unfinished code
    settle(host)
    runs = host.seen["runs"]
    for _ in range(10):
        host.frame()
    assert host.seen["runs"] == runs
