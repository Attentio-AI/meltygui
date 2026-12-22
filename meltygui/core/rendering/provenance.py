"""Where an argument came from, read off the call in progress: `draw(d['gain'])` gives `(d, 'gain')`.

A float carries no identity, so the expression at the call is the only witness. Its text is parsed once per
call site. After that a call re-reads the chain from the live frame, and `is` decides whether it is believed.
So it can only be wrong between equal values, where the chain leads elsewhere by the time of the call: a variable
set in an earlier turn of a loop or through `nonlocal`, a view run by C (`max(a, b, key=view)`), an edited file.

To follow another kind of expression: `_reader` lists all that is ever evaluated, `_resolve` where a name leads.
"""
import ast
import dis
import linecache
from functools import cache
from itertools import islice, takewhile
from operator import getitem
from types import ModuleType

PLANS = {}  # (id(code), f_lasti, id(callee), name) -> plan and both codes, held so their ids stay taken
STORES = 'STORE_FAST', 'STORE_NAME', 'STORE_DEREF'  # not STORE_GLOBAL: other functions write those
SCOPES = ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp


def origins(frame, value, name=None):
    """`(exact, [(container, key), ...])` for the first argument of the call `frame` is suspended at.

    Exact: `container[key]`, or the attribute, is `value` itself. Otherwise the list holds what the expression
    was computed from. `name` is the callee's first parameter, for a call that passes it by keyword."""
    try:
        exact, steps, parameter = _plan(frame, None, name)
        while parameter:
            callee, frame = frame.f_code, frame.f_back
            exact, steps, parameter = _plan(frame, callee, parameter)
        names, found = frame.f_locals, []
        for step in steps:
            try:
                holder, key, item = step(names, frame)
            except Exception:
                continue  # the branch not taken: `d['a'] if 'a' in d else 0`
            if exact:
                return (True, [(holder, key)]) if item is value else (False, [])
            if not isinstance(item, ModuleType) and not any(holder is x and key == k for x, k in found):
                found.append((holder, key))
        return False, found
    except Exception:
        return False, []


def _plan(frame, callee, name):
    """`(exact, steps, parameter)` of an argument: the chains to read, or the parameter to follow to the caller."""
    site = id(frame.f_code), frame.f_lasti, id(callee), name
    if site not in PLANS:
        try:
            plan = _resolve(frame, _argument(frame, callee, name))
        except Exception:
            plan = False, (), None  # no source, a trampoline, or an operator, `with` or `for` that calls
        PLANS[site] = plan, frame.f_code, callee
    return PLANS[site][0]


def _argument(frame, callee, name):
    """The expression bound to a parameter of `callee`, or to the first one where it is unknown."""
    at = next(islice(frame.f_code.co_positions(), frame.f_lasti // 2, None))
    call = ast.parse(_text(frame, at, at), mode='eval').body
    index = 0
    if callee:
        func = _reader(call.func)(frame.f_locals, frame)
        if func.__code__ is not callee:
            raise LookupError('another call is in progress')
        index = callee.co_varnames.index(name)
        index = index - hasattr(func, '__self__') if index < callee.co_argcount else -1
    plain = takewhile(lambda arg: not isinstance(arg, ast.Starred), call.args)
    given = dict(enumerate(plain)) | {word.arg: word.value for word in call.keywords}
    return given.get(index) or given[name]


def _resolve(frame, node):
    if isinstance(node, ast.Name):
        writes = _writes(frame.f_code)
        [write] = writes[node.id]
        if write is None:
            return False, (), node.id
        [statement] = ast.parse(_text(frame, *write)).body
        value = statement.value
        moved = any(len(writes.get(n.id, ())) > 1 for n in ast.walk(value) if isinstance(n, ast.Name))
        if moved or isinstance(statement, ast.AugAssign) or isinstance(value, ast.Tuple):
            raise LookupError('`g = d[k]` before another k, `g += d[k]`, or one of several targets')
        return _resolve(frame, value)
    step = _step(node)
    return bool(step), [step] if step else _inputs(node), None


@cache
def _writes(code):
    """Every binding of a local: None for a parameter, else the positions `name = expression` starts and ends at."""
    writes = {name: [None] for name in code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]}
    for op in dis.get_instructions(code):
        if op.opname in STORES:
            writes.setdefault(op.argval, []).append((op.positions, value))
        if op.opname != 'EXTENDED_ARG':
            value = op.positions  # the last instruction before a store ends where its statement does
    return writes


def _text(frame, first, last):
    """The source from the start of one position to the end of another. Columns count bytes."""
    (line, _, start, _), (_, end_line, _, end) = first, last
    linecache.checkcache(frame.f_code.co_filename)
    lines = linecache.getlines(frame.f_code.co_filename, frame.f_globals)[line-1:end_line]
    lines = [text.encode() for text in lines]
    lines[-1] = lines[-1][:end]
    return b''.join(lines)[start:]


def _step(node):
    """`X[K]` or `X.K` as a function of `(locals, frame)` that gives `(X, K, item)`, None for all else."""
    if isinstance(node, (ast.Attribute, ast.Subscript)):
        get, key = (getattr, ast.Constant(node.attr)) if isinstance(node, ast.Attribute) else (getitem, node.slice)
        holder, key = _reader(node.value), _reader(key)
        if holder and key:
            return lambda names, frame: (x := holder(names, frame), k := key(names, frame), get(x, k))


def _reader(node):
    """The value of a node as a function of `(locals, frame)`, None for a node that could call."""
    match node:
        case ast.Constant(value=constant):
            return lambda names, frame: constant
        case ast.Name(id=name):
            return lambda names, frame: (names[name] if name in names else frame.f_globals[name]
                                         if name in frame.f_globals else frame.f_builtins[name])
        case ast.Tuple(elts=parts) if all(parts := [_reader(part) for part in parts]):
            return lambda names, frame: tuple([part(names, frame) for part in parts])
    if step := _step(node):
        return lambda names, frame: step(names, frame)[2]


def _inputs(node):
    """The longest chains inside an expression. A nested scope has names this frame does not."""
    if step := _step(node):
        return [step]
    parts = [] if isinstance(node, SCOPES) else list(ast.iter_child_nodes(node))
    if isinstance(node, ast.Call):
        parts[:1] = ast.iter_child_nodes(node.func)  # not the function, but what a method is called on
    parts.sort(key=lambda part: (getattr(part, 'lineno', 0), getattr(part, 'col_offset', 0)))
    return [step for part in parts for step in _inputs(part)]
