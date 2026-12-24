"""Inspect one live function. Its editable tree follows the function's lifetime, not the file's."""
import __future__
import inspect
import weakref
from types import CodeType, FunctionType

from meltygui.core.runtime import dispatch
from meltygui.model.source_model import Source
from meltygui.model.tree_model import INLINE, Code, Tree

LIVE = weakref.WeakKeyDictionary()


def live(function):
    """Share the rows of this function across inspectors. The first frame may still be loading."""
    if not isinstance(function, FunctionType):
        return None
    function = inspect.unwrap(function, stop=dispatch.recorded)
    if not isinstance(function, FunctionType):
        return None
    code = dispatch.code(function)
    tree = LIVE.get(function)
    if tree is None or tree.code is not code:
        try:
            scope = Source(function)
        except TypeError:
            return None
        # Compile the enclosing definition so the compiler sees free variables and class scope.
        keys = scope.key_path
        scope.key_path = keys[:1]
        lines = scope.lines()
        if lines is None:
            return None
        first, last = lines
        text = scope.file.native.span(first, last + 1)
        tree = LIVE[function] = Live(function, code, keys, first, Source(text, scope.path))
    tree.sync()
    tree.note()
    return tree.under(tree.keys)


def named(code, found):
    """Every code object under `code` by its qualified name; of two the later one, the definition that stands."""
    for const in code.co_consts:
        if isinstance(const, CodeType):
            found[const.co_qualname] = const
            named(const, found)
    return found


def default(function, name, inside, value):
    """Make `value` the default of the parameter `name`, or the item under the keys `inside` of it."""
    code, keyword = dispatch.code(function), function.__kwdefaults__
    if keyword and name in keyword:
        top, at = keyword, name
    else:
        top, names = list(function.__defaults__ or ()), code.co_varnames[:code.co_argcount]
        at = names.index(name) - len(names) + len(top) if name in names else -1
        if at < 0:
            return
    try:
        held, key = top, at
        for step in inside:
            held, key = held[key], step
        held[key] = value
    except (LookupError, TypeError):
        return                      # the live default is not what the text says: left as it is
    if top is not keyword:
        function.__defaults__ = tuple(top)


class Live(Tree):
    """Compile edited literals without executing the definition, its decorators or its defaults."""

    def __init__(self, function, code, keys, first, source):
        super().__init__(source)
        self.target = weakref.ref(function)
        self.code, self.keys, self.first = code, keys, first
        source.grown = self
        source.models.add(self)
        if source.native.size <= INLINE:
            self.read()
        else:
            self.ask()

    def put(self, branch, key, value):
        function = self.target()
        if function is None or dispatch.code(function) is not self.code:
            return
        head = self.source.head
        super().put(branch, key, value)
        if self.source.head == head:
            return
        path = branch.path[len(self.keys):] + (key,)
        if path[0] == 'parameters':
            if isinstance(value, Code):
                return
            default(function, path[1], path[2:], value)
            dispatch.sync(function)
        else:
            flags = self.code.co_flags & __future__.annotations.compiler_flag
            try:
                block = compile('\n' * self.first + self.source.text, self.source.path, 'exec', flags, True)
            except (SyntaxError, ValueError):
                return  # Keep the last working definition while an expression is incomplete.
            updated = named(block, {}).get(self.code.co_qualname)
            if updated is None or updated.co_freevars != self.code.co_freevars:
                return
            dispatch.recode(function, updated)
            self.code = updated
        from meltygui.core.styling.relative_style import rule_edited
        rule_edited(function)
