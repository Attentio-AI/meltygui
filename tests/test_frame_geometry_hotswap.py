"""Slotted-class refactors remain usable by a process running the previous schema."""
import sys
import types
from types import SimpleNamespace

from meltygui.code.hotswap import _hotswap_class, _recompile_module

# A checkpoint's slot layout (the former os_frame.Context) and the refactored
# constructor an edit brings. Keeping the class identity must still let the
# new constructor run after an in-place edit.
LIVE = '''class Context:
    __slots__ = ("axis", "base", "os_near0", "os_far0", "lists", "specs", "walls",
                 "drags", "os_ids", "shifted", "move")
    def __init__(self, axis):
        self.axis = axis
        self.base = 25.
        self.shifted = ()
'''
EDITED = '''class Context:
    __slots__ = ("axis", "base", "os_near0", "os_far0", "lists", "specs", "walls",
                 "drags", "os_ids", "shifted", "move")

    def __init__(self, axis):
        self.axis = axis
        self.base = 0.0
        self.os_near0 = 0.0
        self.os_far0 = 0.0
        self.lists, self.specs, self.drags = [], [], []
        self.walls = frozenset()
        self.os_ids = frozenset()
        self.shifted = ()
        self.move = False

    @property
    def native(self):
        return self.shifted.native
'''


def test_slotted_refactor_preserves_live_class_layout(monkeypatch):
    module = types.ModuleType('_frame_context_hotswap_test')
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(LIVE, module.__dict__)
    live_class = module.Context
    active = live_class('x')
    assert _recompile_module(module, EDITED, '/tmp/frame_context_hotswap_test.py') is None
    assert module.Context is live_class
    assert active.axis == 'x' and active.base == 25.
    fresh = live_class('y')
    assert fresh.axis == 'y' and fresh.base == 0.


def test_a_slotted_class_edit_reaches_live_instances_and_subclasses():
    """(The source scanner's slotted nodes were swapped like this while a parse held them.)"""
    class Node:
        __slots__ = ('lineno', 'col_offset', 'end_lineno', 'end_col_offset')

    class Module(Node):
        __slots__ = ('body',)

    class Edited:
        __slots__ = ('lineno', 'col_offset', 'end_lineno', 'end_col_offset')
        _charcols = True

        def _pos(self, first, last):
            self.lineno, self.col_offset = first.start
            self.end_lineno, self.end_col_offset = last.end
            return self

    node, module = Node(), Module()
    _hotswap_class(Node, Edited)
    token = SimpleNamespace(start=(1, 0), end=(1, 3))
    assert node._pos(token, token) is node and (node.lineno, node.end_col_offset) == (1, 3)
    assert module._pos(token, token) is module and Module._charcols
    module.body = []
    assert module.body == [] and Module.__slots__ == ('body',) and Node.__slots__ == Edited.__slots__
