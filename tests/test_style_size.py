"""`style(width=, height=)` (core/styling/span.py, trial F9): a size found from the span the view
would have had. The cases of docs/GUI_STYLING_TRIALS.md, "Size": a 320 x 200 content area with a
child at (40, 20), 120 x 36, whose content reserves 96 x 24. Run on a reserved desktop:

    .venv/bin/pytest tests/test_style_size.py

To add a case: `panel(...)` builds the area in a real frame host, `area.draw(look)` is one frame
under a style around the area's call and returns the child's (width, height); `area.seen` is what
the resolver saw for the child (span.py: Seen, per axis) and `area.ran` the bodies of that frame.
`named(area, ...)` styles the child from outside, by a row of a table: the area's body is
"somebody else's" and is never edited for a style.
"""
import meltygui_imgui as imgui
import pytest

import test_relative_style as base
from test_relative_style import rules, typeface         # fixtures
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_size import FILL
from meltygui.core.styling import span
from meltygui.core.styling.relative_style import style


class Area:
    """`child`: the child's own request; `reserve`: what its content reserves; `text`: wrapping
    text in place of that; `flow`: the child is placed by the cursor, not by left / top;
    `wraps`: the area's own (width, height) request, where it is not its `size`.
    What a case changes reaches the views as a caller's edit does, by what they are passed:
    `size` (the area's), `ask(...)` (the child's request), `content` (what the child reserves)."""

    def __init__(self, typeface, size=(320, 200), child=(120, 36), reserve=(96, 24), text=None, flow=False,
                 minimum=0, maximum=8192, where=(40, 20), wraps=None, window=False):
        self.size, self.content = list(size), text or tuple(reserve)
        self.call = tuple(child), ()        # (the child's request, the styles around its call), replaced to change either
        self.nodes, self.given, self.look, self.host = {}, None, None, None
        self.drawn = self.content           # the content the area's body last passed on
        area = self
        current = lambda: (area.host or base.HOSTS[-1]).cache.current

        @gui(min_height=minimum, max_height=maximum)
        def child(input_value: object, width=0., height=0.):
            base.RAN.append('child')
            area.nodes['child'] = current()
            area.given = width, height
            if isinstance(input_value, str):
                imgui.push_text_wrap_pos(width)
                imgui.text_unformatted(input_value)
                imgui.pop_text_wrap_pos()
            else:
                imgui.dummy(*input_value)
        self.child = child

        @gui(width=40, height=10)
        def button(input_value: object):
            area.nodes['button'] = current()

        @gui
        def body(input_value: tuple):
            base.RAN.append('area')
            area.nodes['area'] = current()
            request, inner = input_value
            for one in inner:
                one.push()
            if flow:
                imgui.set_cursor_screen_pos(where)
                child(area.content, width=request[0], height=request[1], melty_window=window)
            else:
                child(area.content, left=where[0], top=where[1], width=request[0], height=request[1],
                      melty_window=window)
            for one in reversed(inner):
                one.pop()
            button('after')
        self.body = body

        def app():
            look = area.look
            if look is not None:
                look.push()
            width, height = wraps or area.size
            body(area.call, left=0, top=0, width=width, height=height)
            if look is not None:
                look.pop()

        self.host = typeface(app)
        self.host.settle()

    def ask(self, width, height):
        """The child's own request, as the area's body passes it."""
        self.call = (width, height), self.call[1]

    def draw(self, look=None, inner=()):
        """One frame under `look` (around the area's call) and `inner`, the styles around the
        child's call in the area's body, outermost first: for nested blocks at one call site."""
        if inner != self.call[1] or self.content != self.drawn:
            self.call, self.drawn = (self.call[0], inner), self.content
        self.look = look
        self.ran = self.host.step()
        return self.rect('child')[2:]

    def rect(self, name):
        return self.host.cache.graph.info(self.nodes[name])['rect']

    @property
    def seen(self):
        return self.host.cache.spans.get(self.nodes['child'])


def named(area, **given):
    """A style that names the area's child from outside: the area's body is not edited."""
    return style(inside={area.child: style(**given)})


@pytest.fixture
def panel(rules, typeface):
    return lambda **options: Area(typeface, **options)


def test_the_320_by_200_case(panel):
    """Neutral, signed offsets, wrap and fill, each from the unstyled span; then the parent widens."""
    area = panel()
    assert area.draw() == (120., 36.)
    assert area.draw(named(area, width=0, height=0)) == (120., 36.)
    assert area.draw(named(area, width=12, height=-4)) == (132., 32.)
    assert area.draw(named(area, width=None, height=None)) == (96., 24.)
    assert area.draw(named(area, width=1e8, height=1e8)) == (280., 180.)
    assert area.draw(named(area, width=FILL, height=None)) == (280., 24.)       # width and height are independent
    area.size[0] = 400
    assert area.draw(named(area, width=1e8, height=1e8)) == (360., 180.)        # a filling child follows its parent
    assert area.draw(named(area, width=0, height=0)) == (120., 36.)             # a fixed child at zero stays
    assert area.draw() == (120., 36.)                                           # and the style comes off


def test_the_transposed_case(panel):
    area = panel(size=(200, 320), child=(36, 120), reserve=(24, 96), where=(20, 40))
    assert area.draw(named(area, width=-4, height=12)) == (32., 132.)
    assert area.draw(named(area, width=None, height=None)) == (24., 96.)
    assert area.draw(named(area, width=1e8, height=1e8)) == (180., 280.)
    area.size[1] = 400
    assert area.draw(named(area, width=1e8, height=1e8)) == (180., 360.)
    assert area.draw(named(area, width=0, height=0)) == (36., 120.)


def test_a_style_sizes_the_view_called_under_it_and_not_the_views_inside(panel):
    """A block around the area's call sizes the area. The child keeps its size, and one that fills follows."""
    area = panel()
    assert area.draw(style(width=40, height=-20)) == (120., 36.)
    assert area.rect('area')[2:] == (360., 180.)
    area.ask(FILL, FILL)
    assert area.draw(style(width=40, height=-20)) == (320., 160.)       # the room at its origin, in the styled area
    assert area.draw() == (280., 180.)


def test_a_rule_answers_pixels_wrap_or_fill_and_zero_is_no_zero_offset(panel):
    area = panel()
    assert area.draw(named(area, width=lambda parent, delta: parent + delta, height=lambda: None)) == (120., 24.)
    assert area.seen[0].parent == 320. and area.seen[0].delta == -200. and area.seen[0].answer == 120.
    assert area.draw(named(area, width=lambda: 1e8, height=lambda parent: parent / 4)) == (280., 50.)
    # A rule answers the size itself, so its zero is no size at all. A literal zero adds nothing.
    assert area.draw(named(area, width=lambda: 200, height=lambda: 0)) == (200., 0.)
    assert area.draw(named(area, width=0, height=0)) == (120., 36.)
    with pytest.raises(TypeError, match='parent and delta'):
        style(width=lambda depth: depth)


def test_stops_step_through_the_levels_of_views(panel):
    area = panel()
    assert area.draw(style(width=[40, 12], height=[0, -4])) == (132., 32.)
    assert area.rect('area')[2:] == (360., 200.)
    assert area.draw(style(width=[40, 0], height=[0, None])) == (120., 24.)
    assert area.draw(style(width=[0, 1e8])) == (280., 36.)
    # Only the stop of the views inside changed: the area keeps its size and calls them again.
    assert area.draw(style(width=[0, 20])) == (140., 36.)
    assert area.rect('button')[2] == 60.                                # the last stop repeats, for every view there
    assert area.draw() == (120., 36.) and area.rect('button')[2] == 40.


def test_a_live_class_gives_a_size_and_takes_it_away(panel):
    area = panel()

    class Look:
        width = 12
    look = style(inside={area.child: style(Look)})
    assert area.draw(look) == (132., 36.)
    Look.width = None                               # an explicit None wraps
    assert area.draw(look) == (96., 36.)
    Look.height = -4
    assert area.draw(look) == (96., 32.)
    del Look.width                                  # a missing one leaves the width alone
    assert area.draw(look) == (120., 32.)
    assert area.draw(style(inside={area.child: style(Look, height=None)})) == (120., 24.)


def test_missing_is_not_wrap(panel):
    """None is a request to wrap; nothing passed leaves the axis to what is around."""
    assert style(width=None).width == (span.WRAPS, 0.) and style().width is None
    assert style(width=None).height is None
    assert style(width=None).same is None and style(width=0).width == (span.KEEP, 0.)
    area = panel()
    wrap, bare = named(area, width=None), named(area)
    assert area.draw(wrap) == (96., 36.)
    assert area.draw(bare) == (120., 36.)
    assert area.draw(wrap) == (96., 36.)            # the row of the first table is found again, as wrap
    assert area.draw(style(width=None, inside={area.child: style(height=None)})) == (120., 24.)


def test_nested_offsets_start_from_the_span_and_never_from_the_last_size(panel):
    """Fill then -12, and wrap then +12: the same from frame to frame, and still following."""
    area = panel()
    fill, wrap = style(width=1e8, height=1e8), style(width=None, height=None)
    assert area.draw(inner=(fill, style(width=-12, height=-12))) == (268., 168.)
    for _ in range(3):
        assert area.draw(inner=area.call[1]) == (268., 168.)
    area.size[:] = 400, 240
    assert area.draw(inner=area.call[1]) == (348., 208.)                  # it follows the parent in the same frame
    assert area.draw(inner=(wrap, style(width=12, height=12))) == (108., 36.)
    for _ in range(3):
        assert area.draw(inner=area.call[1]) == (108., 36.)               # no growth fed back
    area.content = 50, 10
    assert area.draw(inner=area.call[1]) == (62., 22.)                    # the content changed: measured in this frame
    assert area.draw(inner=(wrap,)) == (50., 10.)                       # the nested one comes off
    assert area.draw() == (120., 36.)
    # A request replaces what is around it; an offset adds to it. The row that names a view comes last.
    assert area.draw(inner=(style(width=30), wrap)) == (50., 10.)
    assert area.draw(named(area, width=6), inner=(wrap,)) == (56., 10.)
    assert area.draw(named(area, width=None), inner=(style(width=30),)) == (50., 36.)


def test_a_rule_keeps_the_difference_from_a_parent_that_a_style_resized(panel):
    """The 'Decide' case: a 320 parent and a 120 child enter 200 apart. A parent styled to 360 gives
    160 under `parent + delta`; a literal zero keeps 120; a parent that really is 360 keeps 120 too."""
    area = panel()
    rule = lambda parent, delta: parent + delta
    follow, wider = named(area, width=rule), style(width=40, inside={area.child: style(width=rule)})
    assert area.draw(wider) == (160., 36.)
    seen = area.seen[0]
    assert (seen.parent, seen.entering, seen.delta, seen.answer, seen.request) == (360., 320., -200., 160., 160.)
    assert area.draw(style(width=40, inside={area.child: style(width=0)})) == (120., 36.)
    area.size[0] = 360                              # the parent itself is dragged: the style is held still
    assert area.draw(follow) == (120., 36.)
    assert area.seen[0].delta == -240.
    area.size[0] = 320
    # An inset child that fills: the rule and the plain fill agree, with the parent as it is styled.
    area.ask(FILL, 36)
    assert area.draw(wider) == (320., 36.)
    assert area.draw(style(width=40)) == (320., 36.)


def test_the_first_limit_is_named_and_the_request_is_kept(panel):
    """A minimum, no room, and the largest view: the result stops, what was asked is still there."""
    area = panel(minimum=24, maximum=60)
    assert area.draw(named(area, height=-20)) == (120., 24.)
    assert area.seen[1].request == 16. and area.seen[1].limit == 'min_height=24'
    assert area.given == (120., 24.)                    # the body is given the height it is drawn at
    assert area.draw(named(area, height=40)) == (120., 60.)
    assert area.seen[1].request == 76. and area.seen[1].limit == 'max_height=60'
    assert area.draw(named(area, width=-500)) == (1., 36.)
    assert area.seen[0].limit == 'no size is below 0 px'
    assert area.draw(named(area, width=9000)) == (8192., 36.)
    assert area.seen[0].limit == 'the largest view is 8192 px'
    assert area.draw(named(area, width=-8)) == (112., 36.) and area.seen[0].limit is None       # and back
    # No room at the origin: a fill is the narrowest view, and an offset still starts from that span.
    area.size[0] = 40
    assert area.draw(named(area, width=1e8)) == (1., 36.)
    assert area.draw(inner=(style(width=1e8), style(width=30))) == (31., 36.)


def test_wrapping_text_takes_its_height_from_the_styled_width(panel):
    """Width is resolved first; the line breaks of that width give the height in the same run."""
    text = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen'
    area = panel(child=(120, None), text=text)
    narrow = area.draw()
    assert narrow[0] == 120.
    wide = area.draw(named(area, width=120))
    assert wide[0] == 240. and wide[1] < narrow[1]
    assert area.draw(named(area, width=120, height=6)) == (240., wide[1] + 6)
    below = area.rect('button')[1]
    assert below >= 20 + wide[1] + 6                        # the following button is below the styled height
    assert area.draw(named(area, width=120, height=6)) == (240., wide[1] + 6) and area.rect('button')[1] == below
    assert area.draw() == narrow


def test_a_filling_child_in_a_wrapping_parent_still_wraps(panel):
    """Nothing bounds the parent: the wrap fallback stands, an offset is added to what was measured,
    and a rule of that parent is not asked."""
    area = panel(wraps=(None, None), child=(FILL, FILL), flow=True, where=(0, 0))
    plain = area.draw()
    assert plain == (96., 24.)
    assert area.draw(named(area, width=1e8, height=1e8)) == plain
    assert area.draw(named(area, width=12, height=-4)) == (108., 20.)
    assert area.draw(named(area, width=12, height=-4)) == (108., 20.)
    asked = area.draw(named(area, width=lambda parent, delta: parent + delta, height=lambda parent: parent))
    assert asked == plain and area.seen[1].skipped and area.seen[0].skipped
    assert area.draw(named(area, width=lambda: 150)) == (150., 24.)     # a rule that asks nothing of the parent answers


def test_a_held_style_is_idle_and_a_change_runs_each_body_once(panel):
    area = panel()
    look = named(area, width=12, height=-4)
    area.draw(look)
    assert area.draw(look) == (132., 32.) and area.ran == []
    assert area.draw(look) == (132., 32.) and area.ran == []
    again = named(area, width=12, height=-4)                # the same style written anew, as a body does each run
    area.draw(again)
    assert area.draw(again) == (132., 32.) and area.ran == []
    area.draw(named(area, width=30))
    assert sorted(area.ran) == ['area', 'child']            # `step` already holds that none ran twice


def test_a_window_is_not_sized_by_a_style(panel):
    """A style never pins a user's window: it keeps the size it has and stays resizable."""
    area = panel(window=True)
    size = area.draw()
    assert area.draw(named(area, width=1e8, height=None)) == size
    assert area.draw(named(area, width=50, height=50)) == size and area.seen is None
    arguments = area.host.cache.invocations[area.nodes['child']][1]
    assert 'wrap_offset_width' not in arguments


def test_reaching_a_value_from_both_sides_is_a_fresh_start_at_it(panel):
    area = panel(text='one two three four five six seven eight nine ten', child=(120, None))
    look = lambda which, offset: named(which, width=offset, height=offset / 4)
    fresh = panel(text=area.content, child=(120, None))
    target = fresh.draw(look(fresh, 40))
    for path in ((-30, 0, 20, 40), (300, 120, 60, 40), (40, -119, 40), (0, 40, 0, 40)):
        for offset in path:
            size = area.draw(look(area, offset))
        assert size == target and area.rect('button') == fresh.rect('button')


def test_a_parent_that_is_resized_under_a_held_style_runs_each_body_once(panel):
    """The parent is dragged while the style is held still: the size follows in that frame."""
    area = panel(child=(FILL, FILL))
    look = style(inside={area.child: style(width=-12, height=lambda parent, delta: parent + delta - 8)})
    assert area.draw(look) == (268., 172.)
    for wide in (330, 400, 250, 41, 320):
        area.size[0] = wide
        assert area.draw(look) == (max(wide - 40 - 12, 1.), 172.) and sorted(area.ran) == ['area', 'child']
    assert area.draw(look) == (268., 172.) and area.ran == []


def test_a_style_above_the_view_gives_its_size_and_a_live_class_changes_it(rules, typeface):
    """`@style` on the definition, plain and from a class: the caller's block is applied after it."""
    nodes = {}

    class Look:
        width = 12

    @style(Look)
    @gui(width=120, height=36)
    def chip(input_value: object):
        base.RAN.append('chip')
        nodes['chip'] = base.HOSTS[-1].cache.current
        imgui.dummy(96, 24)

    @style(height=-4)
    @gui(width=120, height=36)
    def plain(input_value: object):
        nodes['plain'] = base.HOSTS[-1].cache.current
        imgui.dummy(96, 24)

    @gui(width=320, height=200)
    def area(input_value: object):
        base.RAN.append('area')
        chip('chip', left=40, top=20)
        with style(height=10):
            plain('plain', left=40, top=80)

    host = typeface(lambda: area(None, left=0, top=0))
    host.settle()
    size = lambda name: host.cache.graph.info(nodes[name])['rect'][2:]
    assert size('chip') == (132., 36.) and size('plain') == (120., 42.)        # -4 above it, then +10 around the call
    Look.width = None
    host.settle()
    assert size('chip') == (96., 36.)
    Look.width = 1e8
    host.settle()
    assert size('chip') == (280., 36.)
    del Look.width
    host.settle()
    assert size('chip') == (120., 36.) and host.step() == []
