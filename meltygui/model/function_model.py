"""Inspect one live function. Its editable tree follows the function's lifetime, not the file's."""
import __future__
import ast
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
        if code.co_name == '<lambda>':
            tree = _lambda(function, code, scope.file)
            if tree is None:
                return None
        else:
            # Compile the enclosing definition so the compiler sees free variables and class scope.
            keys = scope.key_path
            scope.key_path = keys[:1]
            lines = scope.lines()
            if lines is None:
                return None
            first, last = lines
            text = scope.file.native.span(first, last + 1)
            tree = Live(function, code, keys, first, Source(text, scope.path))
        LIVE[function] = tree
    tree.sync()
    tree.note()
    return tree.rows()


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

    def rows(self):
        return self.under(self.keys)

    def replacement(self):
        flags = self.code.co_flags & __future__.annotations.compiler_flag
        block = compile('\n' * self.first + self.source.text, self.source.path, 'exec', flags, True)
        return named(block, {}).get(self.code.co_qualname)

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
            try:
                updated = self.replacement()
            except (SyntaxError, ValueError):
                return  # Keep the last working definition while an expression is incomplete.
            if updated is None or updated.co_freevars != self.code.co_freevars:
                return
            dispatch.recode(function, updated)
            self.code = updated
        from meltygui.core.styling.relative_style import rule_edited
        rule_edited(function)


def _lambda(function, code, file):
    """Read only the statement containing the lambda. Siblings share a qualified name."""
    if file.tree.at() < 0:
        return None  # The view wakes when the reading lands.
    line = code.co_firstlineno - 1
    first = line
    while not (spans := file.statements(first, line)):
        if not first:
            return None
        first = max(0, first - (line - first + 1))  # Look back over a continued statement.
    if spans[-1][1] < line:
        return None
    first, last = spans[-1]
    text = file.native.span(first, last)
    indent = len(text) - len(text.lstrip())
    try:
        statement = ast.parse(text[indent:])
    except SyntaxError:
        return None
    candidates = [node for node in ast.walk(statement)
                  if isinstance(node, ast.Lambda) and first + node.lineno - 1 == line]
    if len(candidates) > 1:
        position = next(((row - first, col - (indent if row == first + 1 else 0))
                         for row, _, col, end in code.co_positions() if col is not None and col < end), None)
        if position:
            candidates = [node for node in candidates if
                          (node.lineno, node.col_offset) <= position < (node.end_lineno, node.end_col_offset)]
        # CPython can omit columns for a constant return.
        if len(candidates) > 1:
            candidates = [node for node in candidates if _matches(node, function, code)]
    if not candidates:
        return None
    node = candidates[0]
    args, body = ast.unparse(node.args), ast.unparse(node.body)
    # The same private tree as a named function gives defaults and the expression their usual editors.
    source = Source(f'def rule({args}):\n    expression = {body}\n', file.path)
    return _Lambda(function, code, args, source)


def _matches(node, function, code):
    """Distinguish same-line lambdas without calling them or evaluating their defaults."""
    other = _compile_lambda(code, ast.unparse(node.args), ast.unparse(node.body))
    if (other.co_varnames, other.co_consts, other.co_names) != (code.co_varnames, code.co_consts, code.co_names):
        return False
    defaults = function.__defaults__ or ()
    if len(defaults) != len(node.args.defaults):
        return False
    keyword = function.__kwdefaults__ or {}
    pairs = list(zip(node.args.defaults, defaults))
    pairs.extend((value, keyword.get(arg.arg)) for arg, value in zip(node.args.kwonlyargs, node.args.kw_defaults))
    return all(not isinstance(expr, ast.Constant) or type(value) is type(expr.value) and value == expr.value
               for expr, value in pairs)


def _compile_lambda(code, args, body):
    """Compile this lambda alone. An outer lambda supplies its original closure names."""
    text = f'lambda {args}: ({body})'
    if code.co_freevars:
        text = f'lambda {", ".join(code.co_freevars)}: {text}'
    block = compile(text, code.co_filename, 'eval', dont_inherit=True)
    for _ in range(1 + bool(code.co_freevars)):
        block = next(const for const in reversed(block.co_consts) if isinstance(const, CodeType))
    return block.replace(co_qualname=code.co_qualname, co_firstlineno=code.co_firstlineno)


class _Lambda(Live):
    def __init__(self, function, code, args, source):
        super().__init__(function, code, ('rule',), 0, source)
        self.args = args
        self.typed = None

    def rows(self):
        return self

    def __iter__(self):
        return iter(('parameters', 'expression'))

    def __getitem__(self, key):
        if key == 'expression' and self.typed is not None:
            return self.typed
        rule = self.top['rule']
        return rule['parameters'] if key == 'parameters' else rule['locals'][key]

    def __setitem__(self, key, value):
        # Keep the row present even while the expression is blank or incomplete.
        self.typed = value if isinstance(value, Code) else None
        self.top['rule']['locals'][key] = str(value) if self.typed is not None else value

    def replacement(self):
        body = self.typed
        if body is None:
            _, low, high = self.spot(self.top['rule']['locals'], 'expression')
            body = self.source.native.slice(low, high)
        return _compile_lambda(self.code, self.args, body) if body.strip() else None
