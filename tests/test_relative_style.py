"""Relative styles through public calls and rendered output on a reserved desktop.
Use -m 'not style_internal' across engines. Plain pytest also checks the stock
surface protocol, cache and recorder.

    .venv/bin/pytest tests/test_relative_style.py
"""
import math
from types import SimpleNamespace

import numpy
from pathlib import Path

import pytest

from meltygui import style
from meltygui.core.styling import relative_style


class Base:
    """What the styles use of the binding's DrawCapture."""
    moved = False
    tint = None

    def __init__(self, identity):
        self.told = []
        self.seats = {}

    def restyle(self, rule, tint=None, portal=False, base=None, radius=None, outline=None):
        told = (rule, tint, portal)
        if base is not None or radius is not None:
            told += (base,)
        if radius is not None:
            told += (radius,)
        if outline is not None:
            told += (('outline', outline),)
        self.told.append(told)

    def begin_view(self, width, height, x, y, label):
        pass

    def end_view(self, end_if_idle):
        return 1.0, 1.0, False, ()

    def rules(self, rule, radius=None, *outline):
        self.told.append(('now', rule, radius, *outline))

    inset = False       # the view keeps a margin clear inside its rectangle
    cascaded = False    # its last run drew containers: a layout position is drawn elsewhere

    def remargin(self, margin=None, scrolls=False):
        self.told.append(('margin', margin))
        self.scrolls = scrolls

    scrolled = None     # how far its layout is scrolled, when it was told

    def rescroll(self, x, y):
        self.scrolled = x, y

    def margins(self, margin=None):
        self.told.append(('margins', margin))

    def surround(self, above):
        self.told.append(('around', above.node))

    def refont(self, font=None, weight=None, on=True, above=None, *faced):
        self.told.append(('font', font, weight, on, above and above.node, *faced))

    def fonts(self, font=None, weight=None, on=True, *faced):
        self.told.append(('fonts', font, weight, on, *faced))

    def font_open(self, sizes, weights, *faced):
        self.told.append(('open', sizes, weights, *faced))

    def font_close(self):
        self.told.append(('close',))

    def around(self, token):
        self.told.append(('around', token))

    def paint(self, colour, wide, tall):
        self.painted = colour, wide, tall
        return self.inset

    def seat(self, child, x, y):
        return self.seats.get(child.node, 0)

    def close(self):
        pass


def surface(parents, portals=(), scrolling=()):
    """A RetainedGui as far as the styles read it: `parents` is node -> parent."""
    owner = SimpleNamespace(
        captures={}, stack=[], states={}, invocations={}, capture_children={}, woken=[], later=[], hosted=False,
        request_frame=None,
        records={node: (None, None, SimpleNamespace(__module__='app', __qualname__=f'view{node}')) for node in parents},
        imgui_input=SimpleNamespace(root=None), since=0,
        executor=SimpleNamespace(forget_capture=lambda node: None, ran_since=lambda node, since: False),
        imgui=SimpleNamespace(DrawCapture=Base, forget_styles=lambda: None, forget_style=lambda address: None, style_arguments=lambda rule=None: ('parent', 'delta'), set_style_curve=lambda *curve: None,
                              set_style_fonts=lambda fonts, resolver: None,
                              STYLE_RADIUS=True, STYLE_MARGIN=True, STYLE_CASCADE=True, STYLE_FONT=True, STYLE_FACE=True,
                              STYLE_STROKE=True),
        graph=SimpleNamespace(parent=parents.__getitem__, is_portal=lambda node: node in portals,
                              is_scrollable=lambda node: node in scrolling,
                              state=lambda node: SimpleNamespace(scroll_offset=(0.0, 0.0)),
                              origin=lambda node: (10.0 * node, 0.0)))
    owner.graph.invalidate_node = owner.woken.append
    owner.wake_next = owner.later.append
    levels = relative_style.Levels(owner)
    for node, parent in parents.items():
        owner.captures[node] = levels.capture(node)
        owner.capture_children.setdefault(parent, set()).add(node)
    return owner, levels


def row(background=None, radius=None, margin=None, font_size=None, weight=None, font=None, level=None,
        outline=None):
    """What a `@style` writes for its view."""
    return {'background': background, 'radius': radius, 'outline': outline, 'margin': margin, 'font_size': font_size,
            'weight': weight, 'font': font, 'level': level, 'hierarchy': None}


@pytest.fixture(autouse=True)
def rules(style_rules):
    yield style_rules
    # A stand-in can leave a fake surface mid-draw.
    relative_style.SURFACES.clear()
    relative_style.LOOSE.set(())
    relative_style.OPEN[0] = 0


def corners(*radii):
    """Four equal corners for each radius, as `resolved` reads a fill's corners."""
    return [(radius,) * 4 for radius in radii]


def resolved(*looks, radii=(), colours=(), outlines=(), seen='radius', decorated=None, outside=False, after=0):
    """What a hosted view's fills were drawn with, as the `parent` of a rule in a block on each reads it.
    The fills nest one in the next, the i-th written with `radii[i]`, `colours[i]` (greys: rules read
    Rec. 2020) and an outline `outlines[i]` wide, under `looks`, outermost first. `seen` names the
    property read ('radius', 'background', 'outline'; a tuple gives a list for each), `decorated` is a
    style above the view, `outside` pushes the looks around its call, and the last `after` fills are
    drawn after the looks end."""
    from contextlib import ExitStack
    from editor_host import Host
    from meltygui import gui, imgui
    names = (seen,) if isinstance(seen, str) else seen
    count = max(len(radii), len(colours), len(outlines))
    asked = {name: [set() for _ in range(count)] for name in names}

    def probe(name, at):
        def rule(parent, delta):
            asked[name][at].add(parent if name == 'outline' else tuple(parent))
            return parent + delta
        return rule
    probes = [style(**{name: probe(name, at) for name in names}) for at in range(count)]

    # Record the enclosing fill even when the last radius rule is removed.
    look = decorated if decorated is not None else style(background=0)

    @look
    @gui(width=200, height=200)
    def view():
        draw = imgui.get_window_draw_list()
        with ExitStack() as scopes:
            for look in () if outside else looks:
                scopes.enter_context(look)
            for at in range(count):
                if at == count - after:
                    scopes.close()
                edge, far = 2 + 12 * at, 198 - 12 * at
                rounding = radii[at] if radii else 0.0
                draw.add_rect_filled(edge, edge, far, far, colours[at] if colours else (0.2, 0.2, 0.2), rounding)
                if outlines:
                    draw.add_rect(edge, edge, far, far, (0.8, 0.8, 0.8), rounding, 0, outlines[at])
                with probes[at]:
                    if 'outline' in names:          # inside the fill and not its own: it reads the fill's outline
                        draw.add_rect(edge + 5, edge + 5, edge + 11, edge + 11, (0.8, 0.8, 0.8), 0.0, 0, 1.0)
                    if names != ('outline',):       # a fill on the fill: it reads its colour and corners
                        draw.add_rect_filled(edge + 5, edge + 5, edge + 11, edge + 11, (0.6, 0.6, 0.6))

    def app():
        pushed = looks if outside else ()
        for look in pushed:
            look.push()
        try:
            view(name='fills')
        finally:
            for look in reversed(pushed):
                look.pop()

    host = Host(app)
    try:
        for _ in range(4):
            host.frame()
    finally:
        host.close()
    for name, samples in asked.items():
        for index, values in enumerate(samples):
            assert len(values) == 1, (name, index, values)
    found = [[next(iter(values)) for values in asked[name]] for name in names]
    return found[0] if isinstance(seen, str) else found


def test_style_writes_a_row_by_view_name(rules, typeface):
    from meltygui import gui, imgui

    @gui(height=30)
    def label(input_value: str):
        RAN.append(input_value)
        SEEN[input_value] = imgui.get_font_size()
        imgui.text(input_value)

    def app():
        label('first', name='first')
        label('second', name='second')

    host = typeface(app)
    host.settle()
    assert SEEN == {'first': 18, 'second': 18}
    assert style(font_size=4)(label) is label           # after its first frame: every call of the view
    host.settle()
    assert SEEN == {'first': 22, 'second': 22}
    assert host.step() == []
    with pytest.raises(TypeError):
        style(background=(0.5, 0.8))
    with pytest.raises(TypeError):
        style(radius=(4, 4))
    with pytest.raises(TypeError):
        style(background=lambda parent, delta: parent)(lambda: None)


@pytest.mark.style_internal
def test_style_writes_a_row_by_view_name_internal(rules):
    def view():
        pass
    view.__gui__ = True
    view.__gui_definition__ = (view, {})
    before = relative_style.EDITS[0]
    rule = lambda parent, delta: parent
    assert style(background=rule)(view) is view
    assert relative_style.STYLES[f'{view.__module__}:{view.__qualname__}'] == row(rule)
    assert relative_style.EDITS[0] == before + 1


@pytest.fixture
def class_look():
    from meltygui import effect

    class Base:
        margin = (22, 15, 4, 0)
        font_size = 63
        ignored = 'not a property'

    class Look(Base):
        background = (.12, .13, .14)
        radius = 0.
        outline = 74
        weight = lambda parent: parent + 100

    Look.effect = effect('return vec4(0.0);', reach=28.56)
    return Look


@pytest.mark.style_internal
def test_class_and_explicit_styles_share_a_selector_key(class_look):
    from meltygui.core.styling.style_calls import check
    explicit = style(font_size=63, margin=class_look.margin, background=class_look.background, radius=0,
                     outline=74, weight=class_look.weight, effect=class_look.effect)
    assert check(style(class_look), None) == check(explicit, None)
    assert style(class_look, margin=None, outline=0).effect is explicit.effect


def test_class_style_reads_only_supported_names_and_keeps_overrides(rules, class_look):
    Look = class_look
    assert style(Look).font_size == 63
    look = style(Look, margin=None, outline=0)
    assert look.margin is None and look.outline == 0
    assert look.weight(400) == 500
    with pytest.raises(TypeError):
        style(Look())
    with pytest.raises(TypeError):
        style(None)
    with pytest.raises(TypeError):
        style(Look, bogus=1)


def test_hierarchy_inherits_overrides_and_reads_live_class_values(rules):
    class Look:
        hierarchy = True

    saved = style(Look)
    assert saved.hierarchy
    assert not style(Look, hierarchy=False).hierarchy
    Look.hierarchy = False
    assert not saved.hierarchy
    with pytest.raises(TypeError, match='hierarchy'):
        style(hierarchy='yes')


@pytest.mark.style_internal
def test_hierarchy_inherits_overrides_and_reads_live_class_values_internal(rules):
    class Look:
        hierarchy = True

    outer = relative_style.over(relative_style.NOTHING, style(Look))
    assert relative_style.over(outer, style(margin=2))['hierarchy']
    assert not relative_style.over(outer, style(hierarchy=False))['hierarchy']


def test_class_style_reused_outside_a_view_refreshes_on_each_push(rules):
    class Look:
        pass

    saved = style(Look)
    Look.radius = 5
    assert resolved(saved, radii=(3,), outside=True) == corners(8)
    del Look.radius
    assert resolved(saved, radii=(3,), outside=True) == corners(3)


@pytest.mark.parametrize('mode', ['inline', 'stored', 'decorator', 'inside', 'rule'])
def test_class_style_assignment_wakes_only_its_cached_users(mode, rules, typeface):
    import sys
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.core.windowing import glfw_utils

    class Base:
        margin = 2

    class Look(Base):
        outline = 1

    saved = style(Look, outline=0)
    runs = []

    @gui(height=None)
    def field(input_value: str):
        runs.append((input_value, imgui.get_cursor_screen_pos().x))
        imgui.dummy(20, 10)

    @gui(height=None)
    def panel():
        if mode == 'decorator':
            field('styled', name='child', height=40)
        else:
            with style(Look, outline=0) if mode == 'inline' else saved:
                field('styled', name='child', height=40)

    if mode == 'decorator':
        saved(panel)
    if mode == 'inside':
        saved = style(inside={'child': saved})
    if mode == 'rule':
        child = saved
        saved = style(inside=lambda parent: parent | {'child': child})

    def app():
        panel(name='panel', width=180, height=80)
        field('other', name='other', width=180, height=40)

    host = typeface(app)
    for _ in range(4):
        host.step()
    assert any(name == 'styled' for name, _ in runs)
    runs.clear()
    wakes = []
    host.cache.request_frame = lambda: wakes.append(True)
    Look.ignored = 42
    Look.outline = 3
    glfw_utils.drain_wakes()
    host.step()
    assert not runs
    Base.margin = 8
    glfw_utils.drain_wakes()
    if sys.version_info >= (3, 12):
        assert wakes
    host.step()
    assert len(runs) == 1 and runs[0][0] == 'styled' and runs[0][1] >= 8
    runs.clear()
    host.step()
    assert not runs
    Look.margin = 0
    host.step()
    assert runs == [('styled', 0)]
    runs.clear()
    del Look.margin
    host.step()
    assert len(runs) == 1 and runs[0][1] >= 8


def test_class_style_unchanged_values_and_retired_block_do_not_wake(rules, typeface):
    from meltygui import gui, imgui
    from meltygui.core.windowing import glfw_utils

    class Look:
        margin = (3, 4, 0, 1)

    @gui
    def card(input_value: bool):
        RAN.append('card')
        if input_value:
            with style(Look):
                imgui.text('active')

    host = typeface(lambda active=True: card(active, name='card'))
    host.settle()
    assert host.step(active=False) == ['card']
    host.settle()
    frames = []
    host.cache.request_frame = lambda: frames.append(1)
    Look.margin = 10
    glfw_utils.drain_wakes()
    assert not frames
    assert host.step() == []


@pytest.mark.style_internal
def test_class_style_unchanged_values_and_retired_block_do_not_wake_internal(rules, typeface):
    from meltygui import gui, imgui
    from meltygui.core.windowing import glfw_utils

    class Look:
        margin = (3, 4, 0, 1)

    @gui
    def card(input_value: bool):
        if input_value:
            with style(Look):
                imgui.text('active')

    host = typeface(lambda active=True: card(active, name='card'))
    host.settle()
    host.step()
    frames = []
    host.cache.request_frame = lambda: frames.append(1)
    Look.margin = tuple([3, 4, 0, 1])           # equal, another object: compared by value
    glfw_utils.drain_wakes()
    assert not frames


def test_class_style_wakes_immediate_host(rules, typeface):
    import sys
    from meltygui import imgui
    from meltygui.core.windowing import glfw_utils

    class Look:
        font_size = 0

    seen = []
    def app():
        with style(Look):
            seen.append(imgui.get_font_size())

    host = typeface(app)
    host.settle()
    frames = []
    host.cache.request_frame = lambda: frames.append(1)
    Look.font_size = 5
    glfw_utils.drain_wakes()
    if sys.version_info >= (3, 12):
        assert frames
    host.settle()
    assert seen[-1] == 23


def test_class_style_font_change_runs_each_body_once_per_frame(rules, typeface):
    from meltygui import gui, imgui

    class Look:
        font_size = 0

    raised = style(Look)

    @gui(height=60)
    def text(input_value: str):
        RAN.append(input_value)
        SEEN[input_value] = imgui.get_font_size()
        imgui.text(input_value)

    @gui
    def panel():
        with raised:
            text('styled', name='styled')
        text('sibling', name='sibling')

    host = typeface(lambda: panel(name='panel'))
    host.settle()
    for size in (24, 18, 24):
        Look.font_size = size - 18
        assert host.step() == ['styled']
        host.settle()
        assert SEEN == {'styled': size, 'sibling': 18}
        assert host.step() == []


def test_style_takes_an_outline_rule_or_pixels():
    assert style(outline=2).outline == 2.0 and style(outline=0).outline == 0.0
    assert callable(style(outline=lambda parent, delta: parent + delta + 0.5).outline)
    for wrong in (float('inf'), float('nan'), True, '1', (1.0, 2.0)):
        with pytest.raises(TypeError):
            style(outline=wrong)


@pytest.mark.style_internal
def test_an_outline_alone_styles_a_view_as_written_and_holds_for_the_views_inside(rules):
    owner, levels = surface({1: 0, 2: 1})
    rule = relative_style.kept(lambda parent, delta: parent + delta + 0.5)
    rules['app:view1'] = row(outline=rule)
    for node in (1, 2):
        scope = owner.captures[node]
        scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert scope.rule is relative_style.written and scope.told[-1] == (relative_style.written, None, False, ('outline', rule))
    levels.turn(rule, 0)                                        # it answers anew: the views drawn with it run again
    assert sorted(owner.later) == [1, 2]


def test_zero_outline_keeps_the_surrounding_offset(rules):
    around = style(outline=3)
    assert resolved(outlines=(1,), seen='outline', decorated=around) == [4]
    assert resolved(style(outline=0), outlines=(1,), seen='outline', decorated=around) == [4]
    assert resolved(style(outline=0), style(background=lambda parent, delta: parent + delta), outlines=(1,),
                    seen='outline', decorated=around) == [4]
    assert resolved(style(outline=0), outlines=(1, 1), seen='outline', decorated=around, after=1) == [4, 4]


@pytest.mark.style_internal
def test_zero_outline_keeps_the_surrounding_offset_internal(rules):
    owner, levels = surface({1: 0})
    tone = relative_style.kept(lambda parent, delta: parent)
    rules['app:view1'] = row(tone, outline=3.0)
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    with style(outline=0):
        assert scope.told[-1] == ('now', tone, None, 3.0)
        with style(background=lambda parent, delta: parent + delta):
            assert scope.told[-1][-1] == 3.0                    # a push that gives none keeps the one under it
    assert scope.told[-1] == ('now', tone, None, 3.0)           # what the run began with


@pytest.mark.style_internal
def test_an_outline_needs_the_binding_that_draws_it(rules):
    owner, levels = surface({1: 0})
    del owner.imgui.STYLE_STROKE
    rules['app:view1'] = row(outline=2.0)
    with pytest.raises(RuntimeError, match='2.0.20'):
        owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')


@pytest.mark.style_internal
def test_a_run_is_told_the_nearest_rule_its_tint_and_whether_it_floats(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2, 4: 0}, portals={3})
    outer, inner = (lambda parent, delta: parent), (lambda parent, delta: delta)
    rules['app:view1'], rules['app:view3'] = row(outer), row(inner)
    owner.invocations[2] = (None, {'tint': (0.1, 0.2, 0.3, 1.0)})
    owner.invocations[1] = (None, {'tint': (0.1, 0.2, 0.3, 0.5)})      # see-through: no level of its own
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(outer, None, False)]
    assert owner.captures[2].told == [(outer, (0.1, 0.2, 0.3, 1.0), False)]
    assert owner.captures[3].told == [(inner, None, True)]             # a rule further in
    assert owner.captures[4].told == [(None, None, False)]             # no @style above it: as written


def test_each_property_is_found_by_itself(rules):
    grey = [(0.8, 0.8, 0.8)]
    colours, radii = resolved(style(radius=lambda: 0), radii=(8,), colours=grey, seen=('background', 'radius'),
                              decorated=style(background=lambda: (0.2, 0.4, 0.6, 1.0), radius=lambda: 4))
    numpy.testing.assert_allclose(colours, [(0.2, 0.4, 0.6, 1.0)], atol=0.005)      # the outer colour
    assert radii == corners(0)                                                       # the inner radius
    colours, radii = resolved(style(radius=lambda: 4), radii=(8,), colours=grey, seen=('background', 'radius'))
    numpy.testing.assert_allclose(colours, [(0.8, 0.8, 0.8, 1.0)], atol=0.005)      # a radius alone: as written
    assert radii == corners(4)


@pytest.mark.style_internal
def test_each_property_is_found_by_itself_internal(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2})
    tone, outer, inner = (lambda parent, delta: parent), (lambda parent, delta: 4.0), (lambda parent, delta: 0.0)
    rules['app:view1'] = row(tone, radius=outer)
    rules['app:view2'] = row(radius=inner)                      # only a radius: the background of view1 stays
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(tone, None, False, None, outer)]
    assert owner.captures[3].told == [(tone, None, False, None, inner)]
    rules.clear()
    rules['app:view1'] = row(radius=outer)                      # a radius alone: colours as written
    relative_style.EDITS[0] += 1
    owner.captures[2].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[2].told[-1] == (relative_style.written, None, False, None, outer)


def test_signed_style_offsets_and_stops_use_each_shapes_written_value(rules):
    written = (8, 6, 4, 2)
    assert resolved(style(radius=2), radii=written) == corners(10, 8, 6, 4)
    assert resolved(style(radius=(-4, 0, 2, -6)), radii=written) == [(r - 4, r, r + 2, r - 6) for r in written]
    assert resolved(style(radius=0), radii=written) == corners(*written)
    assert resolved(style(radius=[2, 0, -2]), radii=written[:3]) == corners(10, 6, 2)
    assert resolved(style(outline=-2), outlines=(3, 1), seen='outline') == [1, -1]
    greys = [(0.8, 0.8, 0.8), (0.2, 0.2, 0.2)]
    numpy.testing.assert_allclose(resolved(style(background=-.25), colours=greys, seen='background'),
                                  [(0.55, 0.55, 0.55, 1.0), (-0.05, -0.05, -0.05, 1.0)], atol=0.005)
    numpy.testing.assert_allclose(resolved(style(background=(0, 0, 0, -.5)), colours=greys, seen='background'),
                                  [(0.8, 0.8, 0.8, 0.5), (0.2, 0.2, 0.2, 0.5)], atol=0.005)
    for key in ('font_size', 'weight', 'level', 'margin', 'radius', 'outline', 'background'):
        for invalid in (float('nan'), float('inf'), -float('inf')):
            with pytest.raises(TypeError):
                style(**{key: invalid})


@pytest.mark.style_internal
def test_signed_style_offsets_and_stops_use_each_shapes_written_value_internal():
    assert style(outline=-2).outline == -2
    assert style(margin=(-5, 2, 0, -1)).margin == (-5, 2, 0, -1)


def test_numeric_style_nested_scopes_are_additive_and_restore(rules, typeface):
    from meltygui import gui, imgui
    seen = {}

    class Larger:
        font_size = 4
        radius = 2

    @gui(height=30)
    def text(input_value: str):
        seen[input_value] = imgui.get_font_size()
        imgui.text(input_value)

    @style(font_size=-2)
    @gui(height=30)
    def decorated():
        seen['decorated'] = imgui.get_font_size()

    @gui
    def root():
        with style(Larger):
            seen['outer'] = imgui.get_font_size()
            text('header')
            with style(font_size=-2):
                text('body')
                seen['inner'] = imgui.get_font_size()
            decorated()
            text('after')
        text('original')

    host = typeface(lambda: root(name='root'))
    host.settle()
    assert seen == {'outer': 22, 'header': 22, 'body': 20, 'inner': 20,
                    'decorated': 20, 'after': 22, 'original': 18}
    assert host.step() == []


def test_signed_style_radius_inheritance_and_explicit_scopes(rules):
    written = (8, 6, 4, 8)
    assert resolved(style(radius=2), radii=written) == corners(10, 8, 6, 10)
    assert resolved(style(radius=-5), radii=written) == corners(3, 1, -1, 3)
    assert resolved(style(radius=0), radii=written) == corners(8, 6, 4, 8)
    assert resolved(style(radius=lambda: 2), radii=written) == corners(2, 2, 2, 2)
    assert resolved(style(radius=lambda parent, delta: parent + delta + 2), radii=written) == corners(10, 10, 10, 16)
    assert resolved(style(radius=[4, 2, 0, -2]), radii=written) == corners(12, 8, 4, 6)
    # Inner scopes transform in order, a decorator outermost: offsets add, a constant sets, a block ends.
    assert resolved(style(radius=4), style(radius=-2), radii=(8,)) == corners(10)
    assert resolved(style(radius=-2), radii=(8,), decorated=style(radius=4)) == corners(10)
    assert resolved(style(radius=10), style(radius=lambda: 4), radii=(8, 6)) == corners(4, 4)
    assert resolved(style(radius=lambda: 4), radii=(8, 6), decorated=style(radius=10)) == corners(4, 4)
    assert resolved(style(radius=-2), radii=(8, 8), decorated=style(radius=4), after=1) == corners(10, 12)
    assert resolved(style(outline=2), style(outline=-1), outlines=(3,), seen='outline') == [4]


@pytest.mark.style_internal
def test_signed_style_radius_inheritance_and_explicit_scopes_internal():
    import meltygui_imgui as imgui
    with style(radius=4, margin=3, outline=2):
        with style(radius=-2, margin=(-4, 0, 0, 0), outline=-1):
            inner = relative_style.LOOSE.get()[-1]
            assert inner['radius'](imgui.StyleValue((8,)*4)) == (10,)*4
            assert inner['margin'] == (-1, 3, 3, 3)
            assert inner['outline'] == 1


def test_signed_style_numeric_stops_add_to_the_surrounding_offset(rules):
    assert resolved(style(radius=4), style(radius=[2, 0, -2]), radii=(8, 8, 8)) == corners(14, 12, 10)
    assert resolved(style(outline=2), style(outline=[2, -1]), outlines=(2, 2), seen='outline') == [6, 3]


@pytest.mark.style_internal
def test_signed_style_numeric_stops_add_to_the_surrounding_offset_internal():
    import meltygui_imgui as imgui
    base = imgui.StyleValue((8,)*4)
    with style(radius=4, margin=3, outline=2):
        with style(radius=[2, 0, -2], margin=[1, -1], outline=[2, -1]):
            row = relative_style.LOOSE.get()[-1]
            assert [row['radius'](base, base, i, base)[0] for i in range(3)] == [14, 12, 10]
            assert row['margin'](base, base, 1) == (2,)*4
            assert row['outline'](2, 0, 1, 2) == 3


def test_signed_style_font_stops_over_an_offset_and_explicit_answers(rules, typeface):
    from meltygui import imgui
    seen = []

    def app():
        with style(font_size=4):
            with style(font_size=[2, 0, -2]):
                seen.append(imgui.get_font_size())
            with style(font_size=[lambda: 12, lambda: 18], level=0.5):
                seen.append(imgui.get_font_size())
            seen.append(imgui.get_font_size())

    host = typeface(app)
    host.settle()
    assert seen[-3:] == [24, 15, 22]


def test_grey_background_offsets_rgb_and_preserves_alpha(rules):
    black = [(0.0, 0.0, 0.0)]
    for grey in (0, 0.5, 1, 1.25):
        numpy.testing.assert_allclose(resolved(style(background=grey), colours=black, seen='background'),
                                      [(grey, grey, grey, 1.0)], atol=0.005)
    numpy.testing.assert_allclose(resolved(style(background=[0, 1], level=0.5), colours=black, seen='background'),
                                  [(0.5, 0.5, 0.5, 1.0)], atol=0.005)
    numpy.testing.assert_allclose(resolved(style(background=(-0.25, 0, 0.5)), colours=[(0.2, 0.2, 0.2)],
                                           seen='background'), [(-0.05, 0.2, 0.7, 1.0)], atol=0.005)
    for invalid in (False, (0.5, 0.8), [(0.5, 0.8)]):
        with pytest.raises(TypeError):
            style(background=invalid)


@pytest.mark.style_internal
def test_grey_background_offsets_rgb_and_preserves_alpha_internal():
    for grey in (0, 0.5, 1, 1.25):
        assert style(background=grey).background is style(background=(grey, grey, grey)).background


def test_radius_constants_and_stops(rules):
    assert resolved(style(radius=8), radii=(8, 4)) == corners(16, 12)
    assert resolved(style(radius=(8, 8, 8, 8)), radii=(8, 4)) == corners(16, 12)
    assert resolved(style(radius=0), radii=(8, 4)) == corners(8, 4)
    ramp = style(radius=[12, (8, 6, 4, 0), lambda parent: parent / 2], level=lambda parent: parent + 0.5)
    assert resolved(ramp, radii=(4,) * 6) == [(16, 16, 16, 16), (14, 13, 12, 10), (12, 10, 8, 4), (9, 7.5, 6, 3),
                                              (4.5, 3.75, 3, 1.5), (2.25, 1.875, 1.5, 0.75)]
    assert resolved(style(radius=[12, 0], level=0.5), radii=(8,)) == corners(14)
    for invalid in (False, (), (1, 2, 3), (1, 2, 3, 4, 5), [], [4, 'bad']):
        with pytest.raises(TypeError, match='radius'):
            style(radius=invalid)


@pytest.mark.style_internal
def test_radius_constants_and_stops_internal():
    assert style(radius=8).radius is style(radius=(8, 8, 8, 8)).radius


def test_outline_stops_mix_widths_and_rules(rules):
    ramp = style(outline=[8, 4, lambda parent, delta: parent + delta], level=lambda parent: parent + 0.5)
    assert resolved(ramp, outlines=(1, 1, 1, 1, 3), seen='outline') == [9, 7, 5, 5, 7]
    assert resolved(style(outline=[4, 0], level=0.25), outlines=(1,), seen='outline') == [4]
    for invalid in ([], [False], [2, None], [(1, 2)], [float('inf')]):
        with pytest.raises(TypeError, match='outline'):
            style(outline=invalid)


def test_margin_stops_mix_sides_and_rules():
    for invalid in ([], [True], [2, None], [(1, 2)], [float('inf')]):
        with pytest.raises(TypeError, match='margin'):
            style(margin=invalid)


@pytest.mark.style_internal
def test_margin_stops_mix_sides_and_rules_internal():
    import meltygui_imgui as imgui
    parent = imgui.StyleValue((8, 4, 2, 0))
    delta = imgui.StyleValue((0,) * 4)
    look = style(margin=[8, (4, 2, 0, 0), lambda parent: parent + (4, 0, 0, 0)],
                 level=lambda parent: parent + 0.5)
    assert look.margin(parent, delta, 1) == (6, 5, 4, 4)
    assert look.margin(parent, delta, 3) == (8, 3, 1, 0)
    assert look.margin(parent, delta, 6) == (12, 4, 2, 0)
    assert style(margin=[1, 2, 3, 4]).margin(parent, delta, 2) == (3,) * 4


@pytest.mark.style_internal
def test_margin_stops_keep_kind_and_skip():
    import meltygui_imgui as imgui
    zero = imgui.StyleValue((0,) * 4)
    rule = lambda kind, depth, parent: parent + depth if kind == 'box' else None
    ramp = style(margin=[4, rule]).margin
    assert ramp(zero, zero, 1, 'box') == (1,) * 4
    assert ramp(zero, zero, 1, 'line') is None
    assert ramp(zero, zero, 0, 'rect') is None


def test_fractional_spacing_blends_signed_widths_and_keeps_skips(rules):
    assert resolved(style(outline=[6, lambda: -2], level=0.5), outlines=(1,), seen='outline') == [2.5]


@pytest.mark.style_internal
def test_fractional_spacing_blends_signed_widths_and_keeps_skips_internal():
    import meltygui_imgui as imgui
    parent = imgui.StyleValue((8, 4, 2, 0))
    delta = imgui.StyleValue((0,) * 4)
    assert style(margin=[8, lambda parent: parent - 4], level=0.5).margin(parent, delta, 0) == (6, 4, 3, 2)
    for skipped in (None, (None, 2, None, 2)):
        assert style(margin=[8, lambda: skipped], level=0.5).margin(parent, delta, 0) is None
    assert style(margin=[8, lambda: 0], level=0.5).margin(parent, delta, 0) == (4,) * 4


def test_margin_stops_restart_inside_another_margin_and_continue_on_replay(rules, typeface):
    from contextlib import nullcontext
    from meltygui import gui, imgui
    ramp = style(margin=[4, lambda parent: parent + (2, 1, 0, 0)])

    @gui(width=100, height=40)
    def inner(input_value: str, cache=None):
        RAN.append(input_value)
        NODES[input_value] = cache.current
        SEEN[input_value] = tuple(imgui.get_cursor_screen_pos())
        imgui.dummy(20, 20)

    @gui(width=200, height=None)
    def card(input_value: str):
        RAN.append(input_value)
        imgui.dummy(20, 20)
        inner('inner', name='inner')

    @gui(width=300, height=None)
    def outer(input_value: bool):
        with style(margin=1) if input_value else nullcontext():
            with ramp if input_value else nullcontext():
                card('card', name='card')

    host = typeface(lambda styled=False: outer(styled, name='outer'))
    host.settle()
    written = SEEN['inner']
    host.settle(styled=True)
    nested = SEEN['inner']
    host.cache.graph.invalidate_node(NODES['inner'])
    assert host.step() == ['inner']                     # the child alone, from its cache
    assert SEEN['inner'] == nested != written
    assert host.step() == []


@pytest.mark.style_internal
def test_margin_stops_restart_inside_another_margin_and_continue_on_replay_internal():
    import meltygui_imgui as imgui
    from conftest import begin_frame, end_frame
    begin_frame()
    imgui.begin('margin stops', flags=imgui.WINDOW_NO_SAVED_SETTINGS)
    outer, card, inner = [imgui.DrawCapture(name) for name in ('outer', 'card', 'inner')]
    try:
        outer.remargin(style(margin=1).margin)
        ramp = style(margin=[4, lambda parent: parent + (2, 1, 0, 0)]).margin
        card.remargin(ramp)
        inner.remargin(ramp)
        outer.begin_view(300, 300, 0, 0, b'outer')
        card.begin_view(200, 200, 2, 2, b'card')
        start = imgui.get_cursor_screen_pos()
        inner.begin_view(100, 100, 10, 10, b'inner')
        nested = imgui.get_cursor_screen_pos()
        inner.end_view(True)
        card.end_view(True)
        outer.end_view(True)
        inner.surround(card)
        inner.begin_view(100, 100, 10, 10, b'inner')
        alone = imgui.get_cursor_screen_pos()
        inner.end_view(True)
        assert start == (7, 7)
        assert nested == alone == (8, 6)
    finally:
        for capture in (inner, card, outer):
            capture.close()
        imgui.end()
        end_frame()


@pytest.mark.style_internal
def test_fractional_stops_keep_unspecified_components_relative():
    import meltygui_imgui as imgui
    parent = imgui.StyleValue((8, 8, 4, 4))
    delta = imgui.StyleValue((-1, -1, 0, 0))
    partial = lambda: (12, None, 3, 0)
    look = style(radius=[(0, 3, 5, 6), partial], level=0.5)
    assert look.radius(parent, delta, 0, parent) == (10, 9, 6, 5)
    assert look.radius(parent, delta, 1, parent) == partial()


def test_background_stops_mix_rules_and_tuples(rules):
    grey = [(0.4, 0.4, 0.4)]
    red = (0.5, 0, 0, 0.5)
    numpy.testing.assert_allclose(resolved(style(background=red), colours=grey, seen='background'),
                                  [(0.9, 0.4, 0.4, 1.5)], atol=0.005)
    numpy.testing.assert_allclose(resolved(style(background=(-0.6, 0, 0.2, -0.5)), colours=grey, seen='background'),
                                  [(-0.2, 0.4, 0.6, 0.5)], atol=0.005)
    ramp = style(background=[red, lambda parent: parent * (1, 1, 1, 0), (0, 0, 1)],
                 level=lambda parent: parent + 0.5)
    numpy.testing.assert_allclose(resolved(ramp, colours=grey * 6, seen='background'),
                                  [(0.9, 0.4, 0.4, 1.5), (0.9, 0.4, 0.4, 0.75), (0.9, 0.4, 0.4, 0),
                                   (0.65, 0.4, 0.9, 0.5), (0.4, 0.4, 1.4, 1), (0.4, 0.4, 1.4, 1)], atol=0.005)
    for invalid in ([], (1, 2), (1, 2, 3, 4, 5), [red, 'blue']):
        with pytest.raises(TypeError):
            style(background=invalid)


@pytest.mark.style_internal
def test_background_stops_mix_rules_and_tuples_internal():
    red = (0.5, 0, 0, 0.5)
    assert style(background=red).background is style(background=red).background


@pytest.mark.style_internal
def test_a_starting_colour_propagates_through_children(rules):
    def view():
        pass
    view.__gui__ = True
    view.__gui_definition__ = (view, {})
    view.__module__, view.__qualname__ = 'app', 'view1'
    look = style(background=0.9)
    look(view)
    owner, levels = surface({1: 0, 2: 1})
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(look.background, None, False)]
    assert owner.captures[2].told == [(look.background, None, False)]      # the views inside follow it
    with pytest.raises(TypeError):
        style(background=(1, 2))


@pytest.mark.style_internal
def test_an_immediate_root_gives_its_rule_to_every_view(rules):
    owner, levels = surface({1: 0})
    rule = lambda parent, delta: parent
    rules['app:root'] = row(rule)
    owner.imgui_input.root = 'app:root'
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(rule, None, False)]


@pytest.mark.style_internal
def test_a_tint_is_the_one_its_run_styled_as_bright_and_wide_as_the_rule_made_it(rules):
    owner, levels = surface({1: 0})
    owner.stack.append(1)
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.2, 0.2, 0.2, 1.0)
    owner.captures[1].tint = (0.3, 1.4, -0.1, 1.0)
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.3, 1.4, -0.1, 1.0)
    assert levels.tint((0.2, 0.2, 0.2, 0.5)) == (0.2, 0.2, 0.2, 0.5)


@pytest.mark.style_internal
def test_views_inside_are_seated_when_the_fills_changed(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 1, 4: 1})
    parent = owner.captures[1]
    parent.seats = {2: 1, 3: 2}
    parent.end_view(True)
    assert owner.woken == [] and owner.later == []                     # the same fills as last time
    parent.moved = True
    parent.end_view(True)
    assert owner.woken == [2]                                          # styled on another level: runs now
    assert owner.later == [3]                                          # ran in this frame already: runs in the next


@pytest.mark.style_internal
def test_an_edited_rule_runs_every_view_again(rules):
    owner, levels = surface({1: 0, 2: 1})
    levels.refresh()
    assert owner.woken == []
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert sorted(owner.woken) == [1, 2]


@pytest.mark.style_internal
def test_a_view_recorded_before_the_first_style_gets_a_recorder_that_takes_one(rules):
    owner, levels = surface({1: 0})
    closed = []
    owner.captures[1] = SimpleNamespace(close=lambda: closed.append(1))     # the binding's own recorder
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert closed == [1] and 1 not in owner.captures and owner.woken == [1]


@pytest.mark.style_internal
def test_an_app_without_a_style_records_with_the_binding(rules):
    owner, levels = surface({1: 0})
    rules.clear()
    assert type(levels.capture(1)) is Base


@pytest.mark.style_internal
def test_a_pushed_style_is_told_for_the_rest_of_the_run_and_popped_last_first(rules):
    owner, levels = surface({1: 0})
    own, lift, square = (lambda parent, delta: parent), (lambda parent, delta: parent + 1), (lambda parent, delta: 0.0)
    rules['app:view1'] = row(own)
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    raised, squared = style(background=lift), style(radius=square)
    with raised:
        assert scope.told[-1] == ('now', lift, None)
        squared.push()                                          # only a radius: the background under it holds
        assert scope.told[-1] == ('now', lift, square)
        with pytest.raises(RuntimeError):
            raised.pop()                                        # not the last one pushed
        squared.pop()
        assert scope.told[-1] == ('now', lift, None)
    assert scope.told[-1] == ('now', own, None)                 # what the run began with
    with pytest.raises(RuntimeError):
        raised.pop()                                            # not pushed
    raised.push()                                               # left on: it ends with the body
    assert relative_style.OPEN[0] == 1
    scope.end_view(True)
    assert relative_style.OPEN[0] == 0 and not levels.stacks


@pytest.mark.style_internal
def test_rules_with_the_same_code_and_captures_are_one_rule(rules):
    def made(step):
        return style(background=lambda parent, delta: parent + delta + step)
    assert made(0.1).background is made(0.1).background         # a lambda written in a body, run after run
    assert made(0.1).background is not made(0.2).background
    holds = lambda parent, delta, table=[]: parent              # what it captured has no hash: it is itself
    assert style(background=holds).background is holds


@pytest.mark.style_internal
def test_rules_bound_to_other_things_are_other_rules(rules):
    class Theme:
        __hash__ = None                         # as a dataclass has none: it is told apart by which thing it is

        def __init__(self, room):
            self.room = room

        def margin(self, parent, delta):
            return parent + self.room

    small, large = Theme(4.0), Theme(12.0)
    one, other = style(margin=small.margin), style(margin=large.margin)
    assert one.margin is style(margin=small.margin).margin      # read from the same thing run after run: one rule
    assert other.margin is not one.margin and other.margin(0.0, 0.0) == 12.0


@pytest.mark.style_internal
def test_rules_with_other_keyword_defaults_are_other_rules(rules):
    def made(room):
        return style(margin=lambda parent, *, room=room: parent + room)
    one, other = made(4.0), made(12.0)
    assert one.margin is made(4.0).margin
    assert other.margin is not one.margin and other.margin(0.0) == 12.0
    # A hotswap replaces a function's code and defaults in place: it stays the rule it was.
    rule = one.margin
    rule.__code__, rule.__kwdefaults__ = (lambda parent, *, room=0.0: parent - room).__code__, {'room': 2.0}
    assert style(margin=rule).margin is rule and rule(0.0) == -2.0


@pytest.mark.style_internal
def test_a_view_called_under_a_pushed_style_has_it_until_it_is_called_without(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2})
    own, lift = (lambda parent, delta: parent), (lambda parent, delta: parent + 1)
    rules['app:view1'] = row(own)
    for node in (1, 2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    assert not levels.tell(2, 1)                                # nothing pushed: nothing to tell
    with style(background=lift):
        assert levels.tell(2, 1) and owner.woken == [2, 3]      # it and the view inside it run again
        assert not levels.tell(2, 1)                            # the same rule in the next run: nothing new
    for node in (2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert owner.captures[node].told[-1] == (lift, None, False)
    assert levels.tell(2, 1) and not levels.pushed              # called outside the block again
    owner.captures[3].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[3].told[-1] == (own, None, False)


@pytest.mark.style_internal
def test_a_pushed_colour_is_for_the_views_called_under_it_at_any_depth(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2, 4: 3})
    own = lambda parent, delta: parent
    paper, ink = (0.9, 0.9, 0.8), (0.1, 0.1, 0.2)
    rules['app:view1'] = row(own)
    for node in (1, 2, 3, 4):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    with style(background=paper):
        assert levels.tell(2, 1) and owner.woken == [2, 3, 4]       # it and the views inside it run again
        assert not levels.tell(2, 1)                                # the same colour in the next run: nothing new
        owner.captures[2].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert owner.captures[2].told[-1] == (style(background=paper).background, None, False)
        owner.stack.append(2)
        owner.captures[3].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert owner.captures[3].told[-1] == (style(background=paper).background, None, False)
        with style(background=ink):                                       # a colour in a view under a colour
            assert levels.tell(3, 2)
            owner.captures[3].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
            assert owner.captures[3].told[-1] == (style(background=(1, 1, 1)).background, None, False)
            with style(background=own):                             # the nested rule overrides the colour
                assert levels.tell(4, 2)
                owner.captures[4].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
                assert owner.captures[4].told[-1] == (own, None, False)
        owner.stack.pop()
    owner.woken.clear()
    with style(background=ink):                                           # another colour where it is called: told anew
        assert levels.tell(2, 1) and 2 in owner.woken
    assert levels.tell(2, 1) and 2 not in levels.pushed             # called outside a block again
    owner.captures[2].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[2].told[-1] == (own, None, False)


@pytest.mark.style_internal
def test_a_colour_pushed_outside_a_view_is_for_the_views_called_there(rules):
    owner, levels = surface({1: 0})
    paper = (0.9, 0.9, 0.8)
    with style(background=paper):                                         # the body of an immediate root: no view runs
        assert levels.tell(1, 0)
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told[-1] == (style(background=paper).background, None, False)


@pytest.mark.style_internal
def test_a_style_pushed_outside_a_view_is_for_the_views_called_there(rules):
    owner, levels = surface({1: 0})
    lift = lambda parent, delta: parent + 1
    with style(background=lift):                                # the body of an immediate root: no view runs
        assert levels.tell(1, 0)
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told[-1] == (lift, None, False)
    assert not relative_style.LOOSE.get() and relative_style.OPEN[0] == 0


@pytest.mark.style_internal
def test_a_view_under_no_style_is_styled_from_the_run_after_its_first_push(rules):
    owner, levels = surface({1: 0})
    lift = lambda parent, delta: parent + 1
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert scope.told == [(None, None, False)]                  # as written, and nothing to push on
    owner.stack.append(1)
    with style(background=lift):
        pass
    assert owner.later == [1] and scope.told == [(None, None, False)]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert scope.told[-1] == (relative_style.written, None, False)
    with style(background=lift):
        assert scope.told[-1] == ('now', lift, None)


def pixels(cache, node, width, height):
    """A view's texture as linear RGBA floats, top row first."""
    from OpenGL import GL as gl
    previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
    gl.glBindTexture(gl.GL_TEXTURE_2D, cache.gpu.texture(node))
    try:
        data = gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, gl.GL_FLOAT)
        return numpy.flipud(numpy.frombuffer(data, dtype=numpy.float32).reshape(height, width, 4))
    finally:
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)


def light(grey):
    from meltygui import hdr_color
    return [hdr_color.srgb_to_linear(grey)] * 3



def test_background_stops_cross_view_boundaries(rules, monkeypatch):
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes = RetainedGui(calibration=False), {}
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0, 0, 0))

    def card():
        nodes['card'] = cache.current
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(40, 0, 120, 40, (0, 0, 0))
        chip(left=90, top=10)

    # `@style` above `@gui`, for the body run here.
    style(background=[(0.5, 0, 0, -0.5), (0.4, 0, 0, -1),
                      lambda parent: (parent.r, parent.g, parent.b, parent.a + 0.25)])(gui(card))
    card = cache.gui(width=120, height=40, tint=(0, 0, 0, 1))(card)
    try:
        card()
        panel = pixels(cache, nodes['card'], 120, 40)
        assert panel[20, 30, 3] == pytest.approx(0.5, abs=0.01)
        assert panel[20, 70, 3] == pytest.approx(0.5, abs=0.01)
        red, green, blue, alpha = pixels(cache, nodes['chip'], 20, 20)[10, 10]
        assert alpha == pytest.approx(0.25, abs=0.01)
        assert red > green and red > blue
    finally:
        cache.close()


def test_styled_views_reach_the_raster(rules, monkeypatch):
    """The real path: a tinted view, a box in it, text and a child view in the box, a wide colour."""
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes = RetainedGui(calibration=False), {}
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def card():
        nodes['card'] = cache.current
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(40, 0, 120, 40, (0.2, 0.2, 0.2, 1.0))        # a box: a level on the tint
        draw_list.add_rect_filled(50, 4, 53, 36, (0.5, 0.5, 0.5, 1.0))         # thin: a mark on the box
        draw_list.add_rect_filled(4, 4, 14, 36, (0.9, 0.9, 0.9, 1.0))          # a level on the tint, past white
        chip(left=90, top=10)

    style(background=lambda parent, delta: parent + delta + 0.1)(gui(card))     # `@style` above `@gui`, for the body run here
    card = cache.gui(width=120, height=40, tint=(0.2, 0.2, 0.2, 1.0))(card)
    try:
        card()
        image = pixels(cache, nodes['card'], 120, 40)
        numpy.testing.assert_allclose(image[20, 30, :3], light(0.3), atol=0.02)     # the tint: a step over the window
        numpy.testing.assert_allclose(image[20, 70, :3], light(0.4), atol=0.02)     # the box in it: another
        # A mark keeps its 0.3 over the box: today's rule makes a fill this thin no level of its own.
        numpy.testing.assert_allclose(image[20, 51, :3], light(0.7), atol=0.02)
        numpy.testing.assert_allclose(image[20, 9, :3], light(1.1), rtol=0.05)      # 0.7 over the tint, a step: past white
        assert image[20, 9, 0] > 1.0                                                # and not held at white
        # The child sits on the box, 0.4: its own fill of the same colour is one more step.
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.5), atol=0.02)
    finally:
        cache.close()


def test_a_view_mounted_after_its_parent_ran_sits_on_the_parent_fill(rules, monkeypatch):
    """A list that grows (a dict row opened): the view it mounts below its old height runs after it,
    alone, and is styled on the box that holds it once the next frame has run it again."""
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, opened, alone = RetainedGui(calibration=False), {}, [False], []
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        alone.append(len(cache.stack) == 1)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def column():
        nodes['column'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 120, 60 if opened[0] else 20, (0.2, 0.2, 0.2, 1.0))
        imgui.dummy(120, 20)
        if opened[0]:
            chip(left=10, top=30)
            imgui.dummy(120, 40)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            column()
        cache.flush()

    style(background=lambda parent, delta: parent + delta + 0.1)(gui(column))   # `@style` above `@gui`, for the body run here
    column = cache.gui(width=120, height=None, scroll=True)(column)
    try:
        frame()
        opened[0] = True
        cache.invalidate(column)
        frame()
        assert alone == [True]                              # the precondition: mounted after the column's run, alone
        frame()
        # The box is a step over the window, 0.3; the chip's own fill of the same colour one more over the box.
        numpy.testing.assert_allclose(pixels(cache, nodes['column'], 120, math.ceil(cache.graph.rect(nodes['column'])[3]))[45, 60, :3], light(0.3), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.4), atol=0.02)
    finally:
        cache.close()


@pytest.mark.parametrize('bare', [False, True])
def test_a_pushed_style_reaches_the_raster(rules, monkeypatch, bare):
    """The real path, under no `@style`, and (`bare`) in an app that has none at all: a block and a
    push style the fills drawn in them and the view called there, and nothing else."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    if bare:
        rules.clear()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []
    cache.melty_colors()
    lift = style(background=lambda parent, delta: parent + delta + 0.1)

    @cache.gui(width=20, height=20)
    def chip(input_value: str):
        nodes[input_value] = cache.current
        runs.append(input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=200, height=40)
    def card():
        nodes['card'] = cache.current
        runs.append('card')
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(0, 0, 40, 40, (0.2, 0.2, 0.2, 1.0))           # before the block: as written
        with style(background=lambda parent, delta: parent + delta + 0.1):      # written here, in every run
            draw_list.add_rect_filled(50, 0, 90, 40, (0.2, 0.2, 0.2, 1.0))
            chip('in', left=60, top=10)
        lift.push()
        draw_list.add_rect_filled(100, 0, 140, 40, (0.2, 0.2, 0.2, 1.0))
        lift.pop()
        draw_list.add_rect_filled(150, 0, 190, 40, (0.2, 0.2, 0.2, 1.0))        # after: as written
        chip('out', left=160, top=10)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    try:
        for _ in range(4):
            frame()
        image = pixels(cache, nodes['card'], 200, 40)
        numpy.testing.assert_allclose(image[20, 20, :3], light(0.2), atol=0.02)
        numpy.testing.assert_allclose(image[20, 55, :3], light(0.3), atol=0.02)     # in the block: a step
        numpy.testing.assert_allclose(image[20, 120, :3], light(0.3), atol=0.02)    # between push and pop: a step
        numpy.testing.assert_allclose(image[20, 155, :3], light(0.2), atol=0.02)
        # The view called in the block sits on the styled box and has the rule: one more step. The other is as written.
        numpy.testing.assert_allclose(pixels(cache, nodes['in'], 20, 20)[10, 10, :3], light(0.4), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['out'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)
        del runs[:]
        frame()
        assert runs == []                                                           # settled: nothing runs when idle
        cache.invalidate(card)
        frame()
        assert runs == ['card']                                 # the lambda of the block is the same rule: its view stays
    finally:
        cache.close()


@pytest.mark.parametrize('how', ['block', 'captured', 'decorator'])
def test_a_rule_that_reads_a_live_value_shows_it_when_its_body_runs(rules, monkeypatch, how):
    """A rule reads a setting instead of capturing it: when the body that pushes it (or the view
    under its `@style`) runs again, what was drawn with the old answers is drawn with the new ones,
    the view inside included, and nothing runs after that."""
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []

    class Setting:
        step = 0.1

    cache.melty_colors()
    imgui.forget_styles()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def content():
        imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 40, (0.2, 0.2, 0.2, 1.0))
        chip(left=40, top=10)

    def card():
        nodes['card'] = cache.current
        runs.append('card')
        if how == 'block':
            with style(background=lambda parent, delta: parent + delta + Setting.step):
                content()
        elif how == 'captured':
            step = Setting.step                     # read in the body: each value is another rule
            with style(background=lambda parent, delta: parent + delta + step):
                content()                           # the view called here is told, though its call is the same
        else:
            content()

    if how == 'decorator':
        style(background=lambda parent, delta: parent + delta + Setting.step)(gui(card))   # `@style` above `@gui`
    card = cache.gui(width=100, height=40)(card)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    def shown():
        return (pixels(cache, nodes['card'], 100, 40)[20, 10, :3], pixels(cache, nodes['chip'], 20, 20)[10, 10, :3])

    try:
        for _ in range(4):
            frame()
        box, inner = shown()
        numpy.testing.assert_allclose(box, light(0.3), atol=0.02)
        numpy.testing.assert_allclose(inner, light(0.4), atol=0.02)
        Setting.step = 0.2                                     # the setting changes, and its view runs
        cache.invalidate(card)
        del runs[:]
        frame()
        frame()
        box, inner = shown()
        numpy.testing.assert_allclose(box, light(0.4), atol=0.02)
        numpy.testing.assert_allclose(inner, light(0.6), atol=0.02)
        assert runs.count('card') == 1
        del runs[:]
        frame()
        assert runs == []                                   # the same answers: nothing runs
    finally:
        cache.close()


def first_push(rules, monkeypatch, late):
    """The app of the next two tests, run to the frame of its first push: an app with no `@style`
    whose first block comes in the first frame, as the tree runs, or (`late`) in a view woken on its
    own, which runs in the input pass ahead of the tree. (cache, frame, runs, nodes, chip)"""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    rules.clear()
    cache, runs, nodes, shown = RetainedGui(calibration=False), [], {}, [not late]
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip(input_value: str):
        nodes[input_value] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=200, height=40)
    def card():
        runs.append('card')
        chip('before', name='before', left=0, top=10)
        if shown[0]:
            with style(background=lambda parent, delta: parent + delta + 0.1):
                chip('in', name='in', left=60, top=10)

    @cache.gui(width=200, height=40)
    def root():
        runs.append('root')
        card()

    def frame():
        del runs[:]
        cache._take_later()
        cache.flush()
        with cache.frame():
            root()
        cache.flush()
        return cache.executor.end_frame()

    try:
        if late:
            assert frame() is None and frame() is None and runs == []
            shown[0] = True
            cache.invalidate(card)
            assert frame() is None and sorted(runs) == ['card', 'chip']                 # the push: each once
        else:
            assert frame() is None and sorted(runs) == ['card', 'chip', 'chip', 'root']
    except BaseException:
        cache.close()
        raise
    return cache, frame, runs, nodes, chip


@pytest.mark.parametrize('late', [False, True])
def test_the_first_push_of_an_app_runs_no_view_twice_in_a_frame(rules, monkeypatch, late):
    """An app with no `@style`: its first block gives every view a recorder that takes a style, in
    the next frame, never by a second run in the frame that pushed. The block comes in the first
    frame, as the tree runs, or (`late`) in a view woken on its own, which runs in the input pass
    ahead of the tree. A view the next frame's input runs has its recorder by then: the tree does
    not run it again, and the view called in the block is drawn with it."""
    cache, frame, runs, nodes, chip = first_push(rules, monkeypatch, late)
    try:
        cache.invalidate(chip)                                  # as input would: they run in the next input pass
        assert frame() is None and runs.count('chip') == 2      # each once
        frame()
        assert frame() is None and runs == []
        # The view called in the block has its rule, a step over its fill; the other is as written.
        numpy.testing.assert_allclose(pixels(cache, nodes['in'], 20, 20)[10, 10, :3], light(0.3), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['before'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)
    finally:
        cache.close()


@pytest.mark.style_internal
@pytest.mark.parametrize('late', [False, True])
def test_the_first_push_of_an_app_swaps_every_recorder_in_the_next_frame(rules, monkeypatch, late):
    """Stock's way to the test above (`Levels.refresh`): in the frame after the push every view runs
    once, with a recorder that takes a style."""
    cache, frame, runs, nodes, chip = first_push(rules, monkeypatch, late)
    try:
        cache.invalidate(chip)
        assert frame() is None and sorted(runs) == ['card', 'chip', 'chip', 'root']     # the recorders: each once
        assert all(scope.__class__ is cache.levels.kind for scope in cache.captures.values())
    finally:
        cache.close()


def test_a_view_is_told_when_the_push_around_its_call_comes_or_goes(rules, monkeypatch):
    """The call of the view inside is the same in every run, so it is finished natively and never
    reaches the wrapper that tells it: a body that pushes another number of styles than in its last
    run runs once more, in the next frame, with all it calls told anew."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs, lifted = RetainedGui(calibration=False), {}, [], [False]
    cache.melty_colors()
    lift = style(background=lambda parent, delta: parent + delta + 0.1)

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=100, height=40)
    def card():
        runs.append('card')
        if lifted[0]:
            lift.push()
        chip(left=40, top=10)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    def shown():
        return pixels(cache, nodes['chip'], 20, 20)[10, 10, :3]

    try:
        for _ in range(3):
            frame()
        numpy.testing.assert_allclose(shown(), light(0.2), atol=0.02)
        for lifted[0], grey in ((True, 0.3), (False, 0.2)):
            cache.invalidate(card)
            frame()
            frame()
            numpy.testing.assert_allclose(shown(), light(grey), atol=0.02)
            del runs[:]
            frame()
            frame()
            assert runs == []                               # told, and the native path again
    finally:
        cache.close()


def test_pop_rejects_a_missing_or_out_of_order_push():
    outer, inner = style(), style()
    with pytest.raises(RuntimeError):
        outer.pop()
    with outer, inner:
        with pytest.raises(RuntimeError):
            outer.pop()


def test_a_pushed_style_gives_back_the_style_around_it_one_property_at_a_time(rules, monkeypatch):
    """The real path of `test_a_pushed_style_is_told_for_the_rest_of_the_run_and_popped_last_first`:
    over the view's own `@style`, a block, a push of a radius alone in it and a push left on, read
    back from the fills each drew. Offsets add alike whether scopes replace or layer."""
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []
    cache.melty_colors()
    raised, squared = style(background=0.2), style(radius=lambda parent, delta: 0.0)

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def card():
        nodes['card'] = cache.current
        runs.append('card')
        draw_list = imgui.get_window_draw_list()

        def fill(left):
            draw_list.add_rect_filled(left, 0, left + 40, 40, (0.2, 0.2, 0.2, 1.0), 10)

        fill(0)                                                 # the view's own style
        with raised:
            fill(50)                                            # and the block's over it
            squared.push()                                      # a radius alone: the background under it holds
            fill(100)
            squared.pop()
            fill(150)
        fill(200)                                               # what the run began with
        raised.push()                                           # left on: it ends with the body
        fill(250)

    style(background=0.1)(gui(card))                            # `@style` above `@gui`, for the body run here
    card = cache.gui(width=300, height=40)(card)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
            chip(left=0, top=50)                                # called after it: as written
        cache.flush()

    def check():
        image = pixels(cache, nodes['card'], 300, 40)
        for left, grey, rounded in ((0, 0.3, True), (50, 0.5, True), (100, 0.5, False), (150, 0.5, True),
                                    (200, 0.3, True), (250, 0.5, True)):
            corner, middle = image[1, left + 1], image[20, left + 20]
            numpy.testing.assert_allclose(middle[:3], light(grey), atol=0.02)
            assert numpy.allclose(corner, middle, atol=0.02) == (not rounded)     # a square corner is filled
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)

    try:
        for _ in range(4):
            frame()
        check()
        cache.invalidate(card)                                  # its next run begins with its own style again
        frame()
        frame()
        check()
        del runs[:]
        frame()
        assert runs == []
    finally:
        cache.close()


def test_a_style_pushed_around_a_call_is_for_the_views_inside_until_the_call_moves_out(rules, monkeypatch):
    """The real path of `test_a_view_called_under_a_pushed_style_has_it_until_it_is_called_without` and
    `test_a_pushed_colour_is_for_the_views_called_under_it_at_any_depth`: a block around a call styles
    the view and the views it calls. A block in that view adds to it, a constant there is its colour
    under any offset, another block where it is called restyles them all, and the call moved out
    has the `@style` around it again. No view runs twice in a frame. Repeating the same block
    after settling runs no children."""
    import contextlib
    import meltygui_imgui as imgui
    from meltygui import gui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs, where = RetainedGui(calibration=False), {}, [], [None]
    cache.melty_colors()

    @cache.gui(width=12, height=12)
    def dot(input_value: str):
        nodes[input_value] = cache.current
        runs.append(input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 12, 12, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=60, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 60, 20, (0.2, 0.2, 0.2, 1.0))
        dot('plain', left=2, top=4)
        with style(background=0.2):                             # a colour in a view under a colour: they add
            dot('nested', left=22, top=4)
        with style(background=lambda: (0.9, 0.9, 0.9)):         # a constant: its colour under any offset
            dot('constant', left=42, top=4)

    def card():
        runs.append('card')
        with contextlib.nullcontext() if where[0] is None else style(background=where[0]):
            chip(left=20, top=10)                               # one call, in the block or out of it

    style(background=0.1)(gui(card))                            # `@style` above `@gui`, for the body run here
    card = cache.gui(width=100, height=40)(card)

    def frame():
        start = len(runs)
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()
        current = runs[start:]
        assert len(current) == len(set(current)), current

    def shown(name):
        width, height = (60, 20) if name == 'chip' else (12, 12)
        # The chip's centre is covered by the nested dot. Sample the gap beside it.
        x = 18 if name == 'chip' else width // 2
        return pixels(cache, nodes[name], width, height)[height // 2, x, :3]

    try:
        # The block where the chip is called, then the grey of the chip and its plain dot, and of the dot in its block.
        for where[0], outer, nested in ((0.2, 0.5, 0.7), (0.4, 0.7, 0.9), (None, 0.3, 0.5), (0.2, 0.5, 0.7)):
            del runs[:]
            cache.invalidate(card)
            for _ in range(4):
                frame()
            for name, grey in (('chip', outer), ('plain', outer), ('nested', nested), ('constant', 0.9)):
                numpy.testing.assert_allclose(shown(name), light(grey), atol=0.02)
            assert {'chip', 'plain', 'nested'} <= set(runs)
            del runs[:]
            frame()
            assert runs == []                                   # settled: nothing runs when idle
            cache.invalidate(card)
            frame()
            assert runs == ['card']                             # the same block: the views inside stay
    finally:
        cache.close()


@pytest.mark.parametrize('background', [(0.1, 0.1, 0.1), lambda parent, delta: parent + delta + 0.1],
                         ids=['colour', 'rule'])
def test_a_style_pushed_in_an_immediate_root_is_for_the_views_called_there(rules, monkeypatch, background):
    """The real path of `test_a_colour_pushed_outside_a_view_is_for_the_views_called_there` and
    `test_a_style_pushed_outside_a_view_is_for_the_views_called_there`: a block written in the body
    of an immediate root (the host's frame, where no view runs) styles the view called in it and
    not the one after it, and runs nothing when idle."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip(input_value: str):
        nodes[input_value] = cache.current
        runs.append(input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            with style(background=background):                  # no view runs here
                chip('in', left=0, top=0)
            chip('after', left=40, top=0)
        cache.flush()

    try:
        for _ in range(4):
            frame()
        numpy.testing.assert_allclose(pixels(cache, nodes['in'], 20, 20)[10, 10, :3], light(0.3), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['after'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)
        del runs[:]
        frame()
        assert runs == []
    finally:
        cache.close()


def test_a_pushed_margin_alone_draws_the_colours_as_written(rules, monkeypatch):
    """The real path of `test_a_pushed_margin_alone_styles_no_colour`: a block that gives only a
    margin leaves the fills drawn in it and the view called there as written."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=100, height=40)
    def card():
        nodes['card'] = cache.current
        runs.append('card')
        with style(margin=4):
            imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 40, (0.2, 0.2, 0.2, 1.0))
            chip(left=40, top=10)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    try:
        for _ in range(4):
            frame()
        numpy.testing.assert_allclose(pixels(cache, nodes['card'], 100, 40)[20, 20, :3], light(0.2), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)
        del runs[:]
        frame()
        assert runs == []
    finally:
        cache.close()


@pytest.mark.style_internal
def test_a_rule_goes_with_the_last_thing_that_holds_it(rules, monkeypatch):
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))
    edits, known = relative_style.EDITS[0], len(relative_style.RULES)
    held = None
    for step in range(5000):                # a slider dragged: every value it passes is another rule
        held = style(background=lambda parent, delta, step=step: parent + delta + step)
    assert len(relative_style.RULES) == known + 1               # only the one a style still holds
    assert len(gone) == 4999                                    # the binding dropped the others' answers
    assert relative_style.EDITS[0] == edits                     # and no view ran again for it
    last = id(held.background)
    del held
    assert gone[-1] == last and len(relative_style.RULES) == known


@pytest.mark.style_internal
def test_a_pushed_rule_is_kept_until_the_body_pushes_another(rules, monkeypatch):
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))
    owner, levels = surface({1: 0})
    rules['app:view1'] = row(lambda parent, delta: parent)
    scope = owner.captures[1]

    def run(step):
        """The body of view 1, with a block whose rule captured `step`."""
        scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        owner.stack.append(1)
        with style(background=lambda parent, delta: parent + delta + step):
            told = scope.told[-1][1]
        owner.stack.pop()
        scope.end_view(True)
        del scope.told[:]                       # the stand-in's notes hold the rules it was told
        return id(told)

    first = run(0.1)
    assert run(0.1) == first and not gone       # the same rule run after run: its answers are kept
    second = run(0.2)
    assert gone == [first]                      # the body pushes another: the old one goes
    assert run(0.2) == second and gone == [first]


@pytest.mark.style_internal
def test_a_rule_that_is_no_function_is_itself(rules, monkeypatch):
    import functools
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))

    class Fixed:
        __slots__ = ()                          # takes no weak reference

        def __call__(self, parent, delta):
            return parent

    fixed = Fixed()
    assert style(background=fixed).background is fixed
    part = functools.partial(lambda step, parent, delta: parent + delta + step, 0.1)
    watched = len(relative_style.WATCHED)
    for run in range(3):                        # a named one, given to a style in every run
        assert style(background=part).background is part
    assert len(relative_style.WATCHED) == watched + 1
    last = id(part)
    del part
    assert gone == [last] and len(relative_style.WATCHED) == watched


def test_a_rule_names_its_arguments():
    """A rule is given the arguments its signature names (meltygui-imgui: `style_arguments`), and a
    name that is none of them is refused where the style is written."""
    style(background=lambda parent: parent, radius=lambda: 2.0)
    style(background=lambda delta, parent, lift=0.1: parent + delta + lift)
    with pytest.raises(TypeError, match='parent, delta'):
        style(background=lambda parent, width: parent)
    with pytest.raises(TypeError, match='parent, delta'):
        style(radius=lambda corner: corner)


FOUR = (4.0, 4.0, 4.0, 4.0)


def test_a_margin_is_a_number_four_sides_or_a_rule():
    for taken in (4, (1, 2, 3, 4), lambda parent: parent + 2.0):
        style(margin=taken)
    for wrong in ((1, 2), '4', float('inf'), (1, 2, 3, float('nan'))):
        with pytest.raises(TypeError):
            style(margin=wrong)
    with pytest.raises(TypeError, match='parent, delta'):
        style(margin=lambda width: 1.0)


@pytest.mark.style_internal
def test_a_margin_rule_may_name_kind_and_depth():
    """A margin rule written for which elements take it, kept apart for compatibility
    with the current margin API (docs/GUI_STYLING.md#levels-and-margins)."""
    style(margin=lambda parent, kind, depth: parent + 4.0 if kind == 'box' and depth < 2 else None)


@pytest.mark.style_internal
def test_a_margin_is_kept_as_four_sides_or_the_kept_rule():
    assert style(margin=4).margin == FOUR
    assert style(margin=(1, 2, 3, 4)).margin == (1.0, 2.0, 3.0, 4.0)
    rule = lambda parent: parent + 2.0
    assert style(margin=rule).margin is relative_style.kept(rule)
    picks = lambda parent, kind, depth: parent + 4.0 if kind == 'box' and depth < 2 else None
    assert relative_style.named(picks) == ('parent', 'kind', 'depth')      # which elements take it is the rule's to say
    assert style(margin=picks).margin is relative_style.kept(picks)


@pytest.mark.style_internal
def test_a_run_is_told_the_nearest_margin_when_it_is_another(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 0})
    rules['app:view1'] = row(margin=FOUR)
    for node in (1, 2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert ('margin', FOUR) in owner.captures[1].told and ('margin', FOUR) in owner.captures[2].told
    assert not any(told[0] == 'margin' for told in owner.captures[3].told)
    # A margin alone styles no colour: the view is drawn as it was without one.
    assert owner.captures[1].told[-1][0] is None
    told = len(owner.captures[1].told)
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert [entry[0] for entry in owner.captures[1].told[told:]] == [None]      # four sides are told once
    rules['app:view1'] = row(margin=None)
    relative_style.EDITS[0] += 1
    levels.refresh()
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert ('margin', None) in owner.captures[1].told


@pytest.mark.style_internal
def test_a_pushed_margin_is_told_for_the_rest_of_the_run(rules):
    owner, levels = surface({1: 0, 2: 1})
    rules['app:view1'] = row(lambda parent, delta: parent)
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    with style(margin=4):
        assert scope.told[-1] == ('margins', FOUR)
        assert levels.tell(2, 1)                                # a view called in the block has it
        assert levels.rule(2, 'app:view2', 'margin') == FOUR
        with style(margin=(1, 2, 3, 4)):
            assert scope.told[-1] == ('margins', (5.0, 6.0, 7.0, 8.0))
        assert scope.told[-1] == ('margins', FOUR)
    assert scope.told[-1] == ('margins', None)                  # what the run began with
    scope.end_view(True)
    # The same margin written again in the next run tells the views called under it nothing new.
    owner.woken.clear()
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    with style(margin=4):
        assert not levels.tell(2, 1)
    assert not owner.woken


@pytest.mark.style_internal
def test_an_inset_view_has_the_binding_paint_its_tint(rules):
    owner, levels = surface({1: 0})
    owner.stack.append(1)
    scope = owner.captures[1]
    owner.invocations[1] = (None, {'width': None, 'height': 40.0})
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.2, 0.2, 0.2, 1.0)        # not inset: the raster paints it
    scope.inset = True
    assert levels.tint((0.2, 0.2, 0.2, 0.5)) == (0.0, 0.0, 0.0, 0.0)
    assert scope.painted == ((0.2, 0.2, 0.2, 0.5), True, False)             # as wide as its content
    scope.tint = (0.3, 1.4, -0.1, 1.0)
    owner.invocations[1] = (None, {'width': 100.0, 'height': None, 'wrap_height': 8192.0})
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.0, 0.0, 0.0, 0.0)
    assert scope.painted == ((0.3, 1.4, -0.1, 1.0), False, True)            # as the run styled it
    del scope.painted
    assert levels.tint((0.0, 0.0, 0.0, 0.0)) == (0.0, 0.0, 0.0, 0.0) and not hasattr(scope, 'painted')


@pytest.mark.style_internal
def test_a_margin_rule_is_told_as_each_run_begins_with_the_view_around(rules):
    """A rule's code can be replaced in place, and its answer is made of the margin of the view
    around it: both are the binding's to find, each run."""
    owner, levels = surface({1: 0, 2: 1})
    rule = relative_style.kept(lambda parent: parent + 2.0)
    rules['app:view1'] = row(margin=rule)
    child = owner.captures[2]
    for _ in range(2):
        told = len(child.told)
        child.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert [entry[:2] for entry in child.told[told:]][:2] == [('margin', rule), ('around', 1)]
    told = len(owner.captures[1].told)
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert not any(entry[0] == 'around' for entry in owner.captures[1].told[told:])      # a root has none


@pytest.mark.style_internal
def test_a_pushed_margin_alone_styles_no_colour(rules):
    owner, levels = surface({1: 0})
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    with style(margin=4):
        assert scope.told[-1] == ('margins', FOUR)              # in this run, with no rule of colours
    assert scope.told[-1] == ('margins', None) and not owner.later
    scope.end_view(True)
    del owner.later[:]                                          # (a body with another number of pushes runs once more)
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert scope.rule is None
    with style(background=lambda parent, delta: parent):        # a colour pushed there styles it, from its next run
        pass
    assert owner.later == [1]


@pytest.mark.style_internal
def test_a_view_that_cascades_is_told_to_the_graph_once(rules):
    owner, levels = surface({1: 0})
    told = []
    owner.graph.cascade = lambda node, capture: told.append((node, capture))
    scope = owner.captures[1]
    scope.begin_view(10, 10, 0, 0, b'')
    scope.end_view(True)
    assert told == []
    scope.cascaded = True
    for _ in range(2):
        scope.begin_view(10, 10, 0, 0, b'')
        scope.end_view(True)
    assert told == [(1, scope)]
    scope.cascaded = False
    scope.begin_view(10, 10, 0, 0, b'')
    scope.end_view(True)
    assert told == [(1, scope), (1, None)]


@pytest.mark.style_internal
def test_a_view_with_a_margin_is_told_the_view_around_it_as_each_run_begins(rules):
    owner, levels = surface({1: 0, 2: 1})
    rules['app:view1'] = row(margin=FOUR)
    for _ in range(2):
        owner.captures[2].begin_view(10, 10, 0, 0, b'')
    assert owner.captures[2].told.count(('around', 1)) == 2     # its pointer is read through that view


@pytest.mark.style_internal
def test_a_view_that_scrolls_is_told_so_with_its_margin(rules):
    owner, levels = surface({1: 0, 2: 1}, scrolling={2})
    rules['app:view1'] = row(margin=FOUR)
    for node in (1, 2):
        owner.captures[node].begin_view(10, 10, 0, 0, b'')
    assert not owner.captures[1].scrolls and owner.captures[2].scrolls      # its containers have room past its height


@pytest.mark.style_internal
def test_negative_margin_block_in_scroll_view_uses_content_coordinates(rules):
    owner, levels = surface({1: 0}, scrolling={1})
    scope = owner.captures[1]
    owner.stack.append(1)
    owner.graph.state = lambda node: SimpleNamespace(scroll_offset=(0., 42.))
    scope.begin_view(100, 100, 0, 0, b'view')
    with style(margin=-3):
        assert scope.scrolled == (0., 42.)
        assert scope.scrolls
    scope.end_view(True)


@pytest.mark.style_internal
def test_a_view_that_scrolls_says_how_far_as_each_run_begins(rules):
    """Its children are laid out where they scroll and its fills painted where they are drawn:
    the binding finds which fill a child is on that far apart."""
    owner, levels = surface({1: 0, 2: 1}, scrolling={2})
    rules['app:view1'] = row(margin=FOUR)
    at = {2: (0.0, 60.0)}
    owner.graph.state = lambda node: SimpleNamespace(scroll_offset=at[node])
    for node in (1, 2):
        owner.captures[node].begin_view(10, 10, 0, 0, b'')
    assert owner.captures[1].scrolled is None and owner.captures[2].scrolled == (0.0, 60.0)
    at[2] = (0.0, 120.0)
    owner.captures[2].begin_view(10, 10, 0, 0, b'')
    assert owner.captures[2].scrolled == (0.0, 120.0)       # the margin is the one it was told: still said

    del rules['app:view1']                                  # no margin: nothing of its is moved
    owner, levels = surface({1: 0}, scrolling={1})
    owner.graph.state = None
    owner.captures[1].begin_view(10, 10, 0, 0, b'')
    assert owner.captures[1].scrolled is None


# --- fonts -------------------------------------------------------------------
def fonts_told(scope, since=0):
    """What a stand-in was told of fonts, from its entry `since` on."""
    return [entry for entry in scope.told[since:] if entry[0] in ('font', 'fonts', 'open', 'close')]


def test_a_font_size_is_a_number_or_a_rule():
    assert style(font_size=16).font_size == 16.0 and style(weight=700).weight == 700.0
    rule = lambda parent, delta: parent + delta - 1
    assert style(font_size=rule).font_size(18.0, 0.0) == 17.0
    assert style(weight=lambda parent: parent + 100).weight(400) == 500
    # A number out of range is taken, and held to the range where it is drawn, as a rule's answer is.
    assert style(font_size=0).font_size == 0.0 and style(font_size=-4).font_size == -4.0 and style(weight=1e20).weight == 1e20
    for wrong in ('16', ('16',), (), True, float('nan')):
        with pytest.raises(TypeError):
            style(font_size=wrong)
        with pytest.raises(TypeError):
            style(weight=wrong)
    with pytest.raises(TypeError, match='parent, delta'):
        style(font_size=lambda size: size)


@pytest.mark.style_internal
def test_a_font_size_rule_is_the_kept_rule():
    rule = lambda parent, delta: parent + delta - 1
    assert style(font_size=rule).font_size is relative_style.kept(rule)


@pytest.mark.style_internal
def test_a_run_is_told_its_font_and_the_view_around(rules):
    """A rule is every view's under the style. A number is the size of the view it is written
    above: the views inside are told to keep the font around them, as a pushed font keeps its
    offset. Each is told as its run begins, with the view it is called in."""
    owner, levels = surface({1: 0, 2: 1, 3: 0, 4: 3, 5: 0})
    rule = relative_style.kept(lambda parent, delta: parent + delta - 1)
    rules['app:view1'], rules['app:view3'] = row(font_size=rule), row(font_size=16.0, weight=700.0)
    for node in (1, 2, 3, 4, 5):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert fonts_told(owner.captures[1]) == [('font', rule, None, True, None)]
    assert fonts_told(owner.captures[2]) == [('font', rule, None, True, 1)]
    assert fonts_told(owner.captures[3]) == [('font', 16.0, 700.0, True, None)]
    assert fonts_told(owner.captures[4]) == [('font', None, None, True, 3)]
    assert fonts_told(owner.captures[5]) == []                              # under no font: nothing is told
    owner.captures[2].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert len(fonts_told(owner.captures[2])) == 2                          # a rule's code can be replaced in place
    # A loose block already applied its offset before calling the view.
    owner, levels = surface({6: 0, 7: 6})
    with style(font_size=20):
        assert levels.tell(6, 0)
        for node in (6, 7):
            owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert fonts_told(owner.captures[6]) == [('font', None, None, True, None)]
    assert fonts_told(owner.captures[7]) == [('font', None, None, True, 6)]


@pytest.mark.style_internal
def test_removing_a_font_tells_the_view_it_is_as_written_again(rules):
    owner, levels = surface({1: 0, 2: 1})
    rules['app:view1'] = row(font_size=16.0)
    for node in (1, 2):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    rules['app:view1'] = row()
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert sorted(owner.woken) == [1, 2]
    for node in (1, 2):
        told = len(owner.captures[node].told)
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert fonts_told(owner.captures[node], told) == [('font', None, None, False, node - 1 or None)]
        told = len(owner.captures[node].told)
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert fonts_told(owner.captures[node], told) == []                 # told once


@pytest.mark.style_internal
def test_a_pushed_font_is_a_block_of_the_run_and_the_font_of_the_views_called_in_it(rules):
    owner, levels = surface({1: 0, 2: 1})
    scope = owner.captures[1]
    rules['app:view1'] = row(font_size=16.0)
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    larger = relative_style.kept(lambda parent: parent + 2)
    told = len(scope.told)
    with style(font_size=larger):
        assert fonts_told(scope, told) == [('fonts', larger, None, True), ('open', True, False)]
        assert levels.tell(2, 1) and levels.rule(2, 'app:view2', 'font_size') is larger
        told = len(scope.told)
        with style(weight=700):                                             # the size of the block around it holds
            assert fonts_told(scope, told) == [('fonts', larger, 700.0, True), ('open', False, True)]
        with style(background=lambda parent, delta: parent):                # no font: no block, and nothing told
            pass
        told = len(scope.told)
    assert fonts_told(scope, told) == [('close',), ('fonts', 16.0, None, True)]    # what the run began with
    owner.stack.pop()
    # A view under no font takes one from the push on, and is as written again after it.
    owner, levels = surface({9: 0})
    scope = owner.captures[9]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(9)
    with style(font_size=20):
        assert fonts_told(scope) == [('fonts', 20.0, None, True), ('open', True, False)]
    assert fonts_told(scope)[2:] == [('close',), ('fonts', None, None, False)] and not owner.later


def test_a_pushed_font_holds_for_its_block_and_the_views_called_in_it(rules, typeface):
    """The real path of the test above: text in a block with a rule, and a view called there, take
    it; a block with a weight alone keeps its size, a block with no font leaves the text alone, and
    the view's own font comes back after the block."""
    from meltygui import gui, imgui

    @gui(height=30)
    def text(input_value: str):
        RAN.append(input_value)
        SEEN[input_value] = imgui.get_font_size()
        imgui.text(input_value)

    @style(font_size=-2)
    @gui(height=None)
    def panel():
        RAN.append('panel')
        SEEN['panel'] = imgui.get_font_size()
        with style(font_size=lambda parent: parent + 2):
            SEEN['block'] = imgui.get_font_size()
            text('inside')                                      # the rule is asked again as the view begins
            with style(weight=700):
                SEEN['weight'] = imgui.get_font_size()          # the size of the block around it holds
            with style(background=0.1):
                SEEN['colour'] = imgui.get_font_size()          # no font: the block's
        SEEN['after'] = imgui.get_font_size()

    @gui
    def root():
        RAN.append('root')
        panel()
        text('outside')

    host = typeface(lambda: root(name='root'))
    host.settle()
    assert SEEN == {'panel': 16, 'block': 18, 'inside': 20, 'weight': 18, 'colour': 18, 'after': 16, 'outside': 18}
    assert host.step() == []


@pytest.mark.style_internal
def test_a_font_rule_that_answers_anew_runs_the_views_drawn_with_it(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 0})
    rule = relative_style.kept(lambda parent: parent + 2)
    rules['app:view1'] = row(weight=rule)
    for node in (1, 2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    del owner.woken[:], owner.later[:]
    levels.turn(rule, 0)
    assert sorted(owner.later) == [1, 2] and not owner.woken


# --- fonts, the real path ----------------------------------------------------
# `panel` holds a `leaf` as written, one in a block with a rule and one in a block with a number
# and a weight; each `leaf` pushes the 24 point font, 6 over the UI font (18). The tests style
# `panel` and read the size every part drew with.
SEEN, RAN, NODES, HOSTS = {}, [], {}, []
# One line's size at each place SEEN has: a font that stands in for a size not baked yet lays it
# out as the real font will (`test_a_new_size_is_drawn_at_its_own_size_in_the_frame_that_asks`).
WIDE, LINE = {}, 'Quick brown fox 0123456789 iiiiiiii WWWW'


def saw(part):
    import meltygui_imgui as imgui
    SEEN[part] = imgui.get_font_size()
    WIDE[part] = tuple(imgui.calc_text_size(LINE))


def leaf_body(input_value=''):
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import Font
    RAN.append(input_value)
    NODES[input_value] = HOSTS[-1].cache.current
    saw(input_value)
    imgui.text('leaf')
    large = Melty.font_mgr.get(Font.DEJAVU_SANS_24)
    if large is not None:
        imgui.push_font(large)
        saw(input_value + ' pushed')
        imgui.text('large')
        imgui.pop_font()


def panel_body(input_value=18.0):
    import meltygui_imgui as imgui
    RAN.append('panel')
    NODES['panel'] = HOSTS[-1].cache.current
    saw('panel')
    imgui.text('panel')
    LEAF('a', name='a')
    with style(font_size=lambda parent: parent + 2):
        saw('block')
        imgui.text('Header')
        LEAF('b', name='b')
    with style(font_size=lambda delta: 12 + delta, weight=lambda: 700):
        saw('number')
        imgui.button('a button')
        LEAF('c', name='c')
    saw('after')
    imgui.text('after')


def _views():
    from meltygui.core.rendering.gui_prototype import gui
    return gui(width=None, height=None)(leaf_body), gui(width=None, height=None)(panel_body)


LEAF, PANEL = _views()
AS_WRITTEN = {'panel': 18, 'a': 18, 'a pushed': 24, 'block': 20, 'b': 22, 'b pushed': 24,
              'number': 12, 'c': 12, 'c pushed': 18, 'after': 18}
ONE_SMALLER = {'panel': 17, 'a': 16, 'a pushed': 21, 'block': 19, 'b': 21, 'b pushed': 23,
               'number': 12, 'c': 12, 'c pushed': 18, 'after': 17}


@pytest.fixture
def typeface(monkeypatch):
    """Melty's fonts on the GL test context, the UI font baked; `typeface(view, **arguments)` is
    a host whose `step()` is a frame of the app: the fonts asked for are baked, then the views run."""
    import weakref

    import meltygui_imgui as imgui
    from OpenGL import GL as gl
    from conftest import _ensure_gl_context
    from editor_host import Host
    from meltygui.core.graphics.overlay_renderer import SplitOverlayRenderer
    from meltygui.core.melty import Melty
    from meltygui.core.styling import fonts
    _, glfw_impl = _ensure_gl_context()
    io = imgui.get_io()

    def refresh():
        # Upload coverage as Melty does; the stock test renderer expands it to RGBA.
        atlas = io.fonts
        pixels, width, height = atlas.alpha(), atlas.texture_width, atlas.texture_height
        if not len(pixels):
            width, height, pixels = atlas.get_tex_data_as_alpha8()
        texture = SplitOverlayRenderer._coverage_texture(width, height)
        SplitOverlayRenderer._upload_rows(texture, pixels, width, 0, height)
        if glfw_impl._font_texture is not None:
            gl.glDeleteTextures([glfw_impl._font_texture])
        atlas.texture_id = glfw_impl._font_texture = texture
        atlas.clear_tex_data()

    # Upload a bake whole when it is taken (Melty uploads it over frames).
    impl = SimpleNamespace(stage_font_texture=lambda job: True, drop_font_texture=lambda job: None,
                           take_font_texture=lambda job: refresh(), refresh_font_texture=refresh)
    manager = fonts.FontManager(io)
    manager.prewarm()
    impl.refresh_font_texture()
    manager.booting = False                 # the app's first frame is on screen: new sizes bake beside the frames
    monkeypatch.setattr(Melty, 'font_mgr', manager)
    SEEN.clear(), NODES.clear(), WIDE.clear()
    del RAN[:]

    def make(view, booting=False, **arguments):
        """`booting`: the app's first frame is not on screen yet (a new size bakes between frames)."""
        manager.booting = booting
        HOSTS.append(None)
        host = Host.__new__(Host)
        HOSTS[-1] = host
        host.__init__(view, **arguments)
        # HOSTS owns the window. A host -> step -> host cycle can be collected by the font thread.
        window = weakref.proxy(host)

        def step(**changed):
            """One frame; the bodies that ran in it, none of them twice. A bake on its way is
            waited for first, so that the frame after it takes it (as an app woken by its end)."""
            del RAN[:]
            job = manager._baking
            if job is not None:
                assert job.done.wait(10), 'a bake never ended'
            manager.flush_pending(impl)
            window.frame(**changed)
            manager.dispatch()              # as Melty.post_frame: what the frame asked for bakes after it
            assert len(set(RAN)) == len(RAN), RAN
            return list(RAN)

        def settle(**changed):
            """Frames until nothing runs and no bake is on its way: how many it took."""
            for frames in range(1, 9):
                if not step(**changed) and manager._baking is None:
                    return frames
            raise AssertionError('the app never comes to rest')
        host.step, host.settle, host.fonts = step, settle, manager
        return host
    try:
        yield make
    finally:
        for host in HOSTS:
            host.close()
        del HOSTS[:]
        imgui.set_style_fonts((), None)         # the fonts of this atlas are gone with it
        fonts._TOLD[:] = None, -1
        io.fonts.clear()
        io.fonts.add_font_default()
        impl.refresh_font_texture()


def hosted(typeface, tmp_path):
    """A host of an ImGui app (an 18 px font with icons merged into it, and a pushed 14 px font)
    hosted under `with style(font_size=32)`, settled."""
    import meltygui_imgui as imgui
    from meltygui import gui_module
    from meltygui.core.styling.fonts import Font

    path = tmp_path / 'hosted.py'
    path.write_text(f"""
import glfw, imgui
observe = None
fonts = imgui.get_io().fonts
text = fonts.add_font_from_file_ttf({Font.DEJAVU_SANS_18.value.path!r}, 18)
fonts.add_font_from_file_ttf({Font.FONTAWESOME_14.value.path!r}, 14, imgui.core.FontConfig(merge_mode=True),
                             imgui.core.GlyphRanges([0xf000, 0xf010, 0]))
small = fonts.add_font_from_file_ttf({Font.JETBRAINS_MONO_19.value.path!r}, 14)
while True:
    glfw.poll_events()
    imgui.new_frame()
    observe('default')
    imgui.text('module')
    imgui.push_font(small)
    observe('small')
    imgui.text('small')
    imgui.pop_font()
""")
    view = gui_module(path, background=False, live=True, height=None)

    def app():
        with style(font_size=32):
            saw('hello')
            imgui.text('Hello')
            view(name='app', observe=saw)
        saw('after')

    host = typeface(app)
    host.step()
    host.settle()
    return host


def test_hosted_fonts_keep_the_block_size_and_push_offsets_after_baking(rules, typeface, tmp_path):
    rules.clear()
    host = hosted(typeface, tmp_path)
    SEEN.clear()
    host.step()
    assert SEEN == {'hello': 50, 'default': 50, 'small': 46, 'after': 18}


@pytest.mark.style_internal
def test_hosted_icons_merged_into_a_font_scale_with_it(rules, typeface, tmp_path):
    rules.clear()
    host = hosted(typeface, tmp_path)
    host.step()
    assert any(base.size == 50 and len(group) == 2 and group[1].size == 14 * 50 / 18
               for base, group in host.fonts._variant_groups.items())


def shrunk(typeface):
    """A host of PANEL under `@style` with a rule: each view 1 smaller than the view around it."""
    style(font_size=lambda parent, delta: parent + delta - 1)(PANEL)
    return typeface(lambda: PANEL(name='panel', left=10.0, top=10.0))


def test_a_font_rule_a_block_and_a_number_reach_the_text(rules, typeface):
    """All four forms in one app: a rule above a view (each view 1 smaller than the view around
    it, a pushed font keeping its offset), a block with a rule, a block with a number and a
    weight, and the font the code pushes. No body runs twice in a frame, and then the app is idle."""
    host = shrunk(typeface)
    assert host.settle() <= 4
    assert SEEN == ONE_SMALLER
    assert host.step() == []                                    # idle
    # A view run alone begins with the font it has under its parent, and pushes from it.
    for part in ('b', 'c'):
        SEEN.clear()
        host.cache.graph.invalidate_node(NODES[part])
        assert host.step() == [part]
        assert SEEN == {name: size for name, size in ONE_SMALLER.items() if name.split()[0] == part}


@pytest.mark.style_internal
def test_a_font_rule_names_its_sizes_in_the_hint_and_a_view_run_alone_bakes_nothing(rules, typeface):
    host = shrunk(typeface)
    host.settle()
    bakes = host.fonts.bakes
    # The hint of the next launch names the sizes the styles asked for: its first frame has them.
    assert {'DEJAVU_SANS_18@17@400', 'DEJAVU_SANS_18@12@700'} <= set(host.fonts.asked())
    for part in ('b', 'c'):
        host.cache.graph.invalidate_node(NODES[part])
        assert host.step() == [part]
    assert host.fonts.bakes == bakes


def test_a_view_is_drawn_as_written_again_when_its_font_is_removed(rules, typeface):
    host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0))
    host.settle()
    assert SEEN == AS_WRITTEN                                    # no style above it: the blocks alone
    style(font_size=lambda parent, delta: parent + delta - 1)(PANEL)
    host.settle()
    assert SEEN == ONE_SMALLER
    style()(PANEL)                                              # an empty style: as written
    SEEN.clear()
    host.settle()
    assert SEEN == AS_WRITTEN
    assert host.step() == []


def test_a_font_rule_that_reads_a_live_value_follows_it(rules, typeface):
    """A slider that drives a font: the rule reads the value, and the view that holds it runs
    when the value changes, then the app is idle again."""
    size = [14.0]
    style(font_size=lambda parent: size[0])(PANEL)
    host = typeface(lambda: PANEL(size[0], name='panel', left=10.0, top=10.0))
    host.settle()
    assert (SEEN['panel'], SEEN['a'], SEEN['a pushed'], SEEN['block']) == (14, 14, 14, 16)
    for size[0] in (15.0, 31.5):
        assert host.settle() <= 4
        assert (SEEN['panel'], SEEN['a'], SEEN['block'], SEEN['b']) == (size[0], size[0], size[0] + 2, size[0] + 4)


TWO_SMALLER = {'panel': 16, 'a': 14, 'a pushed': 18, 'block': 18, 'b': 20, 'b pushed': 22,
               'number': 12, 'c': 12, 'c pushed': 18, 'after': 16}


def test_a_new_size_is_drawn_at_its_own_size_in_the_frame_that_asks(rules, typeface):
    """A rule edited to sizes that are not baked: the frame of the edit draws every text at its own
    size, laid out as the real font lays it out (the nearest baked font of the face stands in for
    it, scaled), and bakes nothing. The real fonts come from a bake beside the frames: the same
    sizes and the same widths, so nothing moves when they arrive. (The bakes themselves:
    `test_the_frames_after_a_new_size_do_not_wait_for_its_bake`.)"""
    host = shrunk(typeface)
    host.settle()
    assert SEEN == ONE_SMALLER
    style(font_size=lambda parent, delta: parent + delta - 2)(PANEL)
    SEEN.clear(), WIDE.clear()
    assert sorted(host.step()) == ['a', 'b', 'c', 'panel']      # the edit: every view once
    assert SEEN == TWO_SMALLER
    standing = dict(WIDE)
    host.settle()
    assert SEEN == TWO_SMALLER and WIDE == standing


@pytest.mark.style_internal
def test_the_frames_after_a_new_size_do_not_wait_for_its_bake(rules, typeface, monkeypatch):
    """The bake of a new size runs beside the frames: while it runs each frame is drawn at once,
    its text at its own size, and the first frame after it ends takes it."""
    import threading
    from meltygui.core.styling import fonts
    host = shrunk(typeface)
    host.settle()
    gate, run = threading.Event(), fonts.Bake._run
    monkeypatch.setattr(fonts.Bake, '_run', lambda self: (gate.wait(30), run(self)))
    style(font_size=lambda parent, delta: parent + delta - 3)(PANEL)
    bakes = host.fonts.bakes
    host.frame()
    host.fonts.dispatch()                                       # the sizes the frame asked for: a bake starts
    for _ in range(3):
        assert not host.fonts.flush_pending()                   # still on its way: nothing waits for it
        host.frame()
    assert not host.fonts._baking.done.is_set()                 # three frames drawn while it is held
    assert host.fonts.bakes == bakes and SEEN['panel'] == 15 and SEEN['a'] == 12
    gate.set()
    host.settle()
    assert host.fonts.bakes == bakes + 1 and SEEN['panel'] == 15 and SEEN['a'] == 12


@pytest.mark.style_internal
def test_sizes_no_view_asks_for_leave_the_atlas(rules, typeface, monkeypatch):
    """Every edit of a rule asks for new sizes. The sizes no view draws with any more leave at the
    next bakes (`Toggles.Fonts.variant_idle_bakes`), so the atlas does not grow with each size ever
    asked for, and neither does the time a bake takes."""
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.core.styling.fonts import FontSpec
    monkeypatch.setattr(Toggles.Fonts, 'freetype_hinting', False)  # its 12 edits bake 14 atlases: a third of each is the hint
    host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0))
    alive = []
    for smaller in range(1, 13):
        style(font_size=eval(f'lambda parent, delta: parent + delta - {smaller}'))(PANEL)
        host.settle()
        alive.append(sum(isinstance(font, FontSpec) and not font.merge for font in host.fonts._loaded))
    asked = len(host.fonts._variant_memo)
    assert alive[-4:] == [alive[-1]] * 4 and alive[-1] < asked, (alive, asked)     # level, under all asked


def margin_chip(typeface):
    """A host of `stack`: a 40x20 dummy, a decorated `chip` with a negative top and bottom
    margin, and another dummy; and the gap between items."""
    from meltygui import gui, imgui

    @style(margin=(0, -3, 0, -5))
    @gui(width=40, height=20)
    def chip(input_value: int, cache=None):
        NODES['chip'] = cache.current
        imgui.dummy(40, 20)

    @gui(width=100, height=None)
    def stack(input_value: int, cache=None):
        RAN.append('stack')
        NODES['stack'] = cache.current
        imgui.dummy(40, 20)
        chip(1, name='child')
        SEEN['next'] = imgui.get_cursor_screen_pos()[1]
        imgui.dummy(40, 20)

    return typeface(lambda tick=0: stack(tick, name='stack', top=0, left=0)), imgui.get_style().item_spacing.y


def test_negative_margin_on_decorated_child_keeps_its_full_size(rules, typeface):
    host, gap = margin_chip(typeface)
    for tick in range(3):
        host.settle(tick=tick)
        graph = host.cache.graph
        assert graph.rect(NODES['chip']) == (0, 20 + gap - 3, 40, 20)
        assert SEEN['next'] == 40 + 2 * gap - 8
        assert graph.rect(NODES['stack'])[3] == SEEN['next'] + 20
        assert graph.hits(10, 20 + gap - 2)[1][0][0] == NODES['chip']
        # The child's own redraw must start from the same declared position.
        graph.invalidate_node(NODES['chip'])
        host.step()
        assert graph.rect(NODES['chip']) == (0, 20 + gap - 3, 40, 20)
        assert not host.step()


@pytest.mark.style_internal
def test_negative_margin_on_decorated_child_keeps_its_declared_top_in_its_state(rules, typeface):
    host, gap = margin_chip(typeface)
    for tick in range(3):
        host.settle(tick=tick)
        graph = host.cache.graph
        graph.invalidate_node(NODES['chip'])
        host.step()
        assert graph.state(NODES['chip']).top == 20 + gap


def raster(cache, node):
    """`pixels` of a view's texture at the size it has."""
    from OpenGL import GL as gl
    previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
    gl.glBindTexture(gl.GL_TEXTURE_2D, cache.gpu.texture(node))
    try:
        width = int(gl.glGetTexLevelParameteriv(gl.GL_TEXTURE_2D, 0, gl.GL_TEXTURE_WIDTH))
        height = int(gl.glGetTexLevelParameteriv(gl.GL_TEXTURE_2D, 0, gl.GL_TEXTURE_HEIGHT))
    finally:
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)
    return pixels(cache, node, width, height)


def test_margin_child_window_mouse_matches_the_drawn_task_row(rules, typeface):
    """Entry Points paints its task cards in a separate ImGui child draw list."""
    from meltygui import gui, imgui
    seen = []

    @gui(width=280, height=180)
    def panel():
        NODES['panel'] = HOSTS[-1].cache.current
        imgui.begin_child('tasks', 260, 140)
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(20, 20, 240, 120, (.2,) * 3)
        imgui.set_cursor_screen_pos((27, 42))
        clicked = imgui.invisible_button('row', 190, 26)
        seen.append((tuple(imgui.get_mouse_pos()), imgui.is_item_hovered(), clicked))
        draw.add_rect_filled(27, 42, 217, 68, (1., 1., 1.))
        imgui.end_child()

    def app():
        with style(margin=(-22, -4, 13, 6)):
            panel(name='panel', left=0, top=0)

    host = typeface(app)
    host.settle()
    x, y = host.cache.origin
    left, top = host.cache.graph.origin(NODES['panel'])            # wherever the margin left the panel
    # The task row is where its white pixels are: 190x26 as written, wherever it was drawn.
    white = (raster(host.cache, NODES['panel'])[..., :3] > .9).all(axis=2)
    columns, rows = numpy.flatnonzero(white.any(axis=0)), numpy.flatnonzero(white.any(axis=1))
    first, last, py = int(columns[0]), int(columns[-1]) + 1, int(rows[0] + rows[-1] + 1) // 2
    assert (last - first, int(rows[-1] + 1 - rows[0])) == (190, 26)
    for px in (first - 9, first + 3, last - 7, last + 5):
        inside = bool(white[py, px])
        assert inside == (first <= px < last)
        at = (x + left + px, y + top + py)
        host.step(position=at)
        assert seen[-1][:2] == ((px, py), inside)
        assert host.cache.imgui_input.local(NODES['panel'], at) == (px, py)
        host.click(*at)
        assert seen[-1][2] == inside


def test_margin_corner_decoration_does_not_capture_a_larger_view(rules, typeface):
    """Tile View paints a 20 px square over the corner of its style editor."""
    from meltygui import gui, imgui
    presses = []

    @gui(width=260, height=66)
    def editor(input_value: str, cache=None, event=None):
        NODES['editor'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 260, 66, (1., 1., 1.))
        if event.left_mouse_down():
            presses.append(((event.x, event.y), tuple(imgui.get_mouse_pos())))

    @gui(width=260, height=180)
    def panel(input_value: int, cache=None):
        NODES['panel'] = cache.current
        with style(margin=(-22, -4, 13, 6)):
            editor('settings', left=0, top=0)
        with style(margin=(-22, -4, 13, 6)):
            imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (1., 0., 0.))

    host = typeface(lambda: panel(0, name='app', left=0, top=0))
    host.settle()
    graph = host.cache.graph
    assert pixels(host.cache, NODES['panel'], 260, 180)[34, 118, 1] > .9
    assert graph.clip_rect(NODES['editor']) == (0, 0, 260, 66)
    assert graph.hits(118, 34)[1][0] == (NODES['editor'], 0, 0)
    x, y = host.cache.origin
    host.click(x + 118, y + 34)
    assert presses == [((118, 34), (118, 34))]
    assert not host.step()


def test_negative_margin_hit_follows_current_sibling_order(rules, typeface):
    from meltygui import gui, imgui

    @gui(width=50, height=20)
    def tile(input_value: int, cache=None):
        NODES[input_value] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 50, 20, (input_value,) * 3)

    @gui(width=80, height=None)
    def stack(input_value: int, cache=None):
        NODES['stack'] = cache.current
        with style(margin=-4):
            tile(input_value, key=input_value)
            tile(1 - input_value, key=1 - input_value)

    host = typeface(lambda first=0: stack(first, name='stack', left=0, top=0))
    graph = host.cache.graph
    for first in (0, 1, 0):
        host.settle(first=first)
        under, over = graph.rect(NODES[first]), graph.rect(NODES[1 - first])  # drawn first, drawn last
        assert over[1] < under[1] + under[3]                    # the margin overlaps them
        y = int((over[1] + under[1] + under[3]) / 2)
        image = raster(host.cache, NODES['stack'])
        assert image[y, 5, 0] == pytest.approx(1 - first, abs=.02)
        assert graph.hits(5, y)[1][0] == (NODES[1 - first], over[0], over[1])
        assert not host.step()


def test_negative_margins_keep_wrapped_rows_stable_across_runs(rules, typeface):
    from meltygui import gui, imgui

    class Look:
        margin = 6

    @gui(width=None, height=None)
    def pair(input_value: int, cache=None):
        RAN.append('pair')
        NODES['pair'] = cache.current
        imgui.dummy(50, 20)
        imgui.dummy(50, 20)

    def app(tick=0, margin=0):
        with style(Look), style(margin=margin - 6):
            pair(tick, name='pair')

    host = typeface(app)
    gap = imgui.get_style().item_spacing.y
    for tick, margin in enumerate((0, -1, -2, -4, -4, 0, -2)):
        host.settle(tick=tick, margin=margin)
        assert host.cache.graph.rect(NODES['pair'])[2:] == (50, 40 + gap + 2 * margin)
        assert not host.step()


@pytest.mark.style_internal          # the `kind` argument of a margin rule: stock's compatibility selector
@pytest.mark.parametrize('scroll', [False, True])
@pytest.mark.parametrize('shared', [False, True])
def test_negative_margin_moves_a_child_into_its_viewport(rules, typeface, scroll, shared, monkeypatch):
    from meltygui import gui, imgui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', shared)

    @gui(width=64, height=20)
    def row(input_value: str, cache=None):
        RAN.append('row')
        NODES['row'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 64, 20, (1., 1., 1.))

    @gui(width=200, height=100, scroll=scroll)
    def panel(input_value: int, cache=None):
        RAN.append('panel')
        NODES['panel'] = cache.current
        with style(margin=lambda kind: (-6, input_value, 0, -5) if kind == 'box' else None):
            imgui.get_window_draw_list().add_rect_filled(10, 80, 190, 140, (.3,) * 3)
            row('hello', left=20, top=102)

    def app(margin=-8):
        panel(margin, name='panel', left=0, top=0)

    host = typeface(app)
    for margin in (-8, -4, -8):
        host.settle(margin=margin)
        viewport = NODES['panel']
        graph = host.cache.graph
        y = 102 + margin
        image = pixels(host.cache, viewport, 200, 100)
        assert image[y - 1, 16, 1] < .5 and image[y, 16, 1] > .9
        assert image[99, 77, 1] > .9 and image[99, 78, 1] < .5
        assert graph.visible_children(viewport)[0][1:] == (14, y, 64, 20)
        assert graph.clip_rect(NODES['row']) == (14, y, 78, 100)
        assert graph.hits(16, 99)[1][0] == (NODES['row'], 14, y)
        assert host.cache.imgui_input.local(NODES['row'], (16, 99)) == (2, 99 - y)
        assert not host.step()
    if scroll:
        # The last row still needs its full height despite the negative bottom margin.
        assert host.cache.scroll_at((16, 99), (0, 100))
        assert graph.state(viewport).scroll_offset == (0, y + 20 - 100)


def test_fill_text_reflows_without_accumulating_height(rules, typeface):
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui

    calls = []
    content = 'MM MM MM MM MM MM'

    @gui(height=None)
    def paragraph(input_value: int, width=0.0):
        RAN.append('paragraph')
        NODES['paragraph'] = HOSTS[-1].cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, width, 200, (0.2,) * 3)
        imgui.text_wrapped(content)
        calls.append(input_value)
        imgui.invisible_button('next', 30, 12)

    def app(tick=0, wide=100, size=22):
        with style(font_size=[0, 0, size - 18]):   # Root, paragraph, painted box.
            paragraph(tick, name='paragraph', width=wide)

    rules.clear()
    host = typeface(app)
    sizes = {}
    for tick, (wide, size) in enumerate([(100, 22), (100, 22), (100, 14), (140, 14), (100, 22), (140, 14), (100, 22)]):
        args = dict(tick=tick, wide=wide, size=size)
        host.settle(**args)
        assert host.step(**args) == []
        assert calls[-1] == tick
        height = host.cache.graph.rect(NODES['paragraph'])[3]
        lines = height - imgui.get_style().item_spacing.y - 12     # the wrapped text, above the button
        assert lines > 0 and lines % size == 0
        assert height == sizes.setdefault((wide, size), height)
    assert sizes[100, 22] > sizes[100, 14] >= sizes[140, 14]


@pytest.mark.parametrize('size', [10, 18, 32])
def test_text_buttons_and_value_rows_are_as_large_as_their_font(rules, typeface, size):
    """A wrapping view is as large as its text at the font it is drawn with, and the common
    views lay their rows out from that font's line: nothing is clipped at 10 or at 32."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common import dict_view, value_view
    from meltygui.view.common.button_view import draw_button
    from meltygui.view.common.dict_view import draw_collection
    from meltygui.view.common.value_view import draw_float, draw_str
    measured = {}

    @gui(width=None, height=None)
    def word(input_value=''):
        NODES['word'] = HOSTS[-1].cache.current
        imgui.text('A wrapping line')

    def app():
        with style(font_size=size - 18):
            measured['word'] = imgui.calc_text_size('A wrapping line')    # the block's text: the font of its calls
            word(name='word', left=10.0, top=10.0)
            draw_float(1.5, name='float', left=10.0, top=60.0, width=120.0)
            draw_str('text', name='str', left=10.0, top=110.0, width=120.0)
            draw_button('Press', name='button', left=10.0, top=160.0, width=None)
            draw_collection({'first': 1.5, 'second': 'text'}, name='dict', left=200.0, top=10.0, width=260.0, height=None)

    host = typeface(app)
    host.settle()

    def tall(view, left, top):
        body = view.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items()
                   if record[2] is body and tuple(host.cache.graph.rect(node)[:2]) == (left, top)]
        return host.cache.graph.rect(node)[3]

    assert tuple(host.cache.graph.rect(NODES['word'])[2:]) == pytest.approx((measured['word'].x, size), abs=1.0)
    line = size + 2.0 * value_view.LEAD
    assert tall(draw_float, 10.0, 60.0) == tall(draw_str, 10.0, 110.0) == tall(draw_button, 10.0, 160.0) == line
    assert tall(draw_collection, 200.0, 10.0) >= 2.0 * (line + 2.0 * dict_view.GAP)


def named(view):
    from meltygui.core.rendering.gui_prototype import _renderer_name
    return _renderer_name(view.__gui_definition__[0])


def test_a_font_in_an_immediate_root_is_the_font_of_its_text_and_of_the_views_called_there(rules, typeface):
    """An app whose root runs on every frame (`use_cache=False`) and that has no other style: a
    block in the root is the font of the text drawn in it and of the views called in it, and a
    number above the root is the font of all the root draws and calls."""
    import meltygui_imgui as imgui
    rules.clear()

    def app():
        saw('root')
        imgui.text('root')
        LEAF('b', name='b', left=10.0, top=40.0)
        with style(font_size=14):
            saw('root block')
            imgui.text('in the block')
            LEAF('a', name='a', left=10.0, top=120.0)
        saw('root after')

    host = typeface(app)
    assert host.settle() <= 4
    assert SEEN == {'root': 18, 'b': 18, 'b pushed': 24, 'root block': 32, 'a': 32, 'a pushed': 38, 'root after': 18}
    assert host.step() == []
    # `@style` above the root: an immediate root (`@os_window` with `use_cache=False`) is no view,
    # and its window names it by its function (_GuiWindow.draw), as this host does here.
    from meltygui.core.rendering.gui_prototype import gui
    root = gui(use_cache=False)(app)
    rooted(host, root)
    style(font_size=8)(root)
    assert host.settle() <= 4
    assert SEEN == {'root': 26, 'b': 26, 'b pushed': 32, 'root block': 40, 'a': 40, 'a pushed': 46, 'root after': 26}
    assert host.step() == []


def test_the_first_frame_of_a_lone_block_asks_for_its_fonts(rules, typeface):
    """The only style of an app is a block inside a view: the view's first run has no recorder
    that takes a style yet, and still draws the block with its font. The first frame shown lays
    its text out at the block's sizes and faces, as every frame after it does."""
    rules.clear()
    host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0), booting=True)
    host.step()
    assert (SEEN['block'], SEEN['b'], SEEN['number'], SEEN['c']) == (20, 22, 12, 12)
    shown = dict(WIDE)
    host.settle()
    assert SEEN == AS_WRITTEN and WIDE == shown


@pytest.mark.style_internal
def test_the_first_frame_of_a_lone_block_is_held_for_its_fonts(rules, typeface):
    """The sizes are asked for in the first frame: a surface holds that frame until they are baked."""
    rules.clear()
    host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0), booting=True)
    assert host.fonts.waiting()


def test_a_bake_and_a_new_value_in_one_frame_run_no_body_twice(rules, typeface):
    """A slider dragged on: the frame that bakes the last size also brings the next value. The
    views drawn with the old atlas run once, with what their caller gives them in that frame."""
    size = [14.0]
    style(font_size=lambda parent: size[0])(PANEL)
    host = typeface(lambda: PANEL(size[0], name='panel', left=10.0, top=10.0))
    host.settle()
    size[0] = 15.0
    host.step()
    assert SEEN['panel'] == 15
    size[0] = 16.0
    assert 'panel' in host.step()                               # (`step` fails on a body that ran twice)
    host.settle()
    assert (SEEN['panel'], SEEN['a'], SEEN['block']) == (16, 16, 18)


@pytest.mark.style_internal
def test_a_bake_runs_a_view_with_the_views_inside_it(rules, typeface):
    """The frame that takes the bake of a size runs every view once: a view its caller gives
    another value in that frame runs with that value and with the views inside it, which are as
    large as their new font before it lays them out."""
    count = [0]
    style(font_size=2)(PANEL)
    host = typeface(lambda: PANEL(count[0], name='panel', left=10.0, top=10.0))
    host.step()
    assert host.fonts._baking is not None       # precondition: 20 bakes beside the frames
    count[0] = 1
    assert host.step() == ['panel', 'a', 'b', 'c']
    assert (SEEN['panel'], SEEN['a']) == (20, 20)


def test_a_view_has_the_font_around_it_alone_and_runs_when_that_font_is_another(rules, typeface):
    """A view is drawn with the font in force where it is called: when the view around it gets
    another size and no bake runs everything, when it runs alone under a font the code pushed,
    and when the code pushes another font around its call. A view whose font stays does not run."""
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.core.styling.fonts import Font
    size, face = [14.0], [24]

    @gui(width=None, height=None)
    def bare(input_value=''):
        RAN.append(input_value)
        NODES[input_value] = HOSTS[-1].cache.current
        saw(input_value)
        imgui.text(input_value)

    @style(font_size=lambda parent: parent + 3)
    @gui(width=None, height=None)
    def inner(input_value=''):
        RAN.append('inner')
        saw('inner')
        imgui.text('inner')

    @style(font_size=lambda: size[0])
    @gui(width=None, height=None)
    def outer(input_value=14.0):
        RAN.append('outer')
        saw('outer')
        imgui.text('outer')
        inner(name='inner')

    @gui(width=None, height=None)
    def pusher(input_value=24):
        RAN.append('pusher')
        bare('before', name='before')
        handle = Melty.font_mgr.get(Font.DEJAVU_SANS_24 if input_value == 24 else Font.DEJAVU_SANS_50)
        if handle is not None:
            imgui.push_font(handle)
        bare('under', name='under')
        if handle is not None:
            imgui.pop_font()

    def app():
        # Both written faces are in the atlas: switching between them bakes nothing.
        Melty.font_mgr.get(Font.DEJAVU_SANS_24), Melty.font_mgr.get(Font.DEJAVU_SANS_50)
        outer(size[0], name='outer', left=10.0, top=10.0)
        pusher(face[0], name='pusher', left=10.0, top=200.0)

    host = typeface(app)
    host.settle()
    assert (SEEN['outer'], SEEN['inner'], SEEN['before'], SEEN['under']) == (14, 17, 18, 24)
    size[0] = 20.0
    host.settle()
    assert (SEEN['outer'], SEEN['inner']) == (20, 23)
    # Back to a size that is baked: nothing runs every view, and the view inside has a rule of
    # its own, which the outer rule's new answer is the `parent` of.
    bakes = host.fonts.bakes
    size[0] = 14.0
    assert host.step() == ['outer', 'inner']
    assert (SEEN['outer'], SEEN['inner'], host.fonts.bakes) == (14, 17, bakes)
    assert host.step() == []
    # Alone, a view has the font the code pushed around its call.
    SEEN.clear()
    host.cache.graph.invalidate_node(NODES['under'])
    assert host.step() == ['under']
    assert SEEN == {'under': 24}
    # Another font pushed around a call: the view called under it runs, the one before it does not.
    face[0] = 50
    assert host.step() == ['pusher', 'under']
    assert (SEEN, host.fonts.bakes) == ({'under': 50}, bakes)
    assert host.step() == []


@pytest.mark.parametrize('step', [-2, 0, 10])
def test_editor_grid_matches_painted_tokens_and_gutter(rules, typeface, step):
    """One editor lays out the columns. Its pane, cached text blocks and gutter must
    all paint with that same advance, including after the block redraws on its own."""
    import ctypes
    from meltygui.editor import syntax
    from meltygui.state.editor_state import EditorState
    from meltygui.view.common.editor_view import draw_editor

    syntax.tools()
    text = 'MMMM + MMMM'

    def editor(state):
        host = typeface(lambda: draw_editor(text, state=state, name='code', left=0., top=0.,
                                            width=700., height=240., first_line=11, widgets=False))
        host.settle()
        return host

    plain = EditorState()
    host = editor(plain)
    written = plain.editor.cw                                   # the column as written, unstyled
    host.close()
    HOSTS.remove(host)
    style(font_size=lambda parent, delta: parent + delta + step)(draw_editor)
    state = EditorState()
    host = editor(state)
    ed = state.editor
    moved = ed.cw - written                                     # the rule reached the editor
    assert (moved > .25) - (moved < -.25) == (step > 0) - (step < 0), (ed.cw, written)
    block, = [node for node, record in host.cache.records.items() if record[2].__name__ == 'block']

    def check():
        draw = host.cache.captures[block].draw_list
        # The first nine quads are MMMM+MMMM, then the gutter fill and the two digits.
        assert draw.vtx_buffer_size >= 12 * 4
        xs = [ctypes.c_float.from_address(draw.vtx_buffer_data + i * 80).value for i in range(12)]
        assert xs[1] - xs[0] == pytest.approx(ed.cw, abs=0.51)
        assert xs[7] - xs[0] == pytest.approx(ed.x(0, 9) - ed.x(0, 0), abs=0.51)
        assert xs[11] - xs[10] == pytest.approx(ed.cw, abs=0.51)

    check()
    host.cache.graph.invalidate_node(block)
    host.step()
    check()


def filled(typeface):
    """A host of one view with text on four nested opaque fills in one block, settled; and the
    size of the block's own text in each run of the view."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    runs = []

    @gui
    def boxes(input_value=None):
        runs.append(None)
        pen = imgui.get_window_draw_list()
        with style(font_size=lambda parent: parent + 1, weight=lambda parent: parent + 100):
            for i in range(4):
                y = 40 * i
                pen.add_rect_filled(0., y, 240., 180., (0., 0., 0.))
                pen.add_text(5., y + 2., (1., 1., 1.), 'Level')
            runs[-1] = imgui.get_font_size()

    host = typeface(lambda: boxes(name='boxes', left=10., top=10., width=260., height=200.))
    host.settle()
    return host, runs


def test_fill_fonts_step_inside_one_view_and_come_to_rest(rules, typeface):
    host, runs = filled(typeface)
    assert runs[-1] == 19                                       # the block's own text, over its fills
    runs.clear()
    host.step()
    assert not runs


@pytest.mark.style_internal
def test_fill_fonts_ask_for_a_size_and_weight_on_each_fill(rules, typeface, monkeypatch):
    from meltygui.core.styling.fonts import FontManager

    asked = set()
    resolve = FontManager.sized

    def track(self, family, size, weight):
        asked.add((size, weight))
        return resolve(self, family, size, weight)

    monkeypatch.setattr(FontManager, 'sized', track)
    filled(typeface)
    assert {(20, 600), (21, 700), (22, 800), (23, 900)} <= asked


def test_a_dict_under_a_rule_that_grows_each_view_has_rows_as_high_as_its_values(rules, typeface):
    """Each field is as high as the line it draws in the deepest open box, the rows do not
    overlap, and the dict holds them all."""
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common import value_view
    from meltygui.view.common.dict_view import draw_collection
    from meltygui.view.common.value_view import draw_bool, draw_float, draw_str

    @style(font_size=lambda parent: parent + 8)
    @gui(width=None, height=None)
    def cell(input_value=None):
        draw_collection(input_value, name='dict', width=420.0, height=None, expand=4)

    host = typeface(lambda: cell({'Nested': {'Name': 'ygjp', 'Rate': 1.25}, 'Ready': True}, name='cell', left=10.0, top=10.0))
    host.settle()

    def placed(view):
        """Top and height of the one `view` in the window."""
        body = view.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        return host.cache.graph.origin(node)[1], host.cache.graph.rect(node)[3]

    # Cell 26, dict 34, background 42, nested box 50 and the field it holds 58.
    value = 58.0 + 2.0 * value_view.LEAD
    name, rate, ready, whole = placed(draw_str), placed(draw_float), placed(draw_bool), placed(draw_collection)
    assert name[1] == rate[1] == value
    assert rate[0] >= sum(name)                                 # one row under the other
    assert ready[0] >= sum(rate)
    assert sum(whole) >= sum(ready)                             # the last row in the dict, none cut


def test_painted_branch_has_room_for_its_label_and_a_matching_hit_area(rules, typeface):
    import meltygui_imgui as imgui
    from meltygui.view.common.dict_view import draw_collection, branch, ARROW, ROW, PAD

    data = {'some_object': {'value': 'testtest', 'other_val': 191}}
    widths = {}

    def app(step=6):
        with style(font_size=lambda parent: parent + step):
            draw_collection(data, name='data', width=726, height=None)
        with style(font_size=min(4 * step, 78)):
            widths[step] = imgui.calc_text_size('some_object').x

    rules.clear()
    host = typeface(app)
    for step in (6, 20, 6):
        host.settle(step=step)
        hit, = [host.cache.graph.rect(n) for n, r in host.cache.records.items()
                if r[2] is branch.__gui_definition__[0]]
        x, _, w, h = hit
        assert x + w <= 726 * .42 - PAD + 1
        assert w == pytest.approx(min(ARROW * h / ROW + widths[step] + PAD, 726 * .42 - PAD - x), abs=1)
        assert h >= min(18 + 4 * step, 96) + 4
        assert not host.step()


def test_shrinking_collection_releases_scroll_past_the_last_row(rules, typeface):
    from meltygui.view.common.dict_view import draw_collection
    data = {str(i): i for i in range(6)}

    def app(step=12):
        with style(font_size=lambda parent: parent + step):
            draw_collection(data, name='list', width=450, height=190)

    rules.clear()
    host = typeface(app)
    host.settle()
    node, = host.cache.root_ids
    state = host.cache.graph.state(node)
    assert host.cache.scroll_at((10, 10), (0, 500))
    assert state.scroll_offset[1] > 100
    host.settle(step=0)
    assert state.scroll_offset == (0., 0.)
    assert not host.step()
    assert any(value == 0 and args.get('top') == 2 for value, args in host.cache.invocations.values())


def test_enum_accounts_for_selected_and_unselected_backgrounds(rules, typeface):
    from enum import Enum
    import meltygui_imgui as imgui
    from meltygui.view.common.enum_view import draw_enum, label
    from meltygui.view.common.choice_view import draw_dropdown
    from meltygui.view.common.value_view import PAD

    class Mode(Enum):
        STATE_ONE = 1
        OTHER_STATE = 2

    sizes = []
    def app(input_value=Mode.STATE_ONE, width=None):
        with style(font_size=lambda parent: parent + 6):
            result = draw_enum(input_value, width=width, name='enum')
        with style(font_size=24):
            sizes[:] = [imgui.calc_text_size(label(member)).x + 2 * PAD for member in Mode]
        return result

    rules.clear()
    host = typeface(app)
    host.settle()
    def rect():
        return next(host.cache.graph.rect(n) for n, r in host.cache.records.items()
                    if r[2] is draw_enum.__gui_definition__[0])
    assert rect()[2] == pytest.approx(sum(sizes), abs=1)
    assert rect()[3] >= 42
    host.settle(input_value=Mode.OTHER_STATE)
    assert rect()[2] == pytest.approx(sum(sizes), abs=1)
    host.settle(width=sum(sizes) - 5)
    assert any(r[2] is draw_dropdown.__gui_definition__[0] for r in host.cache.records.values())


def test_button_and_field_measure_the_font_on_the_box(rules, typeface):
    import meltygui_imgui as imgui
    from meltygui.view.common.button_view import draw_button
    from meltygui.view.common.value_view import draw_str, PAD, LEAD
    sizes = []
    def app():
        with style(font_size=lambda parent: parent + 6):
            draw_button('A wide button', name='button', width=None, height=None)
            draw_str('abcd', name='text', width=200, height=None)
        with style(font_size=18):
            sizes.append(imgui.calc_text_size('A wide button').x)

    rules.clear()
    host = typeface(app)
    host.settle()
    def rect(view):
        return next(host.cache.graph.rect(n) for n, r in host.cache.records.items()
                    if r[2] is view.__gui_definition__[0])
    assert rect(draw_button)[2] == pytest.approx(sizes[-1] + 2 * PAD, abs=1)
    assert rect(draw_button)[3] == rect(draw_str)[3] == 36 + 2 * LEAD


def test_a_size_or_weight_out_of_range_is_the_nearest_in_range_written_or_answered(rules, typeface):
    """A signed adjustment is limited only when choosing the font."""
    for font, expected in ((0, 18), (-5, 13), (-40, 4), (lambda: -5, 4), (lambda: 0, 4)):
        style(font_size=font, weight=-5)(PANEL)
        host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0))
        host.settle()
        assert SEEN['panel'] == expected, font
        host.close()
        HOSTS.remove(host)
    style(font_size=1e20)(PANEL)
    host = typeface(lambda: PANEL(name='panel', left=10.0, top=10.0))
    host.settle()
    assert SEEN['panel'] == 96


# `hover` is a view the pointer runs (it reads `event`); `hover_edited` is its body after a source
# edit that changed nothing but the code object: a hotswap replaces `__code__` in place. WHERE is
# the order `hover` and the root's body ran in a frame, ASKED which rules were asked.
WHERE, ASKED = [], []


def hover_body(event=None):
    import meltygui_imgui as imgui
    RAN.append('hover')
    WHERE.append('hover')
    NODES['hover'] = HOSTS[-1].cache.current
    saw('hover')
    event.is_hovered()
    imgui.button('Move onto this button')
    imgui.get_window_draw_list().add_rect_filled(0.0, 30.0, 60.0, 50.0, (0.2, 0.2, 0.2, 1.0), 4.0)    # a fill, for the colour and radius rules
    imgui.get_window_draw_list().add_rect(0.0, 30.0, 60.0, 50.0, (0.5, 0.5, 0.5, 1.0), 4.0, 0, 2.0)   # its outline, for the outline rule


def hover_edited(event=None):
    import meltygui_imgui as imgui
    RAN.append('hover')
    WHERE.append('hover')
    NODES['hover'] = HOSTS[-1].cache.current
    saw('hover')
    event.is_hovered()
    imgui.button('Move onto this button')
    imgui.get_window_draw_list().add_rect_filled(0.0, 30.0, 60.0, 50.0, (0.2, 0.2, 0.2, 1.0), 4.0)    # a fill, for the colour and radius rules
    imgui.get_window_draw_list().add_rect(0.0, 30.0, 60.0, 50.0, (0.5, 0.5, 0.5, 1.0), 4.0, 0, 2.0)   # its outline, for the outline rule


def _hover():
    from meltygui.core.rendering.gui_prototype import gui
    return gui(width=None, height=64)(hover_body)


HOVER = _hover()
# One rule of each property, as written and as a source edit rewrites it: each says when it is asked.
EDITED = {
    'font_size': (lambda parent: ASKED.append('old') or 24.0, lambda parent: ASKED.append('new') or 28.0),
    'weight': (lambda parent: ASKED.append('old') or 400.0, lambda parent: ASKED.append('new') or 700.0),
    # A family rule answers a name; a place needs stops around the view, written above the root.
    'font': (lambda parent, delta: ASKED.append('old') or 'JetBrains Mono',
             lambda parent, delta: ASKED.append('new') or 'DejaVu Sans'),
    'level': (lambda parent: ASKED.append('old') or 0.0, lambda parent: ASKED.append('new') or 1.0),
    'background': (lambda parent, delta: ASKED.append('old') or parent + delta + 0.1,
                   lambda parent, delta: ASKED.append('new') or parent + delta + 0.2),
    'radius': (lambda parent: ASKED.append('old') or 3.0, lambda parent: ASKED.append('new') or 6.0),
    'outline': (lambda parent: ASKED.append('old') or 1.0, lambda parent: ASKED.append('new') or 3.0),
    'margin': (lambda parent: ASKED.append('old') or parent + 2.0, lambda parent: ASKED.append('new') or parent + 6.0),
}


def rooted(host, root):
    """`host` names its immediate root as a window does (gui_window_prototype.py: `router.root`), so
    the root's `@style` is found. The test host has run its first frame by then: write the style after."""
    host.cache.imgui_input.root = named(root)
    return host


def edit_while_hovering(typeface, kind, engine=False):
    """The frames of an edit of `hover`'s rule while the pointer runs it (the test below). `engine`:
    also how this implementation runs them (`WHERE`): a view the pointer runs runs in the frame's
    input pass, ahead of the root's body, and an edited rule runs every view once in the next frame."""
    from meltygui import gui

    written, edited = EDITED[kind]
    pending = False

    @gui(use_cache=False)
    def root(input_value=None):
        nonlocal pending
        WHERE.append('root')
        if pending:  # The input pass has run. Save the edit before calling the view again.
            pending = False
            style(**{kind: edited})(HOVER)
            hover_body.__code__ = hover_edited.__code__
        HOVER(name='hover', left=10.0, top=10.0)
        PANEL(name='panel', left=10.0, top=80.0)

    style(font_size=10)(PANEL)                                  # 28 is baked: the edit asks for no new size
    style(**{kind: written})(HOVER)
    del WHERE[:], ASKED[:]
    host = rooted(typeface(root), root)
    if kind == 'level':
        style(font_size=[6.0, 10.0])(root)                # the stops of the place, above the root
    host.settle()
    body, every = hover_body.__code__, ['a', 'b', 'c', 'hover', 'panel']
    initial = raster(host.cache, NODES['hover'])

    try:
        del WHERE[:]
        assert host.step(position=(30.0, 22.0)) == ['hover']    # the pointer alone
        if engine:
            assert WHERE == ['hover', 'root']
        host.settle()
        hovered = raster(host.cache, NODES['hover'])
        del WHERE[:], ASKED[:]
        pending = True
        ran = host.step(position=(-100.0, -100.0))              # the pointer leaves, then the root saves the edit
        assert 'hover' in ran and not pending
        if engine:
            assert ran == ['hover'] and WHERE == ['hover', 'root']
        ran = host.step()                                       # the rule as edited
        assert 'hover' in ran
        if engine:
            assert 'new' in ASKED and sorted(ran) == every
        if kind in ('font_size', 'level'):
            assert SEEN['hover'] == 28
        assert host.settle() <= 2
        assert not numpy.array_equal(raster(host.cache, NODES['hover']), initial)
        # A cached answer may be reused on reversal. Compare the same hovered image.
        del WHERE[:], ASKED[:]
        style(**{kind: written})(HOVER)
        hover_body.__code__ = body
        ran = host.step(position=(30.0, 22.0))
        assert 'hover' in ran
        numpy.testing.assert_allclose(raster(host.cache, NODES['hover']), hovered, atol=0.004)
        if engine:
            assert 'old' in ASKED and sorted(ran) == every and WHERE == ['hover', 'root']
        if kind in ('font_size', 'level'):
            assert SEEN['hover'] == 24
        assert host.settle() <= 2
    finally:
        hover_body.__code__ = body


@pytest.mark.parametrize('kind', sorted(EDITED))
def test_input_and_an_edited_rule_in_one_frame_run_no_body_twice(rules, typeface, kind):
    """A source edit lands after the frame's input ran a view (an editor that saves in a body):
    the view ran once in that frame, and runs in the next with the rule as edited. One that
    lands before the frame runs the view once in that frame, with the rule as edited. A view
    the pointer runs runs alone."""
    edit_while_hovering(typeface, kind)


@pytest.mark.style_internal
@pytest.mark.parametrize('kind', sorted(EDITED))
def test_input_and_an_edited_rule_in_one_frame_run_in_the_input_pass(rules, typeface, kind):
    """The same frames as this implementation runs them: a view the pointer runs runs in the
    input pass, ahead of the tree, an edit before the frame is looked at there, and an edited
    rule runs every view once in the next frame."""
    edit_while_hovering(typeface, kind, engine=True)


# --- families and levels ------------------------------------------------------
# A display face by its file path, so the tests run where no other font is installed: a shipped
# file that no weight of the stops below picks for DejaVu Sans.
THIN = str(Path(relative_style.__file__).parents[2] / 'resources' / 'dejavu' / 'DejaVuSans-ExtraLight.ttf')
FACES, SIZES, WEIGHTS = (THIN, 'DejaVu Sans', 'JetBrains Mono'), (32, 22, 16, 13), (700, 600, 400)
PROBE, DRAWN, RULER = 'Mill 10', {}, {}


def look(part):
    """What `part` is drawn with: the size in force, and how wide it draws PROBE (`drawn`)."""
    import meltygui_imgui as imgui
    SEEN[part] = imgui.get_font_size()
    DRAWN[part] = (imgui.get_font_size(), imgui.calc_text_size(PROBE).x)


def rule_fonts():
    """In a root under no style: PROBE in every font of the atlas."""
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import FontSpec
    RULER.clear()
    for font, handle in Melty.font_mgr._handles.items():
        spec = font if isinstance(font, FontSpec) else font.value
        if handle is not None and not spec.merge:
            imgui.push_font(handle)
            RULER[Path(spec.path).stem, spec.size] = (imgui.get_font_size(), imgui.calc_text_size(PROBE).x)
            imgui.pop_font()


def drawn(part):
    """The fonts `part` may be drawn with, {(file, size)}: the weights of a mono face are equally wide."""
    return {font for font, measure in RULER.items() if measure == DRAWN[part]}


def known(*names):
    """The lookups of `names` have answered (each on a thread of its own): the next frame takes them."""
    import threading
    import time
    from meltygui.core.styling import fonts
    for name in names:
        number = fonts.family(name) - len(fonts._FAMILIES)
        deadline = time.monotonic() + 5.0
        while number >= 0 and fonts._NAMED[number].faces is None and all(named is not fonts._NAMED[number] for named, _ in tuple(fonts._ANSWERS)):
            assert time.monotonic() < deadline, name
            for worker in threading.enumerate():
                if (worker.name == 'melty-font-lookup' and
                        getattr(getattr(worker, '_target', None), '__self__', None) is fonts._NAMED[number]):
                    worker.join(max(0.0, deadline - time.monotonic()))


def deep_body(input_value=1):
    """One of the views called one in the other, with no font code but what a body has anyway: a
    larger font of the UI typeface, the code font, a header one stop back and a title on the first."""
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import Font
    part = f'deep{input_value}'
    RAN.append(part)
    NODES[part] = HOSTS[-1].cache.current
    look(part)
    imgui.text(part)
    for name, font in (('large', Font.DEJAVU_SANS_24), ('code', Font.JETBRAINS_MONO_13)):
        handle = Melty.font_mgr.get(font)
        if handle is not None:
            imgui.push_font(handle)
            look(f'{part} {name}')
            imgui.text(name)
            imgui.pop_font()
    with style(level=lambda parent: parent - 1):
        look(f'{part} header')
        imgui.text('Header')
    with style(level=lambda: 0):
        look(f'{part} title')
        imgui.text('Title')
    if input_value < 4:
        DEEP(input_value + 1, name=f'deep{input_value + 1}')


def top_body(input_value=None):
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import Font
    RAN.append('top')
    NODES['top'] = HOSTS[-1].cache.current
    look('top')
    imgui.text('top')
    for name, font in (('large', Font.DEJAVU_SANS_24), ('code', Font.JETBRAINS_MONO_13)):
        handle = Melty.font_mgr.get(font)
        if handle is not None:
            imgui.push_font(handle)
            look(f'top {name}')
            imgui.pop_font()
    DEEP(1, name='deep1')


def _deep():
    from meltygui.core.rendering.gui_prototype import gui
    return gui(width=None, height=None)(deep_body), gui(width=None, height=None)(top_body)


DEEP, TOP = _deep()
THINS, BOLD, SEMI, MONO = 'DejaVuSans-ExtraLight', 'DejaVuSans-Bold', 'JetBrainsMono-SemiBold', 'JetBrainsMono-Regular'
# Each text of the chain under the stops above: its file and size.
ON_THE_STOPS = {
    'top': (THINS, 32), 'top large': (THINS, 38), 'top code': ('JetBrainsMono-Bold', 27),
    'deep1': (BOLD, 22), 'deep1 large': (BOLD, 28), 'deep1 code': (SEMI, 17), 'deep1 header': (THINS, 32), 'deep1 title': (THINS, 32),
    'deep2': (MONO, 16), 'deep2 large': (MONO, 22), 'deep2 code': (MONO, 11), 'deep2 header': (BOLD, 22), 'deep2 title': (THINS, 32),
    'deep3': (MONO, 13), 'deep3 large': (MONO, 19), 'deep3 code': (MONO, 8), 'deep3 header': (MONO, 16), 'deep3 title': (THINS, 32),
    'deep4': (MONO, 13), 'deep4 large': (MONO, 19), 'deep4 code': (MONO, 8), 'deep4 header': (MONO, 13), 'deep4 title': (THINS, 32),
}


def stops(**more):
    """What a `@style` that writes the stops is given."""
    return dict(font=list(FACES), font_size=[x - 18 for x in SIZES], weight=[x - 400 for x in WEIGHTS], **more)


def chain():
    rule_fonts()
    TOP(name='top', left=10.0, top=10.0)


def on_the_stops():
    """The texts that were drawn with another font than the stops give them."""
    return {part: font for part, font in ON_THE_STOPS.items() if part in DRAWN and font not in drawn(part)}


def test_a_face_a_level_and_stops_are_read_where_the_style_is_written(rules, typeface):
    """A name draws its face in any case and spacing and the shipped name draws as the UI font; a
    face rule is given names and draws the one it answers; what is no font, level or face rule is
    a TypeError where the style is written."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    asked = []
    faces = {'as written': 'JetBrains Mono', 'spaced': 'jetbrains  mono', 'shipped': 'DejaVu Sans',
             'ruled': lambda parent, delta: asked.append((parent, delta)) or 'JetBrains Mono'}

    @gui(width=None, height=None)
    def word(input_value=''):
        RAN.append(input_value)
        look(input_value)
        imgui.text(PROBE)

    def app():
        word('plain', name='plain', left=10.0, top=10.0)
        for at, (part, face) in enumerate(faces.items(), 1):
            with style(font=face):
                word(part, name=part, left=10.0, top=10.0 + 50.0 * at)

    host = typeface(app)
    host.settle()
    assert DRAWN['as written'] == DRAWN['spaced'] == DRAWN['ruled'] != DRAWN['plain'] == DRAWN['shipped']
    # `delta` is the family the code wrote (the UI font here), `parent` the family around: names.
    assert asked and {delta for _, delta in asked} == {'DejaVu Sans'} and all(type(parent) is str for parent, _ in asked)
    for wrong in (3, '', [], ['DejaVu Sans', 3], True):
        with pytest.raises(TypeError):
            style(font=wrong)
    for wrong in ([0, 1], '1', True, float('nan')):
        with pytest.raises(TypeError):
            style(level=wrong)
    with pytest.raises(TypeError):
        style(font=lambda kind: 'DejaVu Sans')


@pytest.mark.style_internal
def test_a_face_a_level_and_stops_are_kept_as_the_binding_takes_them():
    """How this implementation keeps what `style` is given: a name as the number of its family (the
    shipped one 0), stops as tuples of floats, a level rule as the one kept for it, and a face rule
    as one the binding asks with family numbers, which hands the rule names."""
    from meltygui.core.styling import fonts
    assert style(font='JetBrains Mono').font == fonts.family('JetBrains Mono') == fonts.family('jetbrains  mono')
    assert style(font='DejaVu Sans').font == 0.0                # a shipped name is the family of the font the app ships
    given = style(font=list(FACES), font_size=list(SIZES), weight=list(WEIGHTS))
    assert given.font_size == (32.0, 22.0, 16.0, 13.0) and given.weight == (700.0, 600.0, 400.0)
    assert given.font == (fonts.family(THIN), 0.0, fonts.family('JetBrains Mono')) and given.level is None
    assert style(level=0).level == 0.0 and style(level=1.5).level == 1.5
    rule = lambda parent: parent - 1
    assert style(level=rule).level is relative_style.kept(rule)
    # A face rule is given names and answers one: the binding asks it with family numbers.
    asked = []
    face = style(font=lambda parent, delta: asked.append((parent, delta)) or 'JetBrains Mono').font
    assert face(0.0, fonts.family('JetBrains Mono')) == fonts.family('JetBrains Mono')
    assert asked == [('DejaVu Sans', 'JetBrains Mono')]
    assert style(font=lambda: None).font(0.0, 0.0) is None
    with pytest.raises(TypeError, match='name of a font'):
        style(font=lambda: 3).font(0.0, 0.0)


def test_stops_written_once_put_each_view_inside_on_the_next_stop(rules, typeface):
    """The stops above one view, and views called four deep in it with no font code: each is one
    stop on, the last stop holds, a pushed font of the UI typeface takes the family and keeps
    its offset, the code font keeps its family, a block climbs back by a rule or to the first
    stop. No body runs twice in a frame, and a view alone is drawn as under its parent."""
    known(*FACES)
    style(**stops())(TOP)
    host = typeface(chain)
    assert host.settle() <= 5
    assert set(DRAWN) >= set(ON_THE_STOPS) and on_the_stops() == {}
    assert host.step() == []                                    # idle
    bakes = host.fonts.bakes
    for part in ('deep3', 'deep1'):
        DRAWN.clear()
        host.cache.graph.invalidate_node(NODES[part])
        assert host.step() == [part]
        assert {name for name in DRAWN if name.split()[0] != part} == set() and on_the_stops() == {}
    assert host.fonts.bakes == bakes


@pytest.mark.style_internal
def test_the_hint_of_the_next_launch_has_the_face_of_the_stops_that_is_no_shipped_font(rules, typeface):
    """The stops of the test above: the font hint of the next launch (this FontManager's tokens)
    names the face that is no shipped font, at the size and weight it was drawn with."""
    known(*FACES)
    style(**stops())(TOP)
    host = typeface(chain)
    assert host.settle() <= 5
    hint = host.fonts.asked()
    assert any(token.startswith('face:') and '@32@400@' in token for token in hint), hint


def test_a_level_rule_is_the_step_of_the_views_inside_and_follows_a_live_value(rules, typeface):
    """`level=lambda parent: parent + step` beside the stops: half a stop per view blends the
    sizes and weights and switches the family at the midpoint. A slider that drives the step
    runs the views once per frame, bakes what the new places ask for, and leaves the app idle."""
    step = [0.5]
    known(*FACES)

    def app():
        rule_fonts()
        TOP(step[0], name='top', left=10.0, top=10.0)           # the view under the rule holds the value it reads

    style(**stops(level=lambda parent: parent + step[0]))(TOP)
    host = typeface(app)
    assert host.settle() <= 5
    # Places 0, 0.5, 1, 1.5 and 2: the view the stops are written above is the first stop.
    assert [SEEN[part] for part in ('top', 'deep1', 'deep2', 'deep3', 'deep4')] == [32, 27, 22, 19, 16]
    # (Weights 700, 650, 600, 500 and 400, each the nearest face its family has.)
    assert [drawn(part) >= {font} for part, font in (('top', (THINS, 32)), ('deep1', (BOLD, 27)), ('deep2', (BOLD, 22)),
                                                      ('deep3', ('JetBrainsMono-Medium', 19)), ('deep4', (MONO, 16)))] == [True] * 5
    for step[0] in (0.25, 1.0):
        assert host.settle() <= 5
        assert SEEN['deep1'] == (29.5 if step[0] == 0.25 else 22) and SEEN['top'] == 32
    assert on_the_stops() == {}
    assert host.step() == []


def test_a_view_runs_again_when_the_place_or_the_family_around_it_is_another_and_not_otherwise(rules, typeface):
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    at, face = [1.0], ['DejaVu Sans']

    @gui(width=None, height=None)
    def word(input_value=''):
        RAN.append(input_value)
        look(input_value)
        imgui.text(input_value)

    @style(font_size=[14, 4, -2, -5])
    @gui(width=None, height=None)
    def holder(input_value=None):
        RAN.append('holder')
        NODES['holder'] = HOSTS[-1].cache.current
        word('beside', name='beside')
        with style(level=at[0], font=face[0]):
            word('inside', name='inside')

    def app():
        rule_fonts()
        holder(f'{at[0]} {face[0]}', name='holder', left=10.0, top=10.0)       # a value that is the same until one of them moves

    host = typeface(app)
    host.settle()
    assert (SEEN['beside'], SEEN['inside']) == (22, 16)         # one stop on from the view, and from the block at 1
    host.cache.graph.invalidate_node(NODES['holder'])
    assert host.step() == ['holder']                            # the same place and family around both
    at[0] = 2.0
    assert host.step() == ['holder', 'inside']                  # the place around it is another
    host.settle()
    assert (SEEN['beside'], SEEN['inside']) == (22, 13)
    face[0] = 'JetBrains Mono'
    assert host.step() == ['holder', 'inside']                  # the family around it is another, the place is not
    host.settle()
    assert (MONO, 13) in drawn('inside') and ('DejaVuSans', 22) in drawn('beside')
    assert host.step() == []


def test_a_name_with_no_font_draws_with_the_family_around_it_and_says_so_once(rules, typeface, capsys):
    import uuid
    nothing = f'No Such Font Of The Level Tests {uuid.uuid4().hex}'     # looked up first here
    known(nothing)
    style(font=[nothing, 'JetBrains Mono', nothing], font_size=[2, -2, -4])(TOP)
    host = typeface(chain)
    assert host.settle() <= 5
    assert capsys.readouterr().out.count(nothing) == 1          # where the name was first found to be none
    # The first stop keeps the UI font around the view, the third the mono face of the second.
    assert ('DejaVuSans', 20) in drawn('top') and (MONO, 16) in drawn('deep1') and (MONO, 14) in drawn('deep2')
    assert host.step() == [] and not host.fonts.waiting()
    assert capsys.readouterr().out.count(nothing) == 0


def test_a_first_frame_that_draws_a_name_still_looked_up_is_not_shown(rules, typeface, monkeypatch):
    """The lookup of a name runs on a thread of its own from the style that names it. A frame
    that draws with it before the answer is held as one that waits for a bake (Surface), drawn
    with the family around it; the frame after the answer asks for the font, the next has it."""
    import threading
    from meltygui.core.styling import fonts
    gate, name = threading.Event(), f'A Font Looked Up Late {len(fonts._NAMED)}'
    monkeypatch.setattr(fonts, 'listed', lambda asked: gate.wait(5.0) and THIN)
    try:
        style(font=name, font_size=12)(TOP)
        host = typeface(chain)
        host.step()
        assert host.fonts.waiting() and ('DejaVuSans', 18) in drawn('top')
    finally:
        gate.set()
    known(name)
    assert host.settle() <= 4
    assert (THINS, 30) in drawn('top') and not host.fonts.waiting()
    assert host.step() == []


def test_stops_above_an_immediate_root_are_its_text_and_the_views_called_there_step_on(rules, typeface):
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    known(*FACES)
    mono = {}

    @gui(width=None, height=None)
    def under(input_value=''):
        RAN.append('under')
        look('under')
        mono['under'] = imgui.calc_text_size('iiii').x == imgui.calc_text_size('MMMM').x

    @gui(use_cache=False)
    def root(input_value=None):
        look('root')
        imgui.text('root')
        DEEP(4, name='deep4', left=10.0, top=60.0)
        with style(level=lambda parent: parent + 1):
            look('root block')
            under(name='under', left=10.0, top=260.0)

    host = rooted(typeface(root), root)
    style(**stops())(root)                                      # the `@style` above the root
    assert host.settle() <= 5
    # (No ruler here: a font pushed in this root is styled too. A text of the same family and size is as wide.)
    assert (SEEN['root'], SEEN['deep4'], SEEN['root block']) == (32, 22, 22)
    assert DRAWN['root'] == DRAWN['deep4 header'] != DRAWN['deep4'] == DRAWN['root block']
    assert SEEN['under'] == 16 and mono['under']                # the rule again from the block: the third stop
    assert host.step() == []


@pytest.mark.parametrize('at', [1, 2, 3, 4])
def test_rows_and_controls_follow_the_line_of_the_face_at_each_stop(rules, typeface, at):
    """The stops of the example with a display face and the mono face: a wrapping view is as
    large as its text and the common views as tall as their line, at 32, 22, 16 and 13."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.core.styling import fonts
    from meltygui.view.common import dict_view, value_view
    from meltygui.view.common.button_view import draw_button
    from meltygui.view.common.dict_view import draw_collection
    from meltygui.view.common.value_view import draw_float, draw_str
    serif = 'DejaVu Serif' if fonts.lookup('DejaVu Serif') else THIN        # the system's, where it has one
    faces, sizes = [serif, serif, 'DejaVu Sans', 'JetBrains Mono'], [32, 32, 22, 16, 13]
    known(*faces)
    size, measured = sizes[at], {}

    @gui(width=None, height=None)
    def word(input_value=''):
        RAN.append('word')
        NODES['word'] = HOSTS[-1].cache.current
        measured['word'] = imgui.calc_text_size('A wrapping line')
        measured['size'] = imgui.get_font_size()
        imgui.text('A wrapping line')

    def app():
        with style(font=faces, font_size=[s - 18 for s in sizes], weight=[300, 300, 200, 0], level=at - 1):
            word(name='word', left=10.0, top=10.0)
            draw_float(1.5, name='float', left=10.0, top=60.0, width=160.0)
            draw_str('text', name='str', left=10.0, top=110.0, width=160.0)
            draw_button('Press', name='button', left=10.0, top=160.0, width=None)
            draw_collection({'first': 1.5, 'second': 'text'}, name='dict', left=300.0, top=10.0, width=360.0, height=None)

    rules.clear()
    host = typeface(app)
    host.settle()

    def tall(view, left, top):
        body = view.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items()
                   if record[2] is body and tuple(host.cache.graph.rect(node)[:2]) == (left, top)]
        return host.cache.graph.rect(node)[3]

    assert measured['size'] == size and measured['word'].y == size
    assert tuple(host.cache.graph.rect(NODES['word'])[2:]) == pytest.approx((measured['word'].x, size), abs=1.0)
    line = size + 2.0 * value_view.LEAD
    assert tall(draw_float, 10.0, 60.0) == tall(draw_str, 10.0, 110.0) == tall(draw_button, 10.0, 160.0) == line
    # A dict's rows are the views one stop on: as tall as the line of that stop.
    inside = sizes[min(at + 1, 4)] + 2.0 * value_view.LEAD
    assert tall(draw_collection, 300.0, 10.0) >= 2.0 * (inside + 2.0 * dict_view.GAP)
    assert host.step() == []


def test_a_view_the_input_ran_is_not_run_again_by_a_rule_that_answers_anew_in_that_frame(rules, typeface):
    """A slider inside the view whose rule reads its value (the stops' step, a font size): the
    pointer runs the slider in the frame's input pass, the value moves, the view around it runs
    with the new value and its rule answers anew. The slider was drawn with the old answer and
    has run in this frame: it runs again in the next one, not a second time in this."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    size = [20.0]

    @gui(width=None, height=None)
    def knob(event=None):
        RAN.append('knob')
        saw('knob')
        if event.is_hovered():
            size[0] = 24.0                                      # as a drag moves the value
        imgui.button('Move onto this button')

    @style(font_size=lambda: size[0])
    @gui(width=None, height=None)
    def around(input_value=20.0):
        RAN.append('around')
        knob(name='knob')

    host = typeface(lambda: around(size[0], name='around', left=10.0, top=10.0))
    for size[0] in (24.0, 20.0):                                # both sizes are baked: the frames below bake nothing
        host.settle()
    assert SEEN['knob'] == 20
    assert host.step(position=(30.0, 22.0)) == ['knob', 'around']
    assert 'knob' in host.step() and SEEN['knob'] == 24         # (and the view around it, for its new size)
    assert host.settle() <= 2


def test_a_view_the_input_ran_is_not_run_again_by_a_style_pushed_anew_around_its_call_in_that_frame(rules, typeface):
    """The same for a style a body pushes around a call: the pointer runs the view in the frame's
    input pass, and what it did there changes the block its caller pushes around it (another
    place on the stops). The view has run in this frame: it and the views inside it run under
    the new block in the next one, not a second time in this."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    place = [0]

    @gui(width=None, height=None)
    def inside():
        RAN.append('inside')
        saw('inside')
        imgui.text('inside')

    @gui(width=None, height=None)
    def target(event=None):
        RAN.append('target')
        saw('target')
        if event.is_hovered():
            place[0] = 1                                        # as a click picks another look
        imgui.button('Move onto this button')
        inside(name='inside')

    def root():
        with style(font_size=[10, 6, 2, -2], level=place[0]):      # the views called here are one stop on
            target(name='target', left=10.0, top=10.0)

    host = typeface(root)
    for place[0] in (1, 0):                                     # every size is baked: the frames below bake nothing
        host.settle()
    assert (SEEN['target'], SEEN['inside']) == (24, 20)
    assert host.step(position=(30.0, 22.0)) == ['target'] and SEEN['target'] == 24
    assert sorted(host.step()) == ['inside', 'target'] and (SEEN['target'], SEEN['inside']) == (20, 16)
    assert host.settle() <= 2
