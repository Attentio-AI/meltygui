"""The widget comparison must surface errors displayed inside a view."""
import pytest
from benchmark_widget_comparison import GROUPS, check, measure

from meltygui import gui


@gui
def broken(input_value: int):
    raise ValueError("missing row")


def test_failed_measurement():
    with pytest.raises(AssertionError, match="broken.*missing row"):
        measure(broken, 1)


def test_failed_preview(monkeypatch):
    monkeypatch.setitem(GROUPS, "Probe", lambda state: broken(1))
    with pytest.raises(AssertionError, match="broken.*missing row"):
        check("Probe", False)
