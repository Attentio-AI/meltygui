"""A view error is drawn as a bubble and never raised: `failures` makes a test of the training-run
views fail on one. Use it with `pytestmark = pytest.mark.usefixtures('failures')`."""
import pytest


@pytest.fixture
def failures(monkeypatch):
    from meltygui.view.common import error_view
    seen = []
    monkeypatch.setattr(error_view, 'show_error', lambda message, *rest, **more: seen.append(message))
    yield seen
    assert not seen, seen
