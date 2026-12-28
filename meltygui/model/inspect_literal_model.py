"""Preview a literal at the exact load Inspect followed. Only constant operands may change."""
import dis
import sys
from copy import copy
from io import StringIO
from tokenize import COMMENT, NEWLINE, NL, NUMBER, TokenError, generate_tokens
from weakref import WeakKeyDictionary, WeakSet, ref

from meltygui.core.runtime import dispatch

# Code objects compare equal across files. Keep each copy's instruction layout by identity.
_versions = {}
inspections = WeakSet()
_factories = WeakKeyDictionary()


def original(code):
    version = _versions.get(id(code))
    return version.base if version else code


def layout(code):
    return _versions.get(id(code))


def enclosing(function, factories, views):
    """Follow the actual code loads back through helpers, up to the creating view."""
    while '<locals>' in (code := dispatch.code(function)).co_qualname:
        parent = factories.get(id(code))
        if parent is None:
            parent = next((v.func for v in views if any(c is code for c in dispatch.code(v.func).co_consts)), None)
        if parent is None:
            break
        _factories.setdefault(function, WeakSet()).add(parent)
        function = parent


def attach(field, function, code, offset, indices=()):
    from meltygui.model.source_binding_model import _Tuple

    if function is None or offset is None or dispatch.code(function) is not code:
        return
    if isinstance(field, _Tuple):
        for i, part in enumerate(field.parts):
            attach(part, function, code, offset, (*indices, i))
    else:
        # Several callbacks made by a factory can use the same defining literal.
        if field.preview is None:
            field.preview = WeakKeyDictionary()
        field.preview[function] = original(code), offset, indices


def lambda_span(code, file):
    # CPython 3.12 gives a constant lambda's RETURN_CONST no columns. Only bind an
    # unambiguous literal body. Site still verifies the actual tokens against the value.
    if file.tree.at() < 0:
        raise LookupError
    line = code.co_firstlineno - 1
    first = line
    while not (spans := file.statements(first, line)):
        if not first:
            raise LookupError
        first = max(0, first - (line - first + 1))
    first, last = spans[-1]
    text = file.native.span(first, last + 1)
    tokens = [t for t in generate_tokens(StringIO(text).readline) if t.type not in (COMMENT, NEWLINE, NL)]
    at, = (i for i, t in enumerate(tokens) if t.string == 'lambda' and t.start[0] + first == line + 1)
    while tokens[at].string != ':':
        at += 1
    start = end = tokens[at + 1]
    if start.string == '(':
        while end.string != ')':
            at += 1
            end = tokens[at + 1]
    elif start.string in ('+', '-'):
        end = tokens[at + 2]
    elif start.type != NUMBER:
        raise ValueError
    return ((first + start.start[0], len(start.line[:start.start[1]].encode())),
            (first + end.end[0], len(end.line[:end.end[1]].encode())))


class _Version:
    """Share decoding and the Source anchors across drag samples, never retain the previous copy."""

    def __init__(self, code):
        self.base = code
        self.slots = {}
        self.held = {}
        self.plans = {}
        self.loads = {}
        self.shared = {0}  # A function's docstring can occupy slot zero.
        used = set()
        self.instructions = tuple(dis.get_instructions(code))
        for inst in self.instructions:
            if inst.opcode in dis.hasconst:
                if inst.arg in used:
                    self.shared.add(inst.arg)
                used.add(inst.arg)
                if inst.opname in ('LOAD_CONST', 'RETURN_CONST'):
                    self.loads[inst.offset] = inst

    def keep(self, line, sites):
        # A wider token moves even later calls that have never opened Inspect.
        key = line, sites.external
        if key in self.held:
            return
        from meltygui.model.derivatives_model import _Origins
        from meltygui.model.origin_model import Site
        from meltygui.model.source_binding_model import _SCALARS

        held = self.held[key] = []
        origins = _Origins({})

        def hold(pos, value, indices=()):
            if type(value) is tuple:
                for i, part in enumerate(value):
                    hold(pos, part, (*indices, i))
            elif type(value) in _SCALARS:
                try:
                    held.append(origins.site(Site(self.base, pos, value, indices)))
                except (LookupError, TypeError, ValueError, TokenError, IndentationError):
                    pass  # Constant folding can leave no matching literal.

        for inst in self.loads.values():
            p = inst.positions
            if p.lineno == line and p.col_offset is not None:
                hold(p, inst.argval)

    def replace(self, code, edits):
        from meltygui.model.source_binding_model import _replace

        constants = list(code.co_consts)
        data = bytearray(code.co_code)
        slots = self.slots.copy()
        changed = False
        for field, (value, offset, indices) in edits.items():
            inst = self.loads.get(offset)
            if inst is None:
                continue
            index = slots.get(offset, inst.arg)
            if index in self.shared and (len(constants) >= 256 or data[offset] != inst.opcode):
                continue
            old = constants[index]
            for i in indices:
                old = old[i]
            if type(old) is not type(field._value) or old != field._value:
                raise ValueError('The running literal changed. Inspect it again.')
            if index in self.shared:
                # Never grow an instruction, move a jump or alter a cache or exception range.
                constants.append(constants[index])
                slots[offset] = index = len(constants) - 1
                data[offset + 1] = index
            self.keep(inst.positions.lineno, field.sites)
            constants[index] = _replace(constants[index], indices, value)
            changed = True
        if not changed:
            return None
        updated = code.replace(co_code=bytes(data), co_consts=tuple(constants))
        return self.revised(updated, slots)

    def revised(self, updated, slots):
        current = copy(self)
        current.slots, current.plans = slots, {}
        identity = id(updated)
        current.code = ref(updated, lambda _: _versions.pop(identity, None))
        return updated, current


def prepare(plans):
    """Group all changed channels and solver inputs into one replacement per function."""
    if sys.implementation.name != 'cpython' or not (3, 11) <= sys.version_info[:2] <= (3, 13):
        return ()
    grouped = {}
    for _, (edits, _) in plans:
        for _, _, _, field, value, _ in edits:
            if field.preview is None:
                continue
            for function, (base, offset, indices) in field.preview.items():
                code = dispatch.code(function)
                if original(code) is not base:
                    raise ValueError('The running function changed. Inspect it again.')
                _, owners, batch = grouped.setdefault(id(code), (code, set(), {}))
                owners.add(function)
                batch[field] = value, offset, indices
    result = []
    for code, owners, batch in grouped.values():
        version = layout(code) or _Version(code)
        replacement = version.replace(code, batch)
        if replacement:
            result.append((owners, code, *replacement))
    return result


def install(changes):
    """Update both live functions and the exact code constants used to recreate them."""
    if not changes:
        return
    from meltygui.core.styling.relative_style import literal_edited

    factories = {}
    for owners, previous, updated, version in changes:
        _versions[id(updated)] = version
        for function in owners:
            if dispatch.code(function) is previous:
                dispatch.recode(function, updated)
                literal_edited(function)
                for parent in _factories.get(function, ()):
                    factories.setdefault(parent, {})[id(previous)] = updated
        for inspection in inspections:
            inspection.replace(previous, updated)

    nested = []
    for parent, edits in factories.items():
        code = dispatch.code(parent)
        if any(id(c) in edits for c in code.co_consts):
            constants = tuple(edits.get(id(c), c) for c in code.co_consts)
            version = layout(code) or _Version(code)
            child = version.revised(code.replace(co_consts=constants), version.slots)
            nested.append(({parent}, code, *child))
    if nested:
        install(nested)
