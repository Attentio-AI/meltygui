"""Ordinary Python calculations and retained interaction in local_response."""
import runpy

import pytest
from editor_host import Host

from examples import local_response as demo
from meltygui import embedded_imports


def test_flat_at_a_peak_is_different_from_unrelated():
    x = demo.replace(demo.SEED, 4, 0.)
    assert demo.sensitivity(demo.f, x, demo.f(x), 4) == pytest.approx(
        {2: -x[2], 3: 0., 4: -x[6]}, abs=1e-8)


@pytest.mark.parametrize("start", [demo.SEED, (0.,)*9])
def test_pull_at_zero_and_the_limits(start):
    for j in range(len(demo.f(start))):
        for target in (-1., -.4, .6, 2.):
            x = demo.pull(demo.f, start, j, target)
            assert demo.f(x)[j] == pytest.approx(target, abs=.005)
            assert all(abs(v) <= 1 for v in x)
            assert x[:j] == start[:j] and x[j+3:] == start[j+3:]


def test_hover_drag_reverse_resize_and_idle():
    calls = []

    def f(x):
        calls.append(x)
        return demo.f(x)

    host = Host(demo.response, input_value=demo.SEED, f=f, source=demo.levels, target=demo.profile,
                width=800, height=510)
    try:
        host.frame((220, 273))
        host.frame()
        before = len(calls)
        host.frame((600, 273))
        host.frame()
        assert len(calls) > before
        before = len(calls)
        host.frame()
        host.frame()
        assert len(calls) == before
        host.frame((600, 273), True)
        host.frame((616, 273), True)
        host.frame()
        assert demo.f(host.arguments["input_value"])[3] > demo.f(demo.SEED)[3] + .2
        host.frame((600, 273), True)
        host.frame((600, 273), False)
        host.frame()
        assert host.arguments["input_value"] == demo.SEED
        host.frame(width=740, height=430, resizing=True)
        host.frame()
        before = len(calls)
        for _ in range(6):
            host.frame()
        assert len(calls) == before
        assert host.frame(input_value=()) == (False, ())
    finally:
        host.close()


def test_short_window_root_settles(monkeypatch):
    with embedded_imports():
        app = runpy.run_path(demo.__file__, run_name="__main__")["app"]
    calls = []
    monkeypatch.setitem(app.__wrapped__.__globals__, "text", lambda *args: calls.append(args))
    host = Host(app, width=960, height=554)
    try:
        host.frame(width=720, height=450, resizing=True)
        host.frame()
        assert calls
        calls.clear()
        host.frame()
        assert not calls
    finally:
        host.close()
