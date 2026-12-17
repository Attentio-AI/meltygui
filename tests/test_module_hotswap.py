"""Whole-module hotswap keeps live enum members, functions and closure state."""
from meltygui.core.melty import Melty


def test_state_enum_classification_survives_whole_module_hotswap(monkeypatch):
    import sys
    import types
    from unittest.mock import MagicMock
    from meltygui.code.hotswap import _recompile_module

    source = '''from enum import Enum
class Anchor(Enum):
    NEAR = 'near'
    FAR = 'far'
FAR_ANCHORS = (Anchor.FAR,)
def classify(value=Anchor.FAR):
    return value in FAR_ANCHORS
'''
    module = types.ModuleType('_geometry_anchor_hotswap_test')
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(Melty, 'cache', MagicMock())
    exec(source, module.__dict__)
    live_anchor, live_classify = module.Anchor.FAR, module.classify
    assert _recompile_module(module, source, '/tmp/geometry_anchor_hotswap_test.py') is None
    assert module.Anchor.FAR is live_anchor
    assert module.FAR_ANCHORS[0] is live_anchor
    assert module.classify is live_classify
    assert live_classify() and live_classify(live_anchor)


def test_hotswap_factory_updates_live_wrapper_and_keeps_closure_state(monkeypatch):
    import sys
    import types
    from unittest.mock import MagicMock
    from meltygui.code.hotswap import _recompile_module

    source = '''def make_view():
    state = {'calls': 0}
    def draw_inner_main():
        state['calls'] += 1
        return state['calls'] * 10
    def wrapper():
        return draw_inner_main()
    return wrapper, state
'''
    module = types.ModuleType('_geometry_wrapper_hotswap_test')
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(Melty, 'cache', MagicMock())
    exec(source, module.__dict__)
    wrapper, state = module.make_view()
    assert wrapper() == 10
    edited = source.replace('* 10', '* 20')
    assert _recompile_module(module, edited, '/tmp/geometry_wrapper_hotswap_test.py') is None
    assert wrapper() == 40
    assert state == {'calls': 2}

    # A process that already received a factory-only swap can retain wrappers
    # from an older generation; another swap must repair those too.
    orphan, orphan_state = module.make_view()
    assert orphan() == 20
    newer = source.replace('* 10', '* 30')
    scratch = {}
    exec(compile(newer, '/tmp/geometry_wrapper_hotswap_test.py', 'exec'), scratch)
    module.make_view.__code__ = scratch['make_view'].__code__
    assert _recompile_module(module, newer, '/tmp/geometry_wrapper_hotswap_test.py') is None
    assert orphan() == 60
    assert orphan_state == {'calls': 2}
