"""`draw_brush` (view/common/brush_view.py): the curves of the whole history under a span that a left drag edits.

The app is one brush, 400 x 60 at (10, 10), over 1000 steps, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common.brush_view import draw_brush

LEFT, TOP, WIDE, HIGH = 10.0, 10.0, 400.0, 60.0
SERIES = {'a': tuple(float(i % 97) for i in range(1000)), 'b': tuple(float('nan') if i > 900 else i for i in range(1000))}


def app(input_value=None, series=SERIES):
    return draw_brush(input_value, series=series, name='brush', left=LEFT, top=TOP, width=WIDE, height=HIGH)


@pytest.fixture
def host():
    made = []

    def make(span=None, **arguments):
        made.append(Host(app, input_value=span, **arguments))
        return made[-1]
    yield make
    for each in made:
        each.close()


def x(step):
    return LEFT + (step + 0.5) / 1000 * WIDE


def drag(host, start, stop):
    y = TOP + HIGH * 0.5
    host.frame((x(start), y), True)
    host.frame((x((start + stop) / 2), y))
    host.frame((x(stop), y))
    host.frame((x(stop), y), False)


def test_a_drag_narrows_to_the_steps_under_it(host):
    brush = host()
    drag(brush, 200, 300)
    assert brush.arguments['input_value'] == (200, 300)


def test_a_double_click_gets_back_to_the_whole(host):
    brush = host((200, 300))
    brush.click(x(600), TOP + 5.0, count=2)
    assert brush.arguments['input_value'] == (0, 999)


@pytest.mark.parametrize('series, kept', [({}, (3, 4)), (None, (3, 4)), ({'a': ()}, (3, 4)), ({'a': (1.0,)}, (0, 0))])
def test_little_or_no_history(host, series, kept):
    brush = host((3, 4), series=series)
    drag(brush, 100, 300)
    assert brush.arguments['input_value'] == kept


def counted(monkeypatch):
    """How many times each part's body ran: curves name a colour per run, the span reads its look."""
    import meltygui.view.common.overview_view as curves
    import meltygui.view.common.span_view as span
    runs = {'curves': 0, 'span': 0}

    def colour(name, real=curves.colour):
        runs['curves'] += 1
        return real(name)

    def look(tint, real=span.look):
        runs['span'] += 1
        return real(tint)
    monkeypatch.setattr(curves, 'colour', colour)
    monkeypatch.setattr(span, 'look', look)
    return runs


def test_idle_runs_nothing_and_a_drag_redraws_only_the_span(host, monkeypatch):
    brush = host()
    runs = counted(monkeypatch)
    for _ in range(3):
        brush.frame()
    assert runs == {'curves': 0, 'span': 0}
    brush.frame((x(100), TOP + 30.0), True)
    brush.frame((x(200), TOP + 30.0))
    brush.frame((x(300), TOP + 30.0))
    assert runs['curves'] == 0
    assert 1 <= runs['span'] <= 4                       # one run per frame that told it something


@pytest.mark.parametrize('wide, high', [(0.0, 0.0), (1.0, 1.0), (3.0, 60.0), (400.0, 2.0)])
def test_tiny_sizes_draw_without_raising(wide, high):
    brush = Host(lambda input_value=None: draw_brush(input_value, series=SERIES, name='brush', left=LEFT, top=TOP,
                                                     width=wide, height=high), input_value=(5, 9))
    try:
        brush.frame()
        assert brush.result == (False, (5, 9))
    finally:
        brush.close()


def test_in_a_melty_window(host):
    from meltygui.core.rendering.gui_prototype import gui

    @gui(listen=())
    def outer(input_value=None):
        return draw_brush(input_value, series=SERIES, name='brush', melty_window=True,
                          initial={'left': LEFT, 'top': TOP, 'width': WIDE, 'height': HIGH})
    brush = Host(outer, input_value=None)
    try:
        brush.frame()
        (node,) = [node for node, record in brush.cache.records.items() if record[2] is draw_brush.__gui_definition__[0]]
        left, top = brush.cache.position(node)          # inside the window's frame
        for step, down in ((400, True), (450, None), (500, None), (500, False)):
            brush.frame((left + (step + 0.5) / 1000 * WIDE, top + 30.0), down)
        assert brush.arguments['input_value'] == (400, 500)
    finally:
        brush.close()
