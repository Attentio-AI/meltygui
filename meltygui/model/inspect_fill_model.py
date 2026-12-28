"""Connect a picked fill's native color trail to editable style operands."""
import dis
import operator
from collections import Counter
from io import StringIO
from math import isclose
from tokenize import COMMENT, NEWLINE, NL, NUMBER, TokenError, generate_tokens
from types import FunctionType
from weakref import WeakKeyDictionary, WeakSet, ref

from meltygui import hdr_color
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.origin_model import Live, Site, _attribute, _folded
from meltygui.model.source_binding_model import Bindings, _ItemRef, _runtime, _Tuple
from meltygui.model.source_expression_model import Expression, _extreme, _Observed
from meltygui.model.source_file_model import opened

_edited = WeakKeyDictionary()


class _RuleConstant(_ItemRef):
    """Write through Source and update the rule even in apps without file watching."""
    kind = 'source'

    def __init__(self, edit, definition):
        self.edit, self.definition = edit, definition
        first = definition.parts[0] if isinstance(definition, _Tuple) else definition
        self.sites, self.revision = first.sites, first.sites.external

    @property
    def value(self):
        return self.definition.value

    def write(self, value):
        self.edit.apply()


class _RuleEdit:
    """One live code revision per definition. Keep closures and function identities intact."""

    def __init__(self, rule):
        code = dispatch.code(rule)
        key = id(code)
        self.original = ref(code, lambda _, edits=styles._RULE_EDITS: edits.pop(key, None))
        self.functions = WeakSet([rule])
        self.fields = {}
        self.current = None

    def apply(self):
        old = self.current or self.original()
        values = list(old.co_consts)
        for index, field in self.fields.items():
            values[index] = field.value
        if tuple(values) == old.co_consts:
            return
        self.current = old.replace(co_consts=tuple(values))
        if self.original() is not None:
            styles._RULE_EDITS[id(self.original())] = self
        for rule in list(self.functions):
            if dispatch.code(rule) is old:
                self.preview(rule)
                styles.rule_edited(rule)

    def preview(self, rule):
        dispatch.recode(rule, self.current)
        self.functions.add(rule)
        _edited[rule] = self


def _position(code, inst):
    p = inst.positions
    if p.col_offset is None:
        raise LookupError
    if p.end_col_offset != p.col_offset or code.co_name != '<lambda>':
        return p
    # CPython 3.12 gives a constant lambda's RETURN_CONST no columns. Only bind an
    # unambiguous literal body. Site still verifies the actual tokens against the value.
    if code.co_filename.startswith('<'):
        raise LookupError
    file = opened(code.co_filename)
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
    return p._replace(lineno=first + start.start[0], end_lineno=first + end.end[0],
                      col_offset=len(start.line[:start.start[1]].encode()),
                      end_col_offset=len(end.line[:end.end[1]].encode()))


def _constant(edit, code, inst, origins):
    index, value = inst.arg, inst.argval
    field = edit.fields.get(index)
    if field is None:
        p = _position(code, inst)
        origin = _folded(code, p, value) if type(value) is tuple else Site(code, p, value)
        definition = origins.bind(origin)
        if definition is None:
            return _fixed(value)
        field = edit.fields[index] = _RuleConstant(edit, definition)
    field.sites.note()
    if field.sites.external != field.revision or field.sites.file.fixed:
        raise ValueError('The style definition changed')
    origins.revisions[field.sites] = field.revision
    return _runtime(field, value)


def _refs(part):
    if isinstance(part, _Observed):
        return ()
    if isinstance(part, Expression):
        return part._order
    return (part,)


def _convert(rgb, matrix):
    return tuple(hdr_color.linear_to_srgb(c) for c in matrix(tuple(map(hdr_color.srgb_to_linear, rgb))))


class _Background(_Tuple):
    """Styles calculate in Rec. 2020. Melty color controls exchange extended sRGB."""
    def __init__(self, channels, layers):
        super().__init__(channels if _refs(channels[3]) else channels[:3])
        used = {ref for part in self.parts for ref in _refs(part)}
        self.choices, self.through = {}, ''
        for inputs in layers:
            layer = {name: refs for name, refs in inputs.items() if used.intersection(refs)}
            if layer:
                self.choices.update(layer)
                # Start at the innermost editable style. A broader edit needs an explicit choice.
                self.through = next(iter(layer)) if len(layer) == 1 else ''
                if len(layer) > 1 and len(self.choices) > len(layer):
                    self.through = 'Current layer'
                    self.choices[self.through] = tuple(ref for refs in layer.values() for ref in refs)

    def options(self):
        choices = {'All inputs': 'all'}
        for name, refs in self.choices.items():
            if name.startswith('@'):
                kind = f'{refs[0].value:.5g}' if len(refs) == 1 else 'RGBA' if len(refs) == 4 else 'RGB'
                label = f'{kind}  {name}'
            else:
                label = name
            choices[label] = name
        return choices

    @property
    def value(self):
        r, g, b, *alpha = super().value
        return (*_convert((r, g, b), hdr_color.linear_bt2020_to_srgb), *alpha)

    def solve(self, target, optimizer):
        r, g, b, *alpha = target
        goal = (*_convert((r, g, b), hdr_color.linear_srgb_to_bt2020), *alpha)
        active = self.choices.get(self.through)
        if active is None:
            return super().solve(goal, optimizer)
        return _Tuple(_restrict(part, active) for part in self.parts).solve(goal, optimizer)


def _restrict(part, active):
    """Hold the other inputs at their current values while fitting this color."""
    refs = _refs(part)
    chosen = [item for item in refs if item in active]
    if not chosen:
        return _Observed(part.value)
    if len(chosen) == len(refs):
        return part
    fixed = {item: item.value for item in refs if item not in active}
    return Expression(lambda **trial: part._run({**fixed, **dict(zip(chosen, trial.values()))}),
                      **{str(i): item for i, item in enumerate(chosen)})


def _fixed(value):
    return _Tuple(map(_Observed, value)) if isinstance(value, tuple) else _Observed(value)


def _channels(value, alpha):
    if isinstance(value, _Tuple):
        return value.parts if len(value.parts) == 4 else (*value.parts, _Observed(alpha))
    return (value, value, value, _Observed(alpha))


class _Color(_Tuple):
    def __sub__(self, other):
        return _binary(operator.sub, self, other)


def _binary(fn, a, b):
    """Broadcast scalar and RGB arithmetic exactly as StyleValue does, preserving alpha."""
    if isinstance(a, _Color) or isinstance(b, _Color):
        color, other = (a, b) if isinstance(a, _Color) else (b, a)
        left, right = _channels(a, 0), _channels(b, 0)
        rgb = tuple(_binary(fn, x, y) for x, y in zip(left[:3], right[:3]))
        alpha = (_binary(fn, left[3], right[3]) if isinstance(other, _Tuple) and len(other.parts) == 4
                 else color.parts[3])
        return _Color((*rgb, alpha))
    if isinstance(a, _Observed) and isinstance(b, _Observed):
        return _Observed(fn(a.value, b.value))
    return Expression(lambda a, b: fn(a, b), a=a, b=b)


_OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv, '**': operator.pow}


def _inputs(inputs, label, field):
    refs = tuple(ref for part in (field.parts if isinstance(field, _Tuple) else (field,)) for ref in _refs(part))
    if refs:
        inputs[label] = refs


def _read(origin, origins, inputs):
    if type(origin.value) in (dict, type):
        return origin
    numbers = origin.value if type(origin.value) is tuple else (origin.value,)
    if not all(type(c) in (int, float) for c in numbers):
        raise ValueError
    field = origins.bind(origin)
    if field is None:
        return _fixed(origin.value)
    _inputs(inputs, origins.label(origin), field)
    return field


def _member(base, key, namespace, origins, inputs):
    if type(base.value) is dict and all(type(k) in (int, str) for k in base.value):
        value = base.value[key]
    elif type(base.value) is type:
        value = _attribute(base.value, key)
    else:
        raise ValueError
    origin = Live(value)
    origin.root, origin.keys, origin.owner = base, (key,), base.value
    origin.original, origin.namespace = value, namespace
    return _read(origin, origins, inputs)


def _rule(rule, origins, inputs):
    """Translate only pure arithmetic. Never call an arbitrary user function during a solve."""
    if type(rule) is not FunctionType:
        raise ValueError
    code = dispatch.code(rule)
    edit = _edited.get(rule)
    if edit is None or (edit.current or edit.original()) is not code:
        _edited[rule] = edit = _RuleEdit(rule)
    ops = tuple(dis.get_instructions(code))
    constants = {}
    closure = dict(zip(code.co_freevars, rule.__closure__ or ()))
    loads = [inst for inst in ops if inst.opname in ('LOAD_CONST', 'RETURN_CONST')]
    counts = Counter(inst.arg for inst in loads)
    for inst in loads:
        # Separate uses of a shared constant slot cannot be patched independently.
        value = inst.argval
        if counts[inst.arg] > 1 or type(value) not in (int, float, tuple):
            field = _fixed(value)
        else:
            field = _constant(edit, code, inst, origins)
        constants[inst.offset] = field
        p = inst.positions
        _inputs(inputs, f'@{p.lineno}:{p.col_offset + 1}', field)

    def apply(parent, delta, own, depth):
        values = {'parent': parent, 'delta': delta, '_written': own, 'depth': _Observed(depth)}
        stack, keywords = [], ()
        for inst in ops:
            op, arg = inst.opname, inst.argval
            if op in ('RESUME', 'COPY_FREE_VARS', 'NOP', 'PRECALL', 'PUSH_NULL'):
                continue
            if op in ('LOAD_FAST', 'LOAD_FAST_CHECK'):
                stack.append(values[arg])
            elif op == 'STORE_FAST':
                values[arg] = stack.pop()
            elif op in ('LOAD_CONST', 'RETURN_CONST'):
                stack.append(constants[inst.offset])
            elif op == 'RETURN_VALUE':
                break
            elif op == 'LOAD_GLOBAL' and arg in rule.__globals__:
                base = Live(rule.__globals__[arg])
                base.name, base.root = arg, Live(rule.__globals__)
                base.owner = base.namespace = rule.__globals__
                base.keys = (arg,)
                stack.append(_read(base, origins, inputs))
            elif op == 'LOAD_DEREF':
                base = Live(closure[arg].cell_contents)
                base.name = arg
                stack.append(_read(base, origins, inputs))
            elif op == 'LOAD_ATTR' and isinstance(stack[-1], Live):
                stack.append(_member(stack.pop(), arg, rule.__globals__, origins, inputs))
            elif op == 'LOAD_ATTR' and arg in ('r', 'g', 'b', 'a'):
                stack.append(stack.pop().parts['rgba'.index(arg)])
            elif op == 'BINARY_SUBSCR':
                index, base = stack.pop().value, stack.pop()
                stack.append(_member(base, index, None, origins, inputs) if isinstance(base, Live) else base.parts[index])
            elif op == 'UNARY_NEGATIVE':
                stack.append(_binary(operator.mul, stack.pop(), _Observed(-1.)))
            elif op == 'BINARY_OP':
                b, a = stack.pop(), stack.pop()
                stack.append(_binary(_OPS[inst.argrepr], a, b))
            elif op in ('BUILD_TUPLE', 'BUILD_LIST') and arg in (3, 4):
                stack[-arg:] = [_Tuple(stack[-arg:])]
            elif op == 'LOAD_GLOBAL' and arg in ('min', 'max') and arg not in rule.__globals__:
                stack.append(min if arg == 'min' else max)
            elif op == 'LOAD_ATTR' and arg == 'clip':
                stack.append('clip')
            elif op == 'KW_NAMES':
                keywords = code.co_consts[inst.arg]
            elif op == 'CALL' and arg in (1, 2):
                args = stack[-arg:]
                del stack[-arg:]
                fn = stack.pop()
                if fn == 'clip':
                    bounds = dict(zip(('low', 'high')[:arg - len(keywords)] + keywords, args))
                    result = stack.pop()
                    if 'low' in bounds:
                        result = _binary(_max, result, bounds['low'])
                    if 'high' in bounds:
                        result = _binary(_min, result, bounds['high'])
                elif fn in (min, max):
                    result = _binary(_min if fn is min else _max, *args)
                else:
                    raise ValueError
                keywords = ()
                stack.append(result)
            else:
                raise ValueError
        answer, = stack
        parts = _channels(answer, 1.)
        return _Color(old if isinstance(c, _Observed) and c.value is None else c
                      for c, old in zip(parts, own.parts, strict=True))

    return apply


def _min(a, b):
    return _extreme(min, a, b)


def _max(a, b):
    return _extreme(max, a, b)


def _fixed_color(value):
    return _Color(map(_Observed, value))


def _offset(field):
    return lambda parent, delta, own, depth: _binary(operator.add, own, field)


def _trail(level, below, rules):
    written, styled, stages = level
    if below is None:
        return styles.Trail(tuple(i for i, _, _ in stages), tuple(_fixed_color(c) for _, _, c in stages),
                            tuple(n for _, n, _ in stages), _fixed_color(written), _fixed_color(styled))

    def ask(stage, parent, delta, own, depth):
        apply, actual = stage
        if apply is None:
            return _fixed_color(actual)
        result = apply(parent, delta, own, depth)
        if not all(isclose(a, b, rel_tol=1e-5, abs_tol=1e-6) for a, b in zip(result.value, actual, strict=True)):
            raise ValueError('Style calculation differs from the drawn fill')
        return result

    entries = [(i, (rules.get((index, i)), color)) for index, (i, _, color) in enumerate(stages)]
    return styles.fold(entries, below, _fixed_color(written), ask)


def bind_fill(result, path, origins, dependencies, offsets):
    """Attach the resolved result separately from the drawing's original col argument."""
    context = styles.NOW[0]
    if not context.fills or not any(layer.background is not None for layer in context.layers):
        return
    layers, rules, bound, blocks = [], {}, {}, []
    try:
        position = 0
        for index, layer in enumerate(context.layers):
            if layer.background is None and not (layer.font_color is not None or layer.decoration is not None):
                continue
            slot = position, layer.id
            position += 1
            if layer.background is None:
                rules[slot] = _offset(_fixed(0.))
                continue
            rule = styles.entry(layer.background)
            inputs = {}
            if callable(rule):
                if rule not in bound:
                    bound[rule] = _rule(rule, origins, inputs), inputs
                rules[slot], inputs = bound[rule]
                block = offsets.get((index, layer.id))
                if isinstance(block, _Observed) and callable(block.value):
                    blocks.append((block, inputs))
            else:
                field = offsets.get((index, layer.id))
                if field is None or isinstance(field, _Observed):
                    field = _fixed(rule)
                _inputs(inputs, f'Background {index + 1}', field)
                rules[slot] = _offset(field)
            layers.append(inputs)
        below = None
        for level in path:
            below = _trail(level, below, rules)
        field = _Background(below.styled.parts, layers)
    except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError, TokenError, IndentationError):
        # A result is still known while Source loads or when the rule is opaque.
        field = _Background(_fixed_color(path[-1][1]).parts, [])
    name = 'background'
    while name in result._fields:
        name = 'styled ' + name
    result._fields[name] = field
    dependencies.follow(field, name)
    # Expand a rule to the inputs which actually reached the fill. A tuple in the
    # definition is in style space, so expose its numbers individually here.
    for block, inputs in blocks:
        rows = {}
        for label, refs in inputs.items():
            if label not in field.choices:
                continue
            if len(refs) == 1:
                rows[label] = refs[0]
            else:
                for i, part in enumerate(refs):
                    rows[f'{label}[{i}]'] = part
        if rows:
            block.value = Bindings(rows)
            object.__setattr__(block.value, '_host', result._host)
            object.__setattr__(block.value, '_revisions', origins.revisions)
