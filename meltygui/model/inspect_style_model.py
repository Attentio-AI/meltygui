"""Style blocks contribute their own inputs while their caller is still drawing."""
from types import FunctionType
from weakref import WeakValueDictionary, ref

from meltygui.core.styling import effect as effects
from meltygui.model.inspect_literal_model import original
from meltygui.model.inspect_state_model import _group
from meltygui.model.origin_model import Pack, Site, _Opaque, _StyleCall, recorded
from meltygui.model.source_binding_model import (
    _SCALARS,
    Bindings,
    _ClassRef,
    _ItemRef,
    _Literal,
    _literal_text,
    _runtime,
    _sites,
    _Tuple,
)
from meltygui.model.source_expression_model import _Observed
from meltygui.model.source_file_model import opened
from meltygui.model.source_model import Source
from meltygui.model.tree_model import spell

_anchors = WeakValueDictionary()


def observe(inspections):
    sites = {(rule.__code__.co_filename, rule.__code__.co_firstlineno)
             for inspection in inspections for layer in inspection.drawing.layers for rule in layer.rules
             if type(rule) is FunctionType}
    if sites or any(inspection.drawing.layers for inspection in inspections):
        from meltygui.model.inspect_fill_model import Calls
        return Calls(tuple(inspections), sites)


def constructed(block, frame):
    trace = recorded(frame)
    if trace and trace.stack and isinstance(trace.stack[-1], _StyleCall):
        trace.recording.declarations[block] = trace.stack[-1]


class _Decoration(_ItemRef):
    """An option read from a retained style declaration."""
    kind = 'source'

    def __init__(self, block, key, definition):
        super().__init__(block.values, (key,), block.values)
        self.block, self.definition = block, definition

    def put(self, value):
        from meltygui.core.styling import relative_style as styles
        super().put(value)
        self.block.read = None if self.block.live else styles.read(self.block.values)
        styles.EDITS[0] += 1
        for surface in tuple(styles.SURFACES):
            if surface.owner and surface.owner.request_frame:
                surface.owner.request_frame()


def _declarations(trace, origins):
    """The declaration that won each slot, independent of layer reuse."""
    from meltygui.core.styling import relative_style as styles
    from meltygui.model.derivatives_model import _Scope

    declarations = trace.recording.declarations
    context = styles.NOW[0]
    for frame, view in origins.views.items():
        if not view.host.retained:
            continue
        scope = view.host.cache().captures.get(view.host.node)
        own = styles.DECORATED.get(getattr(scope, 'name', None))
        if own is not None and getattr(scope, 'context', None):
            index = len(scope.context.layers) - 1
            if index < len(context.layers) and context.layers[index] is own.read:
                yield index, own, _Scope(frame, origins.views), None
    while context:
        if context.rows:
            for row in context.rows:
                block = row.style
                for _, enclosing, _ in reversed(trace.recording.styles):
                    table = enclosing.values.get('inside')
                    if enclosing.opened and type(table) is dict and row.key in table:
                        block = table[row.key]
                        break
                yield len(context.layers) - 1, block, None, declarations.get(block)
        context = context.parent


def entered(block, frame):
    trace = recorded(frame)
    if trace is None:
        return
    # BEFORE_WITH keeps the context manager beneath its __enter__ result.
    top = trace.stack[-1] if trace.stack else None
    call = top.possible[0] if isinstance(top, _Opaque) and top.possible else None
    trace.recording.styles.append((trace, block, call if isinstance(call, _StyleCall) else None))


def _insertion(call, bare):
    """Follow the opening parenthesis, or the end of a bare effect name, across our edits."""
    if call.code.co_filename.startswith('<') or call.positions.col_offset is None:
        return None
    file = opened(call.code.co_filename)
    file.ready()
    if not file.loaded or file.fixed:
        return None
    sites = _sites(file)
    key = id(call.code), call.positions, sites, sites.external, bare
    anchor = _anchors.get(key)
    if anchor is not None:
        return anchor
    pos = call.positions
    rows = file.native.texts(pos.lineno - 1, pos.end_lineno - pos.lineno + 1)
    if len(rows) != pos.end_lineno - pos.lineno + 1 or pos.end_col_offset > len(rows[-1].encode()):
        return None
    start = file.native.start(pos.lineno - 1) + len(rows[0].encode()[:pos.col_offset].decode())
    end = file.native.start(pos.end_lineno - 1) + len(rows[-1].encode()[:pos.end_col_offset].decode())
    prefix = 'def f():\n    '
    text = prefix + file.native.slice(start, end)
    raw = text.encode()
    calls = Source._layout(text, partial=True)[2]
    if not calls:
        return None
    low, paren, high, _, args, _ = calls[0]
    if low != len(prefix) or high != len(raw) or [name for name, *_ in args] != list(call.keywords):
        return None
    if bare:
        for name, a, b in args:
            if name == 'effect' and all(part.isidentifier() for part in raw[a:b].decode().split('.')):
                paren = b - 1
                break
        else:
            return None
    at = start + len(raw[:paren].decode()) - len(prefix)
    _anchors[key] = anchor = sites.bind(at, at + 1, 'bare' if bare else '(')
    return anchor


class _Keyword(_ItemRef):
    """A direct style or effect keyword. An omitted one is inserted only on its first edit."""
    kind = 'source'

    def __init__(self, call, key, value, definition, anchor):
        self.key, self.original, self.definition = key, value, definition
        self.anchor, self.offset = anchor, call.offset
        base = original(call.code)
        identity = id(base)
        self.code = ref(base, lambda _, edits=effects._edits: edits.pop(identity, None))
        self.sites = anchor.sites if anchor else _first(definition).sites
        self.revision = self.sites.external

    def current(self):
        return self.sites.external == self.revision and self.code() is not None

    @property
    def value(self):
        return self.definition.value if self.definition else self.original

    def write(self, value):
        if not self.current():
            raise ValueError('The style call changed. Inspect it again.')
        if self.definition is None:
            at = self.anchor.high
            bare = self.anchor.value == 'bare'
            name = self.key[1] if bare else self.key
            native = self.sites.file.native
            add_call = bare and native.slice(at, at + 1) != '('
            if bare and not add_call:
                at += 1
            prefix = ('(' if add_call else '') + name + '='
            suffix = ')' if add_call else '' if native.slice(at, at + 1) == ')' else ', '
            token = spell(value)
            text = prefix + token + suffix
            inserted = _Literal(self.sites, at, at, None)
            self.sites.apply([(at, at, len(text), inserted, None, 0)], text)
            start = at + len(prefix)
            if type(value) is tuple:
                parts = []
                start += 1
                for part in value:
                    end = start + len(spell(part))
                    parts.append(self.sites.bind(start, end, _literal_text(spell(part))))
                    start = end + 2
                self.definition = _Tuple(parts)
            else:
                self.definition = self.sites.bind(start, start + len(token), _literal_text(token))
        self.original = self.definition.value
        edits = effects._edits.setdefault(id(self.code()), {}).setdefault(self.offset, {})
        edits[self.key] = self


def _first(field):
    return field.parts[0] if isinstance(field, _Tuple) else field


def _keyword(call, key, value, anchor, origins):
    if call is None:
        return _Observed(value)
    if anchor is not None and anchor.value == 'bare':
        key = ('effect', key)
    previous = effects._edits.get(id(original(call.code)), {}).get(call.offset, {}).get(key)
    if previous is not None and previous.current():
        return _runtime(previous, previous.original)
    if key in call.keywords:
        origin = call.keywords[key]
        field = origins.bind(origin)
        if field is None:
            return _Observed(value)
        if type(origin) not in (Site, Pack) or origin.name is not None or not isinstance(value, (*_SCALARS, tuple)):
            return field
        if not isinstance(field, _Literal) and not (
                isinstance(field, _Tuple) and field.parts and all(isinstance(part, _Literal) for part in field.parts)):
            return field
        if _first(field).preview:
            return field
        value = field.value
    elif anchor is None:
        return _Observed(value)
    else:
        field = None
    item = _Keyword(call, key, value, field, anchor)
    origins.revisions[item.sites] = item.revision
    return _runtime(item, value)


def _effect(effect, call, origins, bare):
    try:
        anchor = _insertion(call, bare) if call else None
    except (LookupError, ValueError, TypeError):
        anchor = None  # The live values can still be inspected without a matching call in Source.
    if bare and anchor is None:
        call = None
    fields = {}
    for key, value in effect.values.items():
        if callable(value):
            fields[key] = _Observed(value)
        else:
            fields[key] = _keyword(call, key, value[0] if len(value) == 1 else value, anchor, origins)
    if effect.reach is not None:
        fields['reach'] = _keyword(call, 'reach', effect.reach, anchor, origins)
    return fields


def _block(block, call, origins, namespace):
    fields = {}
    values = {**(block.raw[0] if block.raw else {}), **block.values}
    for key, value in values.items():
        if key == 'effect':
            items = value if isinstance(value, (list, tuple)) else (value,)
            arg = call.keywords.get(key) if call else None
            if isinstance(arg, Pack):
                args = arg.parts
            else:
                args = (arg,) if type(value) is effects.Effect else getattr(arg, 'possible', ())
            for i, item in enumerate(items):
                if type(item) is effects.Effect:
                    site = args[i] if i < len(args) else None
                    bare = type(value) is effects.Effect and type(getattr(site, 'value', None)) is effects.Effect
                    target = call if bare else site if isinstance(site, _StyleCall) else None
                    _group(fields, 'effect' if not i else f'effect {i+1}', _effect(item, target, origins, bare))
        elif key not in block.values and (type(value) in _SCALARS or type(value) is tuple):
            cls = block.source
            try:
                fields[key] = _runtime(_ClassRef(cls, (key,), cls, namespace), value)
            except (LookupError, TypeError, ValueError):
                fields[key] = _Observed(value)
        else:
            fields[key] = _keyword(call, key, value, None, origins)
    return fields


def bind_styles(result, trace, origins, dependencies):
    """Keep all the view's blocks for a background pick, only enclosing blocks for a drawing."""
    offsets = {}
    if trace.recording.paint:
        from meltygui.core.styling.relative_style import NOW
        for index, block, scope, call in _declarations(trace, origins):
            layer = NOW[0].layers[index]
            entries = _block(block, call, origins, trace.frame.f_globals)
            for key in trace.recording.paint.keys() & entries.keys():
                field = entries[key]
                if scope and key in block.values:
                    value = block.values[key]
                    source = scope.decoration(key, value, ('style',))
                    if source is not None:
                        field = _runtime(_Decoration(block, key, source), value)
                        sites = _first(source).sites
                        origins.revisions[sites] = sites.external
                offsets[index, layer.id, key] = field
    count = 0
    for owner, block, call in trace.recording.styles:
        if not block.opened and (trace.recording.site is not None or owner is not trace):
            continue
        entries = _block(block, call, origins, owner.frame.f_globals)
        if block.opened:
            before, layer = block.opened[-1]
            for key, field in entries.items():
                offsets[len(before.layers), layer.id, key] = field
        if not entries:
            continue
        count += 1
        branch = _group(result._fields, 'style' if count == 1 else f'style {count}', entries)
        origins.styles.append((owner.frame, block, branch))
        pending = [branch]
        while pending:
            group = pending.pop()
            object.__setattr__(group, '_host', result._host)
            object.__setattr__(group, '_revisions', origins.revisions)
            for name, field in group._fields.items():
                if isinstance(field, _Observed) and isinstance(field.value, Bindings):
                    pending.append(field.value)
                else:
                    dependencies.follow(field, name)
    if trace.recording.paint:
        from meltygui.model.inspect_fill_model import bind_paint
        bind_paint(result, trace.recording, origins, dependencies, offsets)
