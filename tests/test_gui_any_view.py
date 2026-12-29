"""The value views and `draw_collection` driven through a hidden window (reserved desktop)."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering import gui_any
from meltygui.core.rendering.gui_any import draw_any, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common import class_view, dict_view, function_locals_view
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

# A collection's row at the font of the test's ImGui context (ImGui's own, 13 high): what
# dict_view.pitch() measures there. `dict_view.ROW` is the same at the UI font, 18.
ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP

ENTER, ESCAPE = (glfw.KEY_ENTER, 0), (glfw.KEY_ESCAPE, 0)


@pytest.fixture
def show():
    """`show(value, **arguments)`: a host drawing `draw_any(value)` in its corner; closed after the test."""
    hosts = []

    def make(value, width=220., height=22., **arguments):
        hosts.append(Host(draw_any, input_value=value, name='value', left=0., top=0., width=width, height=height,
                          **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.fixture
def registry():
    kept = [dict(table) for table in (gui_any.NAMES, gui_any.SHAPES, gui_any.TYPES)]
    yield
    for table, was in zip((gui_any.NAMES, gui_any.SHAPES, gui_any.TYPES), kept):
        table.clear()
        table.update(was)
    gui_any.ROUTES.clear()


def value(host):
    return host.arguments['input_value']


def drag(host, start, stop, y=10.):
    host.frame((start, y), True)
    host.frame(((start + stop) / 2, y), True)
    host.frame((stop, y), True)
    host.frame((stop, y), False)


def test_bool_press_flips_and_read_only_does_not(show):
    host = show(True)
    host.click(12, 10)
    assert value(host) is False
    host.click(12, 10)
    assert value(host) is True
    host.click(200, 10)                                        # beside the chip
    assert value(host) is True
    still = show(True, editable=False)
    still.click(12, 10)
    assert value(still) is True


def test_float_drag_steps_by_hundredths_of_its_start(show):
    host = show(.25)
    drag(host, 50, 90)                                         # ten notches of 0.01 (the value is below 1)
    assert value(host) == pytest.approx(.35)
    large = show(200.)
    drag(large, 50, 90)                                        # ten notches of 2
    assert value(large) == pytest.approx(220.)


def test_int_drag_and_typed_number(show):
    host = show(3)
    drag(host, 50, 70)
    assert value(host) == 8 and type(value(host)) is int
    host.click(60, 10)
    host.frame(text='42')
    assert value(host) == 8                                    # not taken before Enter
    host.frame(keys=[ENTER])
    assert value(host) == 42


def test_typed_number_dropped_by_escape_and_by_bad_text(show):
    host = show(1.5)
    host.click(60, 10)
    host.frame(text='9')
    host.frame(keys=[ESCAPE])
    assert value(host) == 1.5
    host.click(60, 10)
    host.frame(text='nine')
    host.frame(keys=[ENTER])
    assert value(host) == 1.5
    host.click(60, 10)
    host.frame(text='2e3')
    host.frame(keys=[ENTER])
    assert value(host) == 2000.


def test_number_keeps_its_own_type(show):
    class Level(int):
        pass

    host = show(Level(3))
    drag(host, 50, 70)
    assert value(host) == 8 and type(value(host)) is Level


def test_text_is_returned_as_it_is_typed_and_escape_restores(show):
    host = show('melty')
    host.click(200, 10)                                        # past the text: the caret goes to its end
    host.frame(text=' gui')
    assert value(host) == 'melty gui'
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)])
    assert value(host) == 'melty gu'
    host.frame(keys=[ESCAPE])
    assert value(host) == 'melty'


def test_read_only_text_preserves_line_breaks(show):
    host = show('one\ntwo', editable=False)
    host.click(20, 10)
    host.frame(text='x')
    assert value(host) == 'one\ntwo'


def test_text_follows_a_caller_that_keeps_its_value(show):
    host = show('fixed')
    host.adopt = False
    host.click(200, 10)
    host.frame(text='!')
    assert host.result == (True, 'fixed!')
    for _ in range(8):
        host.frame()
    assert host.result == (False, 'fixed')


def collection(show, data, **arguments):
    tree = Tree()
    host = show(data, width=400., height=260., tree=tree, **arguments)
    host.tree = tree
    return host


def field(row):
    """A point in the value field of row `row` of a 400 wide collection."""
    return 200., row * ROW + ROW * .5


def test_style_editor_writes_through_to_the_style_class():
    from meltygui.rust import style_editor

    class Look:
        radius = 6
        margin = (1, 2, 3, 4)

    host = Host(style_editor, style_type=Look, left=0., top=0., width=400., height=240.)
    try:
        drag(host, 200., 220., ROW / 2)
        assert Look.radius == 11
        host.click(10., ROW * 1.5)
        drag(host, 200., 220., ROW * 2.5)
        assert Look.margin == (6, 2, 3, 4)
        assert host.result[1] is Look
    finally:
        host.close()


def test_collection_writes_an_edit_into_the_dict_it_came_from(show):
    inner = {'flag': False, 'count': 3}
    data = {'name': 'melty', 'inner': inner}
    host = collection(show, data, expand=2)
    edited = host.frame(field(2), True)                        # rows: name, inner, flag, count
    host.frame(field(2), False)
    assert edited[0] and edited[1] is data                     # reported in the frame of the press
    assert inner == {'flag': True, 'count': 3} and data['inner'] is inner
    x, y = field(3)
    drag(host, x, x + 20, y)
    assert inner['count'] == 8


def test_collection_press_opens_and_closes_a_branch(show):
    data = {'a': 1, 'inner': {'b': 2, 'c': 3}, 'z': 4}
    host = collection(show, data)
    rows = host.tree.rows
    assert rows.count == 3
    views = len(host.cache.records)
    host.frame((30., ROW * 1.5), True)                         # a press on the branch's key
    assert len(host.cache.records) == views + 2                # its two values are shown in the frame of the press
    host.frame((30., ROW * 1.5), False)
    assert host.tree.rows.count == 5 and host.tree.flipped == [('inner',)]
    host.click(*field(3))                                      # 'c' is now row 3
    host.frame(text='7')
    host.frame(keys=[ENTER])
    assert data['inner']['c'] == 7
    host.click(30, ROW * 1.5)
    assert host.tree.rows.count == 3 and host.tree.flipped == []


def test_collection_declares_the_rows_in_view_only(show):
    data = {f'item {at}': at for at in range(100_000)}
    host = collection(show, data)
    in_view = int(260 // ROW) + 2
    assert len(host.cache.records) <= in_view + 3               # the rows, the collection, its end mark
    host.frame((200., 100.), wheel=-50.)                        # a long way down
    host.frame()
    assert host.tree.rows.count == 100_000
    assert len(host.cache.records) <= in_view + 3
    first = int(host.cache.states[next(iter(host.cache.root_ids))].scroll_offset[1] // ROW)
    assert first > 20
    host.click(200., ROW * .5 + (ROW - host.cache.states[next(iter(host.cache.root_ids))].scroll_offset[1] % ROW))
    host.frame(text='-1')
    host.frame(keys=[ENTER])
    assert sorted(key for key, item in data.items() if item == -1) == [f'item {first + 1}']


@pytest.mark.parametrize('nested', [False, True])
def test_live_scroll_checks_the_source_once_and_follows_edits(show, monkeypatch, nested):
    from meltygui import Source

    source = Source('a = [' + ', '.join('[1]' for _ in range(512)) + ']\n')
    host = collection(show, {'code': source} if nested else source, expand=3 + nested)
    rows = host.tree.rows
    checks = []
    check = rows.check

    def counted(node):
        checks.append(node.path)
        return check(node)

    monkeypatch.setattr(rows, 'check', counted)
    host.frame((200., 100.), wheel=-20.)
    assert not checks
    source.text = 'b = [2, 3]\n'
    source.settle()
    host.frame((200., 100.), wheel=1.)
    assert [node.keys[i] for _, node, i in rows.window(0, 9)] == (['code'] if nested else []) + ['b', 0, 1]
    source.close()


def test_collection_routes_by_key_and_by_shape(show, registry):
    drawn = []

    @is_default_for('tint')
    @gui(listen=())
    def by_name(input_value):
        drawn.append(('name', input_value))

    from meltygui.core.rendering.shaped import Shaped

    @is_default_for(Shaped(tuple, (2,), int))
    @gui(listen=())
    def by_shape(input_value):
        drawn.append(('shape', input_value))

    collection(show, {'tint': 'red', 'size': (3, 4), 'other': (1., 2.)})
    assert drawn == [('name', 'red'), ('shape', (3, 4))]


def test_collection_follows_a_dict_changed_outside(show):
    data = {'a': 1, 'b': 2}
    host = collection(show, data)
    data['c'] = 3
    del data['a']
    host.cache.invalidate(data)
    host.frame()
    rows = host.tree.rows
    assert [node.keys[index] for _, node, index in rows.window(0, 9)] == ['b', 'c']


def test_collection_read_only(show):
    data = {'flag': True, 'count': 3}
    host = collection(show, data, editable=False)
    host.click(*field(0))
    x, y = field(1)
    drag(host, x, x + 40, y)
    assert data == {'flag': True, 'count': 3}


def test_draw_collection_is_the_view_of_a_dict():
    assert gui_any.default_for({}) is dict_view.draw_collection


PRESETS = '''from meltygui import save


@save(to_code=True)
class Presets:
    on = True

    class Glass:
        frost = True
'''


def imported(tmp_path, monkeypatch, text, name):
    """`text` as a module of its own in tmp_path, with no class kept by `@save` before it."""
    import importlib.util
    import sys

    from meltygui.core.runtime import app_save

    monkeypatch.setattr(app_save, '_kept', {})
    path = tmp_path / f'{name}.py'
    path.write_text(text)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module, path


@pytest.mark.parametrize('decorator', ['', '@save\n', '@save(to_code=True)\n'])
def test_a_class_is_edited_on_the_class_itself(show, tmp_path, monkeypatch, decorator):
    from meltygui import Source
    from meltygui.core.runtime import app_save

    text = PRESETS.replace('@save(to_code=True)\n', decorator) + '\n\nclass Other:\n    on = True\n'
    module, path = imported(tmp_path, monkeypatch, text, 'class_presets')
    Presets, Other = module.Presets, module.Other
    assert gui_any.default_for(Presets) is class_view.draw_class
    host = show(Presets, width=400., height=260., expand=2)     # rows: on, Glass, frost
    changed, value = host.frame(field(0), True)
    assert changed and value is Presets
    host.frame(field(0), False)
    host.click(*field(2))
    assert (Presets.on, Presets.Glass.frost) == (False, False)
    host.frame(editable=False)
    host.click(*field(2))
    assert Presets.Glass.frost is False
    host.frame(input_value=Other, editable=True)                # another class: its rows
    host.click(*field(0))
    assert Other.on is False and host.result[1] is Other
    # Source supplies the structure. Only a checkpoint may write these edits to the file.
    assert Source(Presets).file.text == path.read_text() == text
    assert app_save.write() is True
    saved = path.read_text()
    if 'to_code' in decorator:
        assert 'on = False' in saved and 'frost = False' in saved
    else:
        assert saved == text


@pytest.mark.parametrize('nested', [False, True])
def test_inherited_fields_are_edited_on_the_class_being_drawn(show, nested):
    class Base:
        enabled = True
        radius = 5
        font_size = [0, -1]

    class Prism(Base):
        radius = 55

    class Other(Base):
        pass

    at = int(nested)
    host = show({'look': Prism} if nested else Prism, width=400., height=240., expand=2 + at)
    assert 'enabled' not in vars(Prism) and Prism.font_size is Base.font_size
    host.click(*field(at))
    assert not Prism.enabled and Base.enabled and Other.enabled
    x, y = field(at + 1)
    drag(host, x, x + 20, y)
    assert Prism.radius == 60 and Base.radius == 5
    x, y = field(at + 3)
    drag(host, x, x + 20, y)
    assert Prism.font_size == [5, -1] and Base.font_size == Other.font_size == [0, -1]
    del Prism.enabled, Prism.font_size
    host.cache.invalidate(value(host))
    host.frame(editable=False)
    host.click(*field(at))
    assert Prism.enabled and 'enabled' not in vars(Prism)
    assert Prism.font_size is Base.font_size


def test_class_edits_go_straight_to_the_named_field(show):
    writes = []

    class Track(type):
        def __setattr__(cls, key, value):
            writes.append((key, value))
            super().__setattr__(key, value)

    class Options(metaclass=Track):
        debug = False
        visible = True

    host = show(Options, width=400., height=160.)
    host.click(*field(1))
    assert writes == [('visible', False)] and Options.visible is False


def test_class_rows_follow_an_external_edit_without_rescanning(show, monkeypatch):
    class Settings:
        on = False

    scans = []

    class Namespace(dict):
        def items(self):
            scans.append(None)
            return super().items()

    def namespace(cls):
        return Namespace(vars(cls)) if cls is Settings else vars(cls)

    monkeypatch.setattr(class_view, 'vars', namespace, raising=False)
    host = show(Settings, width=400., height=160.)
    host.frame()
    Settings.on = True
    host.cache.invalidate(Settings)
    host.frame()
    node = next(n for n, record in host.cache.records.items() if record[2].__name__ == 'draw_bool')
    assert host.cache.invocations[node][0] is True
    host.click(*field(0))
    assert Settings.on is False and len(scans) == 1


def test_class_in_a_collection_expands_as_a_branch(show):
    class Options:
        on = True

    host = collection(show, {'options': Options}, expand=2)
    host.click(*field(1))
    assert Options.on is False and host.tree.rows.count == 2


FUNCTIONS = '''class Presets:
    class Glass:
        test = 1

        @staticmethod
        def background(parent, delta):
            lit = True
            return parent + delta if lit else 0.0


def scaled(value, flip=False):
    on = True
    return (-value if flip else value) if on else 0
'''


def test_a_function_is_edited_in_memory_with_the_rows_of_its_source(show, tmp_path, monkeypatch):
    from meltygui.model.function_model import live

    module, path = imported(tmp_path, monkeypatch, FUNCTIONS, 'live_functions')
    scaled = module.scaled
    assert gui_any.default_for(scaled) is function_locals_view.draw_function_locals
    live(scaled)                                                # outside a frame the file is waited for
    host = show(scaled, width=400., height=260., expand=2)      # rows: parameters, value, flip, locals, on
    changed, value = host.frame(field(2), True)
    assert changed and value is scaled and scaled(3) == -3
    host.frame(field(2), False)
    host.click(*field(4))
    assert module.scaled is scaled and scaled(3) == 0
    host.frame(editable=False)
    host.click(*field(4))
    assert scaled(3) == 0 and path.read_text() == FUNCTIONS


def test_a_static_method_is_a_branch_of_its_class(show, tmp_path, monkeypatch):
    from meltygui.model.function_model import live

    module, path = imported(tmp_path, monkeypatch, FUNCTIONS, 'live_functions')
    Presets, background = module.Presets, module.Presets.Glass.background
    live(background)
    # rows: Glass, test, background, parameters, parent, delta, locals, lit
    host = show(Presets, width=400., height=260., expand=4)
    assert background(1, 2) == 3
    changed, value = host.frame(field(7), True)
    assert changed and value is Presets
    host.frame(field(7), False)
    assert Presets.Glass.background is background and background(1, 2) == 0.0
    assert path.read_text() == FUNCTIONS


@pytest.mark.parametrize('where', ['class', 'inherited', 'nested', 'direct'])
def test_lambda_expression_edits_the_live_rule(show, tmp_path, monkeypatch, where):
    from meltygui.model.function_model import live

    text = '''def external():
    return 1


class Rules:
    margin = lambda parent, delta: 0
    alias = external


class Theme(Rules):
    pass
'''
    module, path = imported(tmp_path, monkeypatch, text, 'lambda_rules')
    margin = module.Rules.margin
    assert list(class_view.names(module.Theme)) == ['margin', 'alias']
    assert dict_view.Rows(module.Theme, 1, ()).top.item('alias') == 'external'
    live(margin)
    if where == 'direct':
        host = show(margin, width=400., height=260.)
        x, y = field(1)  # The function inspector still exposes its expression separately.
        drag(host, x, x + 20, y)
        assert module.Rules.margin is margin and margin(1, 2) == 5
        host.frame(editable=False)
        drag(host, x, x + 20, y)
    else:
        cls = module.Theme if where == 'inherited' else module.Rules
        nested = where == 'nested'
        host = show({'style': cls} if nested else cls, width=400., height=260., expand=3)
        host.click(374., field(int(nested))[1])
        host.frame(keys=[(glfw.KEY_BACKSPACE, 0)])
        assert cls.margin(1, 2) == 0
        host.frame(text='5')
        host.frame(keys=[ENTER])
        assert cls.margin(1, 2) == 5
        if where == 'inherited':
            assert module.Rules.margin(1, 2) == 0
    assert path.read_text() == text


STYLE_INPUTS = '''import meltygui.effects
from meltygui import save


class StyleInputs:
    background = lambda parent, delta: parent + delta + (0.1, 0.1, 0.1)
    font_size = -1
    margin = 0
    outline = lambda parent, delta: 0
    effect = (meltygui.effects.shadow(strength=1.3184), meltygui.effects.glass(bevel=0.9156))
    radius = -0.23
    dtype = int
    fn = meltygui.effects.shadow
'''


def test_class_source_uses_the_parsed_shape_without_reading_each_leaf(tmp_path, monkeypatch):
    from meltygui.model.tree_model import Branch

    text = """class Settings:
    plain = [1, 2, 3, 4]
    mixed = {'items': [(min(2, 3), 0)]}
"""
    module, _ = imported(tmp_path, monkeypatch, text, 'class_shapes')
    reads = []
    get = Branch.__getitem__

    def track(branch, key):
        if type(key) is int:
            reads.append(key)
        return get(branch, key)

    monkeypatch.setattr(Branch, '__getitem__', track)
    root = dict_view.Rows(module.Settings, 1, ()).top
    assert root.item('plain') is module.Settings.plain and reads == []
    root.item('mixed')['items'][0][0][0] = 1
    assert module.Settings.mixed == {'items': [(1, 0)]}


def test_class_source_rows_match_at_every_depth(tmp_path, monkeypatch):
    from meltygui import Source

    module, _ = imported(tmp_path, monkeypatch, STYLE_INPUTS, 'style_inputs')
    cls = module.StyleInputs

    def rows(item, depth):
        tree = dict_view.Rows(item, depth, ())
        for _, node, index in tree.window(0, tree.count):
            key = node.keys[index]
            value = node.item(key)
            view = gui_any.default_for(value, key)
            inner = dict_view.branch_keys(value, view)
            yield node.path, key, view, inner.count(value) if inner else value

    for depth in (1, 2, 3):
        assert list(rows(cls, depth)) == list(rows(Source(cls), depth))


@pytest.mark.parametrize('decorator', ['', '@save()', '@save(to_code=True)'])
def test_class_source_edits_follow_the_save_mode(show, tmp_path, monkeypatch, decorator):
    from meltygui import Source
    from meltygui.core.runtime import app_save
    from meltygui.model.tree_model import Code

    text = STYLE_INPUTS.replace('class StyleInputs:', decorator + '\nclass StyleInputs:')
    module, path = imported(tmp_path, monkeypatch, text, 'style_inputs')
    cls = module.StyleInputs
    source = Source(cls)
    assert source['effect'][1]['bevel'] == .9156
    host = show(cls, width=400., height=260., expand=3)
    x, y = field(8)  # effect, 0, strength, 1, bevel
    drag(host, x, x + 20, y)
    assert cls.effect[0].values['strength'] == (1.3184,)
    assert cls.effect[1].values['bevel'] == pytest.approx((.9656,))
    host.frame(editable=False)
    drag(host, x, x + 20, y)
    assert cls.effect[1].values['bevel'] == pytest.approx((.9656,))
    rows = dict_view.Rows(cls, 1, ()).top
    rows.put('outline', Code('lambda parent, delta: 3'))
    assert cls.outline(1, 2) == 3 and source['outline'].endswith(': 0')
    assert path.read_text() == text and app_save.write()
    expected = text.replace('bevel=0.9156', 'bevel=0.9656').replace('delta: 0', 'delta: 3')
    saved = expected if 'to_code' in decorator else text
    assert path.read_text() == saved
    again, _ = imported(tmp_path, monkeypatch, saved, 'style_inputs')
    assert again.StyleInputs.outline(1, 2) == (3 if decorator else 0)
    assert again.StyleInputs.effect[1].values['bevel'] == pytest.approx((.9656 if decorator else .9156,))


CALLS = '''from meltygui import effects, save

events = []


def make(size, *, extra):
    events.append((size, extra))
    return lambda: size + extra


@save()
class Rules:
    effect = effects.shadow(strength=1.0)  # keep the call
    scale = make(2, extra=max(3, 4))
    outline = lambda parent, delta: 0
    size = int(7.5)


class Child(Rules):
    pass
'''


@pytest.mark.parametrize('decorator', ['', '@save()', '@save(to_code=True)'])
def test_class_call_edits_follow_the_class_save_mode(show, tmp_path, monkeypatch, decorator):
    from meltygui import Source, effects
    from meltygui.core.runtime import app_save

    text = CALLS.replace('@save()', decorator)
    module, path = imported(tmp_path, monkeypatch, text, 'class_calls')
    rules = module.Rules
    assert Source(rules)['effect'].plain() == {'strength': 1.0}
    assert class_view.names(rules) == ['effect', 'scale', 'outline', 'size']
    host = show(rules, width=400., height=260., expand=2)
    assert module.events == [(2, 4)]
    x, y = field(1)
    drag(host, x, x + 40, y)
    assert host.result[1] is rules
    assert rules.effect.values['strength'] == pytest.approx((1.1,))
    assert effects.shadow.values['strength'] == (0.35,)
    host.frame(editable=False)
    drag(host, x, x + 40, y)
    assert rules.effect.values['strength'] == pytest.approx((1.1,))
    assert Source(rules)['effect']['strength'] == 1. and path.read_text() == text
    assert app_save.write()
    expected = text.replace('strength=1.0', 'strength=1.1') if 'to_code' in decorator else text
    assert path.read_text() == expected
    again, _ = imported(tmp_path, monkeypatch, expected, 'class_calls')
    want = 1.1 if decorator else 1.
    assert again.Rules.effect.values['strength'] == pytest.approx((want,))
    assert dict_view.Rows(again.Rules, 2, ()).top.item('effect')['strength'] == pytest.approx(want)


def test_call_arguments_use_source_keys_and_rebuild_only_the_edited_field(tmp_path, monkeypatch):
    from meltygui import Source

    module, path = imported(tmp_path, monkeypatch, CALLS, 'class_calls')
    rules, child = module.Rules, module.Child
    root = dict_view.Rows({'child': child}, 4, ()).top.open[0]
    scale = root.item('scale')
    assert scale.plain() == Source(rules)['scale'].plain() == {0: 2, 'extra': {0: 3, 1: 4}}
    assert module.events == [(2, 4)]
    scale['extra'][1] = 8
    scale[0] = 5
    assert module.events == [(2, 4), (2, 8), (5, 8)]
    assert child.scale() == 13 and rules.scale() == 6
    assert dict_view.Rows(child, 2, ()).top.item('scale')[0] == 5
    root.item('size')[0] = 12.5
    assert child.size == 12 and rules.size == 7
    assert path.read_text() == CALLS


def test_class_call_follows_a_new_definition_without_losing_edits(tmp_path, monkeypatch):
    from meltygui import Source

    module, _ = imported(tmp_path, monkeypatch, CALLS, 'class_calls')
    source = Source(module.Rules)
    rows = dict_view.Rows(module.Rules, 2, ())
    first = rows.top.item('effect')
    first['strength'] = .75
    source['effect']['strength'] = .5
    source.file.settle()
    rows.top = rows.check(rows.top)
    assert rows.top.item('effect')['strength'] == .5
    first['strength'] = .25
    assert module.Rules.effect.values['strength'] == (.5,)


def test_class_call_with_no_arguments_keeps_an_empty_branch(tmp_path, monkeypatch):
    module, _ = imported(tmp_path, monkeypatch, CALLS.replace('strength=1.0', ''), 'class_calls')
    assert dict_view.Rows(module.Rules, 2, ()).top.item('effect').plain() == {}


def test_a_class_that_cannot_be_written_is_read_only(show):
    host = show(int)
    host.click(12, 10)
    assert not host.result[0] and host.result[1] is int


def typing(host):
    """Whether a view of the host holds a typing session."""
    return any(getattr(state, 'field', None) is not None for state in host.cache.states.values())


def test_typing_ends_when_its_row_goes_out_of_sight(show):
    data = {f'item {at}': at for at in range(1000)}
    host = collection(show, data)
    host.click(*field(1))
    host.frame(text='77')
    assert typing(host)
    host.frame((200., 100.), wheel=-50.)                        # the row is far above the view now
    host.frame()
    host.frame((200., 100.), wheel=50.)                         # and back: the same row is a new view
    host.frame()
    assert not typing(host)
    assert all(data[f'item {i}'] == i for i in range(1000) if i != 1)


def taken(host, x, y):
    """Whether a view keeps a left drag that starts at (x, y) from the window the host would move."""
    from test_editor_pointer import kept
    host.frame((x, y))
    held = kept(host, (x, y))
    assert 'right_mouse_dragged' not in held, 'a right drag resizes the window over every view'
    assert host.cache.imgui_input.left == ('left_mouse_dragged' in held)
    return host.cache.imgui_input.left


def test_a_left_drag_is_the_windows_except_over_a_control(show):
    data = {'flag': True, 'count': 3, 'name': 'melty', 'none': None, 'inner': {'a': 1}}
    host = collection(show, data)
    assert not taken(host, 40., ROW * 1.5), "a leaf's key"
    assert not taken(host, 200., 240.), 'the empty space below the rows'
    assert not taken(host, 380., ROW * .5), 'beside the True chip, in its row'
    assert not taken(host, 200., ROW * 3.5), 'None, which is read only'
    assert not taken(host, 300., ROW * 4.5), "beside a branch's key"
    assert taken(host, 180., ROW * .5), 'the chip: a press flips it'
    assert taken(host, 200., ROW * 1.5), 'a number: the drag changes it'
    assert taken(host, 200., ROW * 2.5), 'a text: the drag selects in it'
    assert taken(host, 30., ROW * 4.5), "a branch's key: a press opens it"


def test_read_only_values_leave_the_left_drag_to_the_window(show):
    data = {'flag': True, 'count': 3, 'name': 'melty', 'inner': {'a': 1}}
    host = collection(show, data, editable=False)
    for row in range(3):
        assert not taken(host, 180., ROW * (row + .5))
    assert taken(host, 30., ROW * 3.5), "a branch's key still opens"


def test_an_edit_is_written_into_a_list_an_object_and_a_mapping_that_is_no_dict(show):
    import collections
    import dataclasses

    @dataclasses.dataclass
    class Camera:
        on: bool = False
        fov: int = 60

    camera, items, table = Camera(), [False, 3], collections.UserDict(on=False)
    data = {'camera': camera, 'items': items, 'table': table}
    host = collection(show, data, expand=2)                    # rows: camera, on, fov, items, 0, 1, table, on
    for row in (1, 4, 7):
        host.click(*field(row))
    x, y = field(2)
    drag(host, x, x + 20, y)
    assert camera == Camera(True, 65) and items == [True, 3] and table == {'on': True}
    assert data['camera'] is camera and data['items'] is items and data['table'] is table
    assert host.result[1] is data


def test_a_list_is_drawn_at_the_top_and_keeps_its_identity(show):
    data = [False, 'text', None]
    host = collection(show, data)
    assert host.tree.rows.count == 3
    host.click(*field(0))
    assert data == [True, 'text', None] and host.result[1] is data


def test_read_only_color_leaves_input_to_the_window(show):
    host = collection(show, {'background': (0.47, 0.26, 0.37)}, editable=False)
    assert not taken(host, *field(0))


def test_tuple_returns_a_replacement_at_the_top(show):
    original = (False, 4)
    host = collection(show, original)
    host.click(*field(0))
    assert value(host) == (True, 4) and original == (False, 4)


def test_tuple_edit_rebuilds_to_the_writable_parent(show):
    original = ((False,), 3)
    data = {'pair': original}
    host = collection(show, data, expand=3)
    host.click(*field(2))
    assert data['pair'] == ((True,), 3) and original == ((False,), 3)
    assert host.result[1] is data


@pytest.mark.parametrize('owner', ['root', 'dict', 'inspect', 'proxy', 'disabled'])
def test_named_field_in_a_frozen_record(show, owner):
    """Allow any layout. Follow the named field through replacement and reversal on the same press."""
    from collections import namedtuple
    from dataclasses import dataclass, field
    from types import MappingProxyType

    from meltygui.model.source_binding_model import Bindings, _Observed

    Point = namedtuple('Point', 'x y')

    @dataclass(frozen=True, slots=True)
    class Camera:
        position: Point
        derived: int = field(init=False, default=7)

    original = Camera(Point(3, 4))
    data = {'camera': original}
    path = ('camera',)
    if owner == 'root':
        source, path = original, ()
    elif owner == 'inspect':
        source, path = Bindings({'data': _Observed(data)}), ('data', 'camera')
    elif owner == 'proxy':
        source = MappingProxyType(data)
    else:
        source = data
    host = collection(show, source, expand=4, editable=owner != 'disabled')

    def position(*parts):
        node = host.field('draw_int', *path, *parts)
        x, y = host.cache.position(node)
        return x + 20, y + ROW / 2

    assert not taken(host, *position('derived'))
    start = position('position', 'x')
    end = start[0] + 24, start[1]
    host.frame(start, True)
    host.frame(end, True)
    host.frame()
    first = value(host) if not path else data['camera']
    if owner in ('proxy', 'disabled'):
        assert first is original
    else:
        assert first.position.x > 3 and first.position.y == 4
        assert type(first) is Camera and type(first.position) is Point
    host.frame(start, True)
    host.frame(start, False)
    host.frame()
    assert (value(host) if not path else data['camera']) == original == Camera(Point(3, 4))


def test_what_cannot_be_written_is_read_only_and_a_dict_inside_it_is_not(show):
    import types
    inner = {'on': False}
    data = {'pair': (False, None, inner), 'proxy': types.MappingProxyType({'on': False})}
    host = collection(show, data, expand=3)                    # rows: pair, 0, 1, 2, on, proxy, on
    assert host.tree.rows.count == 7
    assert not taken(host, 180., ROW * 6.5)
    for row in (1, 4, 6):
        host.click(*field(row))
    assert data['pair'] == (True, None, {'on': True}) and data['pair'][2] is inner
    assert data['proxy']['on'] is False
