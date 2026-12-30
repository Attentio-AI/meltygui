"""A view of the existing bindings in execution and source order. Never keep a Python frame."""
from functools import lru_cache
from itertools import groupby
from os.path import basename

from meltygui.model.inspect_state_model import _SERVICES, _context
from meltygui.model.origin_model import MISSING, Pack
from meltygui.model.source_binding_model import Bindings, _Literal, _Tuple
from meltygui.model.source_expression_model import Expression, _Observed
from meltygui.model.source_file_model import opened
from meltygui.model.source_model import Rows


@lru_cache(maxsize=32)
def _guides(document, stamp):
    rows = Rows(document.native.lines, [], True, [])
    rows.land(document.native, [], 0, 0)
    return rows


class _Code:
    """Use the same scopes as the editor. A store instruction identifies the branch that ran."""

    def __init__(self, code):
        self.first = code.co_firstlineno - 1
        self.rows = self.document = None
        if not code.co_filename.startswith('<'):
            doc = opened(code.co_filename)
            doc.ready()
            if doc.loaded:
                self.document = doc
                doc.tree.at()
                if doc.version >= 0:
                    self.rows = _guides(doc, doc.stamp)

    def text(self, line):
        if self.document and line and 0 < line <= self.document.native.lines:
            return self.document.native.texts(line - 1, 1)[0].strip()
        return ''

    def path(self, line):
        if self.rows and line:
            for head, _, _, definition in self.rows.guides(line - 1, line - 1):
                if head > self.first and not definition:
                    label = self.text(head + 1).removesuffix(':')
                    if label.startswith('for ') and len(label) > 44 and ' in ' in label:
                        label = 'for … in ' + label.partition(' in ')[2]
                    yield head + 1, label


class Group(Bindings):
    """A collection with optional source captions and expandable values."""

    def __init__(self, source, caption=''):
        super().__init__({}, optimizer=source._optimizer)
        for attr in ('_host', '_revisions', '_dependencies'):
            object.__setattr__(self, attr, getattr(source, attr))
        self.__dict__.update(caption=caption, labels={}, details={}, expanded=set())
        if isinstance(source, Group):
            self.__dict__.update(index=source.index, catalog=source.catalog)
        else:
            self.__dict__.update(index={}, catalog=source._fields)

    def add(self, name, field, label=None):
        key, i = name, 1
        while key in self._fields:
            i += 1
            key = f'{name} #{i}'
        if isinstance(field, Group):
            field = _Observed(field)
        self._fields[key] = field
        if label or key != name:
            self.labels[key] = label or name
        return key

    def child(self, name, label=None, caption=''):
        key = name
        while key in self._fields:
            entry = self._fields[key]
            if isinstance(entry, _Observed) and isinstance(entry.value, Group):
                return entry.value
            key = 'view.' + key
        child = Group(self, caption)
        self.add(key, child, label or name)
        return child

    def calls(self, key, calls):
        details = self.detail(key) or Group(self)
        for label, caption, inputs in calls:
            call = Group(self, caption)
            for param, value in inputs.items():
                call.add(param, value)
            if call:
                details.add(label, call)
        self.details[key] = details or None
        return details

    def _inputs(self, key):
        field = self._fields[key]
        if isinstance(field, Expression):
            return self._choices(field, self.catalog)
        return {}

    def detail(self, key):
        """Open only the next step. The same calculation can occur along several paths."""
        child = self._detail(key)
        return child._project(self, Group.detail, key) if child is not None else None

    def _detail(self, key):
        if key in self.details:
            return self.details[key]
        field = self._fields[key]
        if isinstance(field, Expression):
            parts = field.inputs
        elif isinstance(field, _Tuple):
            parts = {}
            for channel in field.parts:
                inputs = channel.inputs.items() if isinstance(channel, Expression) else [('', channel)]
                for label, part in inputs:
                    name, whole, _ = self.index.get(id(part), (label, part, ''))
                    if name and whole is not field:
                        parts[name] = whole
        else:
            return None
        group = Group(self)
        for name, item in parts.items():
            if item is not None and item is not field:
                group.add(name, item)
        self.details[key] = group or None
        return self.details[key]

    def location(self, key):
        field = self._fields[key]
        if isinstance(field, _Tuple) and field.parts:
            field = field.parts[0]
        site = getattr(field, 'definition', None) or field
        if isinstance(site, _Literal) and site.low >= 0:
            file = site.sites.file
            if file.path:
                name = basename(file.path)
                location = f'{name}:{file.native.place(site.low)[0] + 1}'
                if self.caption.partition('   ')[0] != location:
                    return name if key.startswith('@') else location
        return ''

    def title(self, key, expanded):
        label = self.labels.get(key, key)
        if expanded:
            info = self.index.get(id(self._fields[key]))
            if info and info[2]:
                return info[2]
        return label


def _effects(style, branch, result):
    from meltygui import effects

    value = style.values.get('effect', (style.raw[0] if style.raw else {}).get('effect'))
    layers = value if isinstance(value, (list, tuple)) else (value,)
    names = {getattr(effects, name).body: name for name in effects.__all__}
    chain = iter(names.get(item.body, 'effect') for item in layers if hasattr(item, 'body'))
    for key, field in branch._fields.items():
        if key == 'effect' or key.startswith('effect '):
            result.child('effect').add(next(chain, key), field)
        elif key == 'radius' and isinstance(field, _Tuple):
            for corner, part in zip(('top left', 'top right', 'bottom right', 'bottom left'), field.parts):
                result.child(key).add(corner, part)
        else:
            result.add(key, field)


def _style(block, binding, root):
    name = f'with style({block.source.__name__})' if isinstance(block.source, type) else 'with style'
    group = Group(root)
    _effects(block, binding, group)
    return name, group


def _frame_title(frame, view):
    title = f'{basename(frame.f_code.co_filename)}:{frame.f_lineno}'
    if view and view.host.retained:
        cache = view.host.cache()
        value, options = cache.invocations.get(view.host.node, (None, {}))
        tag = options.get('key', options.get('name'))
        if type(tag) in (int, str) and tag and tag != frame.f_code.co_name:
            if type(value) is dict and type(value.get('id')) in (str, int):
                tag = f'{tag} {value["id"]}'
            title += f'   {tag}'
    return title


def _index(group, key, item, expression=''):
    if expression or id(item) not in group.index:
        group.index[id(item)] = key, item, expression
    if isinstance(item, _Tuple):
        for part in item.parts:
            group.index.setdefault(id(part), (key, item, ''))


def _frame(frame, current, entries, view, root, styles, members, origins):
    code = frame.f_code
    source = _Code(code)
    group = Group(root, _frame_title(frame, view))
    lines = current.lines if current else {}
    if view:
        binding = view.binding
        object.__setattr__(group, '_host', binding._host)
        for name, field in view.options.items():
            group.add(name, field)
        params = group.child('parameters')
        for name, label in view.labels.items():
            field = binding._fields[label]
            params.add(name, field)
            if label in binding._actions:
                params._actions[name] = binding._actions[label]
            if name in binding._types:
                params._types[name] = binding._types[name]
            if name not in lines and entries.get(name) is field:
                del entries[name]
        if not params:
            del group._fields['parameters']
    elif current:
        for name, origin in current.entry.items():
            if name in entries and name not in lines:
                group.child('parameters').add(name, entries.pop(name))
            elif origin is not None and origin.value is not MISSING:
                item = origins.fields.get(origins.key(origin))
                if item is None:
                    item = _context(origin.value) if name in _SERVICES else _Observed(origin.value)
                group.child('parameters').add(name, item)

    for name, branch in styles.get(frame, ()):
        group.add(name, branch)

    for name in sorted(entries, key=lambda key: lines.get(key) or 1 << 30):
        field = entries[name]
        line = lines.get(name)
        target = group
        for head, label in source.path(line):
            target = target.child(f'line {head}', label, f'line {head}')
        text = source.text(line)
        expression = text if text.startswith(name + ' ') and '=' in text else ''
        _index(group, name, field, expression)
        if line is None and (name, field) in members:
            base, keys = members[name, field]
            for part in (base, *keys[:-1]):
                target = target.child(str(part))
            name = str(keys[-1])
        target.add(name, field)
    if view:
        for name, field in binding._fields.items():
            if isinstance(field, _Observed) and isinstance(field.value, Bindings) and (
                    name.removeprefix('view.') in ('local', 'defaults', 'context') and name not in view.labels.values()):
                group.add(name, field)
    call = source.text(frame.f_lineno)
    if not group or (call and not lines and current and current.call):
        group.add('call', _Observed(call or code.co_name))
    return group


def stack(fields, trace, origins, arguments, locals_by_frame):
    root = Group(fields)
    recording = trace.recording
    styles = {}
    for frame, block, binding in origins.styles:
        styles.setdefault(frame, []).append(_style(block, binding, root))

    chain = {}
    current = trace
    while current is not None:
        chain[current.frame] = current
        current = current.caller
    frames = []
    frame = trace.frame
    while frame:
        if frame in chain or frame in origins.views or frame in locals_by_frame or frame in styles:
            frames.append(frame)
        frame = frame.f_back

    entries = locals_by_frame.setdefault(trace.frame, {})
    members = {}
    for name, field in origins.rows.items():
        if id(field) not in origins.members or name not in entries:
            continue
        base, keys = origins.members[id(field)]
        members[name, field] = base.name, keys
        for frame, scope in chain.items():
            if scope.names.get(base.name) is base or scope.entry.get(base.name) is base:
                locals_by_frame.setdefault(frame, {})[name] = entries.pop(name)
                break
    drawn = Group(root, _frame_title(trace.frame, None))
    names = {id(item): name for name, item in reversed(fields._fields.items())}
    packed = set()
    helpers = {}
    for origin, parameter in arguments:
        if origin is None or parameter in packed:
            continue
        field = origins.fields.get(origins.key(origin))
        if field is None and isinstance(origin, Pack) and 1 < len(origin.parts) <= 4:
            parts = [origins.fields.get(origins.key(part)) for part in origin.parts]
            if all(part is not None for part in parts):
                field = _Tuple(parts)
                packed.update(f'{parameter}[{i}]' for i in range(len(parts)))
        if field is not None:
            name = parameter if parameter == 'return' else names.get(id(field), parameter)
            if name.startswith('input.') and origin.name:
                name = origin.name
            if name.startswith('@') or name in drawn:
                name = parameter
            key = drawn.add(name, field)
            if recording.returned and (calls := list(origins.history(origin, recording.returned))):
                helpers[key] = calls
    for name, field in fields._fields.items():
        if name in origins.results:
            key = drawn.add(name, field)
            if origins.results[name] or styles:
                drawn.details[key] = Group(root)
                details = drawn.calls(key, origins.results[name])
                for blocks in styles.values():
                    for label, branch in blocks:
                        details.add(label, branch)
                drawn.details[key] = details
        elif name in trace.lines and name not in entries:
            entries[name] = field

    if drawn and recording.drawing:
        receiver = trace.call[1] if trace.call else None
        owner = getattr(getattr(receiver, 'root', None), 'name', None)
        name = recording.drawing
        root.add(name, drawn, f'{owner}.{name}' if owner else name)
    shown = set(drawn._fields.values())
    for view in origins.views.values():
        shown.update(view.binding._fields[label] for label in view.labels.values())
        shown.update(view.options.values())
    for values in locals_by_frame.values():
        shown.update(values.values())
    for _, invocations in groupby(frames, key=lambda f: id(f.f_code)):
        calls = list(invocations)
        name = calls[0].f_code.co_name
        parent = root if len(calls) == 1 else root.child(name, f'{name} ({len(calls)})')
        for i, frame in enumerate(calls):
            group = _frame(frame, chain.get(frame), locals_by_frame.get(frame, {}),
                           origins.views.get(frame), root, styles, members, origins)
            parent.add(name if parent is root else f'{name} {i + 1}', group)
            if frame is trace.frame:
                selected = group

    # Opening the emitting function reveals the active blocks, including a call with no locals.
    root.expanded.add(next(iter(root)))
    # Detail rows need the names of the completed stack, including tuple aliases.
    remaining = {name: item for name, item in fields._fields.items()
                 if item not in shown and not (isinstance(item, _Observed) and isinstance(item.value, Bindings))}
    for name, field in remaining.items():
        _index(root, name, field)
    for key, calls in helpers.items():
        drawn.calls(key, calls)
    if drawn and not recording.drawing:
        for name, item in drawn._fields.items():
            key = selected.add(name, item)
            if name in drawn.details:
                selected.details[key] = drawn.details[name]
    elif drawn:
        target = selected
        for head, label in _Code(trace.code).path(trace.frame.f_lineno):
            key = f'line {head}'
            target.expanded.add(key)
            target = target.child(key, label, key)
        if target is not selected:
            key = recording.drawing
            target.add(key, drawn, root.title(key, False))

    if remaining:
        selected.child('operands')._fields.update(remaining)
    object.__setattr__(fields, '_stack', root)
