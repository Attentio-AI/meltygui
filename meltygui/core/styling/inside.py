"""Selector progress, scoped Python calls and the table carried by a retained declaration."""
from contextlib import ExitStack
import inspect
from dataclasses import dataclass, field, replace
from types import FunctionType

from meltygui.core.rendering.keyed import keyed
from meltygui.core.rendering.shaped import Shaped
from meltygui.core.runtime.function_dispatch import original as unwrapped, redirect

MISSING = object()


def body(fn):
    if getattr(fn, '__gui__', False):
        definition = getattr(fn, '__gui_definition__', None)
        return definition[0] if definition else fn.__wrapped__
    return fn


def renderer(target, function):
    """Give an ordinary callable a native parameter plan, including positional-only parameters."""
    if isinstance(function, FunctionType) and not any(
            p.kind in (p.POSITIONAL_ONLY, p.VAR_POSITIONAL) for p in inspect.signature(function).parameters.values()):
        return function
    try:
        signature = inspect.signature(target)
    except (ValueError, TypeError):
        def invoke(input_value):
            return target(input_value)
        return invoke
    params = []
    positional = []
    for p in signature.parameters.values():
        if p.kind is p.VAR_POSITIONAL:
            if not params:
                positional.append('input_value')
                params.append(inspect.Parameter('input_value', p.POSITIONAL_OR_KEYWORD))
        elif p.kind is p.POSITIONAL_ONLY:
            positional.append(p.name)
            params.append(p.replace(kind=p.POSITIONAL_OR_KEYWORD))
        else:
            params.append(p)

    def invoke(**kwargs):
        args = tuple(kwargs.pop(name) for name in positional)
        return target(*args, **kwargs)

    invoke.__signature__ = signature.replace(parameters=params)
    invoke.__name__ = getattr(target, '__name__', type(target).__name__)
    invoke.__qualname__ = getattr(target, '__qualname__', invoke.__name__)
    return invoke


def validate(table):
    from .relative_style import style
    if not isinstance(table, dict):
        raise TypeError(f'inside must give a table, got {table!r}')
    for key, row in table.items():
        path = key if isinstance(key, tuple) else (key,)
        if not path or not all(isinstance(step, (FunctionType, type, str, Shaped)) for step in path):
            raise TypeError(f'invalid selector {key!r}')
        if not isinstance(row, style):
            raise TypeError(f'invalid style {row!r} for {key!r}')
    return table


@dataclass(frozen=True)
class Row:
    key: object
    path: tuple
    properties: dict = field(compare=False)
    source: object = field(compare=False)
    signature: dict
    met: int = 0


def value_key(value, parents):
    from .relative_style import style
    if isinstance(value, style):
        if id(value) in parents:
            return style, parents.index(id(value))
        return style, signature(value.properties(), parents + (id(value),))
    if type(value) in (int, float, str, bool, bytes, type(None)):
        return type(value), value
    if type(value) is tuple:
        return tuple(value_key(item, parents) for item in value)
    return id(value)


def cell_key(cell, parents):
    try:
        return value_key(cell.cell_contents, parents)
    except ValueError:
        return MISSING


def signature(properties, parents=()):
    """Snapshot nested tables by their ordered content, including a reference back to an outer table."""
    children = properties.get('inside')
    if isinstance(children, FunctionType):
        # A body may write a fresh lambda for the same rule on every run.
        captured = tuple(cell_key(cell, parents) for cell in children.__closure__ or ())
        rule = (children.__code__, id(children.__globals__), captured,
                tuple(value_key(x, parents) for x in children.__defaults__ or ()),
                tuple((k, value_key(v, parents)) for k, v in (children.__kwdefaults__ or {}).items()))
        return properties | {'inside': rule}
    if not isinstance(children, dict):
        return properties
    if id(children) in parents:
        nested = parents.index(id(children))
    else:
        seen = parents + (id(children),)
        nested = tuple((key, signature(value.properties(), seen)) for key, value in children.items())
    return properties | {'inside': nested}


def table(rule, around):
    relative = callable(rule)
    parent = {row.key: row for row in around} if relative else {}
    values = validate(rule({k: r.source for k, r in parent.items()})) if relative else rule
    result = []
    for key, source in values.items():
        previous = parent.get(key)
        if previous and previous.source is source:
            result.append(previous)
        else:
            path = key if isinstance(key, tuple) else (key,)
            properties = source.properties()
            result.append(Row(key, path, properties, source, signature(properties)))
    return tuple(result)


def match(step, fn, value, name):
    if isinstance(step, str):
        return step == name
    if isinstance(step, type):
        return step is object or value is not MISSING and isinstance(value, step)
    if isinstance(step, Shaped):
        return value is not MISSING and step.matches(value)
    return body(step) is fn


def select(rows, fn, value, name):
    winners = {}
    for order, row in enumerate(rows):
        path = row.path
        last = path[-1]
        if row.met != len(path) - 1 or not match(last, fn, value, name):
            continue
        mro = type(value).__mro__
        distance = mro.index(last) if isinstance(last, type) and last in mro else 0
        rank = (isinstance(last, str), len(path), -distance, order)
        for prop, given in row.properties.items():
            if prop not in winners or winners[prop][0] < rank:
                winners[prop] = rank, given
    return {key: item[1] for key, item in winners.items()}


def advance(rows, fn, value, name):
    return tuple(replace(r, met=r.met + 1) if r.met < len(r.path) - 1
                 and match(r.path[r.met], fn, value, name) else r for r in rows)


def hooks(rows):
    functions = {fn for r in rows for fn in r.path if isinstance(fn, FunctionType) and not getattr(fn, '__gui__', False)}
    if functions:
        stack = ExitStack()
        for fn in functions:
            stack.enter_context(redirect(fn, plain))
        return stack


def plain(fn, original, args, kwargs):
    from . import relative_style as styles
    levels = styles.running()
    node = levels.owner.stack[-1] if levels else 0
    rows = context(levels, node)
    if not any(fn in row.path for row in rows):
        return original(*args, **kwargs)
    if args:
        value = args[0]
    else:
        first = next(iter(inspect.signature(original).parameters.values()), None)
        value = kwargs.get(first.name, first.default) if first else MISSING
    name = kwargs.get('name', kwargs.get('key'))
    props = select(rows, fn, value, name)
    target = props.pop('view', fn)
    children = advance(rows, body(target), value, name)
    inner = props.pop('inside', None)
    if inner is not None:
        children = table(inner, children)
    with ExitStack() as stack:
        if inner is not None:
            extra = hooks(children)
            if extra:
                stack.enter_context(extra)
        if props:
            stack.enter_context(styles.style(**props))
        # A frame of a plain function belongs to the retained body it runs in.
        active.append((levels, node, children, block_count(levels, node)))
        try:
            return (original if target is fn else unwrapped(target))(*args, **kwargs)
        finally:
            active.pop()


active = []


def blocks(levels, node):
    from .relative_style import LOOSE
    return levels.stacks.get(node, ()) if node else LOOSE


def immediate(window, function, options):
    """An uncached view has no retained declaration. Apply its row for the duration of its call."""
    from .relative_style import STYLES, _renderer_name, style
    from meltygui.core.rendering.gui_prototype import _bind_native, ABSENT
    normal = _bind_native(window.native, function, **options)
    variants = {}
    window.cache.shared_natives.append(variants)
    name = _renderer_name(function)
    levels = window.cache.levels

    def draw(value=ABSENT, /, *more, **kwargs):
        own = STYLES.get(name)
        if not levels.tables and not (own and own.get('effect')):
            return normal(value, *more, **kwargs)
        node = window.cache.stack[-1] if window.cache.stack else 0
        tables = levels.enable_tables()
        props, children = tables.lookup(node, function, value, kwargs.get('name'), kwargs.get('key'))
        target = props.pop('view', None)
        props.pop('inside', None)
        if own and 'effect' in own:
            props.setdefault('effect', own['effect'])
        run = normal
        if target is not None and body(target) is not function:
            variant = variants.get(id(target))
            if variant is None:
                declared = getattr(target, '__gui_definition__', (None, {}))[1]
                adapted = renderer(target, body(target))
                variant = variants[id(target)] = target, _bind_native(
                    window.native, adapted, **(declared | {'state_id': options.get('state_id') or name}))
            run = variant[1]
        with ExitStack() as stack:
            if props:
                stack.enter_context(style(**props))
            installed = hooks(children)
            if installed:
                stack.enter_context(installed)
            active.append((levels, node, children, block_count(levels, node)))
            try:
                return run(value, *more, **kwargs)
            finally:
                active.pop()
    return draw


def block_count(levels, node):
    return len(blocks(levels, node))


def context(levels, node):
    pushed = blocks(levels, node)
    start = 0
    rows = ()
    if active and active[-1][1] == node and (active[-1][0] is levels or not node):
        _, _, rows, start = active[-1]
    elif levels and levels.tables and node:
        rows = levels.tables.children.get(node, ())
    for row in reversed(pushed[start:]):
        if 'table' in row:
            return row['table']
    return rows


def ancestry(value, key, leaf):
    path = getattr(key, 'parts', key)
    if not isinstance(path, tuple) or not path:
        return (), key
    chain = []
    for step in path:
        adapter = keyed(type(value))
        if adapter is None:
            return (), None
        try:
            value = adapter.get(value, step)
        except (LookupError, AttributeError, TypeError):
            return (), None
        chain.append((value, step))
    if value is not leaf:
        return (), None
    return chain[:-1], path[-1]


class Tables:
    def __init__(self, levels):
        self.levels = levels
        self.children = {}
        self.styles = {}
        self.watches = {}
        self.used = {}

    def applies(self, parent, function):
        from .relative_style import STYLES, _renderer_name
        return bool(self.used.get(parent) or context(self.levels, parent)
                    or (STYLES.get(_renderer_name(function)) or {}).get('inside') is not None)

    def open(self, node, rule, parent):
        rows = table(rule, parent)
        if node and callable(rule):
            self.watches.setdefault(node, []).append((rule, parent, rows))
        return rows

    def refresh(self):
        for node, watches in list(self.watches.items()):
            if any(table(rule, parent) != old for rule, parent, old in watches):
                self.levels.owner.graph.invalidate_node(node)

    def lookup(self, parent, fn, value, name, key):
        rows = context(self.levels, parent)
        props = {}
        if rows and parent:
            source = self.levels.owner.invocations[parent][0]
            chain, key = ancestry(source, key, value)
            for item, step in chain:
                virtual = select(rows, None, item, step)
                props.update((k, v) for k, v in virtual.items() if k not in ('view', 'base', 'effect', 'inside'))
                rows = advance(rows, None, item, step)
                if 'inside' in virtual:
                    rows = self.open(parent, virtual['inside'], rows)
        name = name if name is not None else key
        props.update(select(rows, fn, value, name))
        target = body(props.get('view', fn))
        rows = advance(rows, target, value, name)
        from .relative_style import STYLES, _renderer_name
        own = STYLES.get(_renderer_name(target), {}) if isinstance(target, FunctionType) else {}
        rule = props.pop('inside', own.get('inside'))
        if rule is not None:
            rows = self.open(parent, rule, rows)
        return props, rows

    def remember(self, node, parent, props, rows):
        if props or rows:
            self.used.setdefault(parent, set()).add(node)
        elif parent in self.used:
            self.used[parent].discard(node)
            if not self.used[parent]:
                del self.used[parent]
        changed = self.styles.get(node, {}) != props or self.children.get(node, ()) != rows
        if props:
            self.styles[node] = props
        else:
            self.styles.pop(node, None)
        if rows:
            self.children[node] = rows
        else:
            self.children.pop(node, None)
        return changed

    def retire(self, node):
        self.used.pop(node, None)
        for users in self.used.values():
            users.discard(node)
        self.styles.pop(node, None)
        self.children.pop(node, None)
        self.watches.pop(node, None)
