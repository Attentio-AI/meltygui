"""Resolve Inspect rows against the call that is executing, including omitted inputs."""
import inspect
from types import FunctionType
from typing import get_args
from weakref import ref

from meltygui.core.input.event import Event
from meltygui.core.rendering._gui_native import NativeState, _active_views
from meltygui.core.rendering.gui_prototype import (
    ABSENT,
    FILLED,
    _window,
    parameter_edited,
    positional,
)
from meltygui.core.rendering.gui_size import Canvas
from meltygui.core.rendering.injected_state import parameter_annotations
from meltygui.core.rendering.keyed import ATTRS, Branch, keyed
from meltygui.core.runtime import dispatch
from meltygui.model.inspect_literal_model import original
from meltygui.model.source_binding_model import (
    _SCALARS,
    Bindings,
    Metadata,
    _Dependencies,
    _ItemRef,
    _runtime,
    _slot,
)
from meltygui.model.source_expression_model import _Observed

# _context lists Event and Canvas slots. Other service objects currently show a type summary.
_SERVICES = {'cache', 'event', 'view_events', 'draw_state', 'canvas', 'font_manager', 'style_manager'}
_LAYOUT = {'width', 'height', 'left', 'top', 'scroll_offset', 'content_offset'}
_CORE = _LAYOUT | {'unique', 'dlt_count', 'content_width', 'content_height', 'measured_width'}


class Selection:
    """One selected use across redraws. Its mapping and calculation belong to the current pass."""

    def __init__(self, sites):
        self.sites = sites
        self.held = {}
        self.clear()

    def clear(self):
        self.current = self.press = None
        self.held.clear()

    def bind(self, fields, press):
        annotate(fields)
        fields._dependencies.selection = self
        self.current = fields
        self.start = self.press is not press
        if self.start:
            self.press = press
            # Custom inspectors may write directly without asking which fields are editable.
            self.held = {(key, _slot(field)): field for key, field in fields._fields.items()} if press else {}

    def live(self, fields):
        return self.current is not None and fields._dependencies is self.current._dependencies

    def allows(self, fields, key, owner):
        """Keep the actual destination alive for the press, including lazy collection rows."""
        if not self.live(fields):
            return False
        if self.press is None:
            return True
        address = (id(owner), key[-1]) if isinstance(fields, _Children) else _slot(owner)
        if self.start:
            self.held[key, address] = owner
        return (key, address) in self.held

    def check(self):
        if self.current is None or not all(site.agrees() for site in self.sites):
            raise ValueError('The selected drawing changed')

    def resolve(self, held, key, through):
        """Rebind an old handle only if the same input still drives this result."""
        self.check()
        current = self.current
        if self.live(held):
            return held, through
        if key in current._fields:
            if through is None:
                if _slot(held._fields[key]) == _slot(current._fields[key]):
                    return current, None
            else:
                for label, item in held._inputs(key).items():
                    if item is through:
                        via = current._inputs(key).get(label)
                        if via is not None and _slot(via) == _slot(item):
                            return current, via
        raise ValueError('The selected input changed')


class _Owner:
    """Keep a state identity, never a frame or the cache's window tree."""

    def __init__(self, state, cache, node, retained):
        self.state, self.cache = state, ref(cache) if cache is not None else None
        self.node, self.retained = node, retained
        self.roots = {}
        self.links = {}

    def check(self):
        if self.cache is None:
            return None
        cache = self.cache()
        if (cache is None or cache.closed or (self.node and self.node not in cache.records)
                or (self.retained and cache.states.get(self.node) is not self.state)):
            raise ValueError('The inspected view has closed')
        for key, value in self.roots.items():
            if self.state._peek(key, ABSENT) is not value:
                raise ValueError('The inspected object has been replaced')
        return cache

    def wake(self, value=None):
        cache = self.check()
        if cache is None:
            return
        if value is not None and type(value) not in _SCALARS:
            cache.invalidate(value)
        if self.node:
            cache.invalidate_node(self.node)
        elif cache.request_frame:
            cache.request_frame()


class _Parameter(_ItemRef):
    """A declared input keeps its Source definition even while a local edit hides it."""
    kind = 'source'

    def __init__(self, function, name, source, option, view):
        self.owner = self.root = function
        self.code = original(dispatch.code(function))
        self.keys, self.definition, self.option = (name,), source, option
        self.original = source.value
        self.view = view is not None

    @property
    def value(self):
        if original(dispatch.code(self.owner)) is not self.code:
            raise ValueError('The inspected function changed')
        return self.definition.value

    def put(self, value):
        name, = self.keys
        if not self.option:
            dispatch.default(self.owner, name, (), value)
            dispatch.sync(self.owner)
        if self.view:
            parameter_edited(self.owner, name if self.option else None, value)


def parameter(function, name, source, option, view):
    entry = _Parameter(function, name, source, option, view)
    return _runtime(entry, entry.original)


class _Cell(_ItemRef):
    """Captured data belongs to this cell, including any other functions sharing it."""

    def __init__(self, function, name, cell):
        self.root, self.owner = function, cell
        self.keys, self.original = (name,), cell.cell_contents
        self.code = original(dispatch.code(function))

    @property
    def value(self):
        if original(dispatch.code(self.root)) is not self.code or self.owner.cell_contents is not self.original:
            raise ValueError('The captured value changed')
        return self.original

    def put(self, value):
        self.owner.cell_contents = value


def captured(function, name, value, items):
    code = dispatch.code(function)
    cell = function.__closure__[code.co_freevars.index(name)]
    if cell.cell_contents is not value:
        return None
    key = 'cell', id(cell)
    if key not in items:
        items[key] = _runtime(_Cell(function, name, cell), value)
    return items[key]


class _Slot(_ItemRef):
    """The local layer of one view parameter. A supplied argument can hide this layer."""
    kind = 'local'

    def __init__(self, host, name, fallback):
        self.host, self.name, self.fallback = host, name, fallback
        self.owner = self.root = host.state
        self.original = self.value

    @property
    def address(self):
        return id(self.owner), self.name

    @property
    def value(self):
        return self.owner._local(self.name, self.fallback)

    def write(self, value):
        self.host.check()
        setattr(self.owner, self.name, value)
        if self.name in self.host.roots:
            self.host.roots[self.name] = value
        self.original = value
        self.host.wake()

    def reset(self):
        self.host.check()
        if self.name in self.owner._overrides():
            self.owner._reset_local(self.name)
            self.host.wake()


class _Return(_ItemRef):
    """An opaque primary argument can still deliver a normal (changed, value) result."""
    kind = 'caller'

    def __init__(self, host, value):
        self.host, self.original = host, value

    @property
    def address(self):
        return id(self.host.state), _Return

    @property
    def value(self):
        return self.original

    def write(self, value):
        self.host.check()
        self.host.state._return_edit(value)
        self.original = value


def _field(entry):
    value = entry.original
    if type(value) is tuple and len(value) <= 4:
        try:
            return _runtime(entry, value)
        except ValueError:
            pass
    return entry


def _group(fields, name, entries):
    if not entries:
        return
    while name in fields:
        name = 'view.' + name
    nested = Bindings(entries)
    fields[name] = _Observed(nested)
    return nested


def link(host, state):
    """A state supplied by return_extras belongs to the producer, even after it returns."""
    if state in host.links:
        return host.links[state]
    cache = host.check()
    node = next((n for n, obj in cache.states.items() if obj is state), None) if cache else None
    if node is None:
        return None
    owner = _Owner(state, cache, node, True)
    supplied = set(cache.caller_keys[node])
    if cache.invocations[node][0] is not ABSENT:
        supplied.add(positional(cache.records[node][2])[1])
    fields, slots = {}, {}
    for name, value in state.as_dict().items():
        if name in supplied or name in _CORE or name in _SERVICES:
            fields[name] = _context(value)
        else:
            slots[name] = _Slot(owner, name, value)
            fields[name] = _field(slots[name])
    result = host.links[state] = Bindings(fields)
    object.__setattr__(result, '_host', owner)
    object.__setattr__(result, '_actions', slots)
    return result


def _context(value):
    if type(value) in (Event, Canvas):
        fields = {}
        for name in value.__slots__:
            data = getattr(value, name)
            fields[name] = _Observed(data if type(data) in _SCALARS or data is None else _Summary(type(data).__name__))
            fields[name].access = id(value), name
        return _Observed(Bindings(fields))
    if type(value) in _SCALARS or value is None:
        return _Observed(value)
    return _Observed(_Summary(type(value).__name__))


class _View:
    def __init__(self, function, state, args, kinds, primary, cache, parent):
        self.func, self.state, self.args = function, state, args
        self.kinds, self.primary = kinds, primary
        self.local, self.resolved, self.defaults = {}, {}, {}
        self.slots, self.parameters = {}, {}
        node = next((n for n in reversed(cache.stack) if cache.states.get(n) is state), None) if cache else None
        self.host = _Owner(state, cache, node or parent, node is not None)
        self.overrides = set(state._overrides())

    def slot(self, name, value):
        if name not in self.slots:
            self.slots[name] = _Slot(self.host, name, value)
            self.local[name] = _field(self.slots[name])
        return self.local[name]

    def resolve(self, name, value, source=None):
        if name in self.resolved:
            return self.resolved[name]
        kind = self.kinds.get(name, 'caller')
        if name in _SERVICES or name in ('unique', 'depth'):
            field = _context(value)
        elif kind in ('local', 'owned') or (kind != 'caller' and name in self.overrides):
            field = self.slot(name, value)
        elif source is not None:
            field = source
        elif kind == 'caller' and name == self.primary:
            field = _field(_Return(self.host, value))
        elif kind in ('default', 'option') and name not in _LAYOUT:
            field = self.slot(name, value)
        else:
            field = _Observed(value)
        self.resolved[name] = field
        return field

    def inventory(self, scope, fields, recorded=None):
        """Add the original parameters separately from locals that replaced them."""
        options = inspect.signature(self.func).parameters
        annotations = None
        context, actions, types = {}, {}, {}
        self.labels = {}
        for name, value in self.args.items():
            declared = name in options and options[name].kind is not inspect.Parameter.VAR_KEYWORD
            if name in _SERVICES:
                context[name] = _context(value)
                continue
            if not declared and name in FILLED:
                context[name] = _Observed(value)
                continue
            kind = self.kinds.get(name, 'caller')
            if declared:
                param = options[name]
                if param.default is not inspect.Parameter.empty:
                    default = scope.default(name, param.default)
                    if default is not None:
                        self.defaults[name] = default
                if value is None:
                    if annotations is None:
                        annotations = parameter_annotations(self.func)
                    annotation = annotations.get(name)
                    choices = get_args(annotation) or (annotation,)
                    types[name] = next((t for t in choices if t in (*_SCALARS, list, dict)), None)
                if ((kind in ('owned', 'local') or (kind == 'caller' and self.host.retained))
                        and type(value) not in (*_SCALARS, tuple, type(None))
                        and self.state._peek(name, ABSENT) is value):
                    self.host.roots[name] = value
            field = self.resolved.get(name)
            if field is None:
                supplied = None
                if recorded is not None:
                    supplied = recorded(name)
                if supplied is None:
                    supplied = scope.received(name, value)[0]
                field = self.resolve(name, value, supplied)
            label = name
            if name in fields and fields[name] is not field:
                label = f'input.{name}'
            fields[label] = field
            self.labels[name] = label
            if declared and (name not in FILLED or name in self.overrides):
                fallback = param.default if param.default is not inspect.Parameter.empty else value
                if kind != 'caller' or name in self.overrides or self.state._local(name, ABSENT) is not ABSENT:
                    self.slot(name, fallback)
                    self.slots[name].fallback = value if kind == 'option' else fallback
                    if kind != 'caller':
                        actions[label] = self.slots[name]
        # The renderer also reads retained options that the Python body omitted.
        self.options = {}
        if self.host.retained:
            cache, node = self.host.cache(), self.host.node
            supplied = cache.caller_keys[node]
            arguments = cache.invocations[node][1]
            for key in arguments.keys() - self.args.keys() - _CORE - _SERVICES:
                if key not in FILLED or key in ('name', 'key', 'min_height', 'max_height'):
                    continue
                value = self.state._peek(key, arguments[key])
                kind = 'caller' if key in supplied else 'option'
                self.kinds[key] = kind
                if key in self.overrides:
                    field = self.slot(key, value)
                else:
                    field = scope.received(key, value)[0] or _Observed(value)
                self.options[key] = field
                label = key if key not in fields else f'view.{key}'
                fields[label] = field
        for name, value in self.state.as_dict().items():
            if name in self.args or name in self.options or name in _SERVICES:
                continue
            if name in _CORE and name not in self.overrides:
                if context:
                    context.setdefault(name, _Observed(value))
                continue
            self.slot(name, value)
        return actions, types, context


def active(frame):
    """Pair native invocations with their Python bodies in stack order, even in recursion."""
    calls = _active_views()
    if not calls:
        return {}
    frames = []
    while frame is not None:
        frames.append(frame)
        frame = frame.f_back
    window = _window.get()
    cache = window.cache if window else None
    parent, views, at = 0, {}, len(frames)
    for function, state, args, kinds, primary, retained in calls:
        function = inspect.unwrap(function)
        if type(function) is not FunctionType:
            continue
        code = dispatch.code(function)
        index = next((i for i in range(at - 1, -1, -1) if frames[i].f_code is code), None)
        if index is None:
            continue
        if retained is not None:
            cache = retained
        view = _View(function, state, args, kinds, primary, cache, parent)
        views[frames[index]] = view
        parent, at = view.host.node, index
    return views


def finish(fields, views, scopes, origins=None):
    """Preserve short field names. Extra destinations and callers open on demand."""
    result = Bindings(fields)
    if not views:
        return result
    callers = {}
    for index, (frame, view) in enumerate(reversed(views.items())):
        scope = scopes(frame)
        target = {} if index else result._fields
        recorded = origins(frame) if origins else None
        actions, types, context = view.inventory(scope, target, recorded)
        # Keep parameter rows stable as values switch between None and a concrete type.
        first = {k: target[k] for k in view.args if k in target and k in actions}
        if first:
            ordered = {**first, **target}
            target.clear()
            target.update(ordered)
        local = _group(target, 'local', view.local)
        if local is not None:
            object.__setattr__(local, '_host', view.host)
            object.__setattr__(local, '_actions', {key: slot for key, slot in view.slots.items()
                                                  if key in view.overrides})
        if any(name in view.defaults and field is not view.defaults[name] for name, field in view.resolved.items()):
            defaults = _group(target, 'defaults', view.defaults)
            object.__setattr__(defaults, '_host', view.host)
        _group(target, 'context', context)
        view.binding = binding = Bindings(target) if index else result
        object.__setattr__(binding, '_actions', actions)
        object.__setattr__(binding, '_types', types)
        object.__setattr__(binding, '_host', view.host)
        if index:
            key = view.func.__name__
            while key in callers:
                key += '#'
            callers[key] = _Observed(binding)
    _group(result._fields, 'callers', callers)
    return result


def annotate(fields, dependencies=None):
    """Share the selection across groups. Do not expand the inspected objects."""
    if dependencies is None:
        if fields._dependencies is not None:
            return
        dependencies = _Dependencies(complete=False)
    if fields._dependencies is dependencies:
        return
    object.__setattr__(fields, '_dependencies', dependencies)
    for field in fields._fields.values():
        if isinstance(field, _Observed) and isinstance(field.value, Bindings):
            annotate(field.value, dependencies)
    if fields._host is not None:
        for linked in fields._host.links.values():
            annotate(linked, dependencies)


class _Summary:
    def __init__(self, text):
        self.text = text

    def __repr__(self):
        return self.text


def nested_metadata(binding, key, path, deps):
    """Resolve just the requested entries, including children of a collapsed object."""
    current = display(binding, key)
    for part in path[:-1]:
        current = display(current, part) if isinstance(current, Bindings) else current[part]
    key = path[-1]
    if isinstance(current, (Bindings, _Children)):
        return current._describe(key, deps)
    raise KeyError(key)


def display(binding, name):
    value = binding[name]
    if type(value) is NativeState and binding._host is not None:
        linked = link(binding._host, value)
        if linked is not None:
            if binding._dependencies is not None:
                annotate(linked, binding._dependencies)
            return linked
    return _present(value, binding, name, ())


def _present(value, parent, key, path):
    if type(value) in _SCALARS or value is None or isinstance(value, (Bindings, _Summary)):
        return value
    if id(value) in path:
        return _Summary(f'{type(value).__name__} (shared)')
    if callable(value) or isinstance(value, type):
        return _Summary(getattr(value, '__name__', type(value).__name__))
    if type(value) is tuple and 0 < len(value) <= 4 and all(type(item) in _SCALARS for item in value):
        return value
    access = keyed(type(value))
    if access is None and type(value).__getattribute__ is object.__getattribute__ and hasattr(value, '__dict__'):
        access = ATTRS
    if access is None:
        return _Summary(type(value).__name__)
    return _Children(value, access, parent, key, (*path, id(value)))


class _Children(Branch):
    """A lazy collection used only by the inspector. Keep the original value in Bindings."""

    def __init__(self, value, access, parent, key, path):
        super().__init__(value, access, parent, key)
        self.path = path
        self.row = (*parent.row, key) if isinstance(parent, _Children) else (key,)
        self._dependencies = parent._dependencies

    def metadata(self, key):
        return self._describe(key, self._dependencies)

    def _describe(self, key, deps):
        return deps.metadata((id(self.value), key), 'runtime') if deps else Metadata('runtime')

    def keys(self):
        return self.access.keys(self.value)

    def __len__(self):
        return self.access.count(self.value)

    def __getitem__(self, key):
        return _present(self.access.get(self.value, key), self, key, self.path)

    def raw(self):
        if isinstance(self.parent, Bindings):
            return self.parent[self.key]
        return self.parent.access.get(self.parent.raw(), self.key)

    def _editable(self, key, path=()):
        if not super()._editable(key, path):
            return False
        # Branch follows replacements up to the first in-place writer.
        selection = self._dependencies and self._dependencies.selection
        if not selection or self.access.put is None:
            return True
        return selection.allows(self, (*self.row, key), self.value)

    def __setitem__(self, key, value):
        if self._dependencies and (selection := self._dependencies.selection):
            selection.check()
            if not selection.live(self):
                raise ValueError('The selected drawing changed')
        if self.raw() is not self.value:
            raise ValueError('The inspected object has changed')
        if not self._editable(key):
            raise ValueError(f'{key!r} has no writable input')
        outer = self
        while not isinstance(outer.parent, Bindings):
            outer = outer.parent
        host = outer.parent._host
        if host:
            host.check()
        self._edit(self.value, key, value)
        if host and self.access.put is not None:
            host.wake(outer.value)


def usage_label(fields, key):
    if not isinstance(fields, (Bindings, _Children)) or fields._dependencies is None:
        return ''
    if isinstance(fields, Bindings):
        field = fields._fields[key]
        if isinstance(field, _Observed) and isinstance(field.value, Bindings):
            return ''
    usage = fields.metadata(key).usage
    return '' if usage == 'used' else usage.capitalize()


def presentation(fields):
    """The popup can also be given plain values or bindings without a recording."""
    return fields._stack if isinstance(fields, Bindings) and fields._stack is not None else fields
