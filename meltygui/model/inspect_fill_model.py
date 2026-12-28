"""Connect the actual calls made by the style engine to the picked drawing."""
from ctypes import c_float
from math import isclose
from tokenize import TokenError
from types import FunctionType

import meltygui_imgui as imgui

from meltygui import hdr_color
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.origin_model import Live, Pack, Recording, Vector
from meltygui.model.source_binding_model import (
    Bindings,
    _ItemRef,
    _Literal,
    _Member,
    _Tuple,
)
from meltygui.model.source_expression_model import Expression, _Observed

_INCOMPLETE = (ArithmeticError, AttributeError, LookupError, TypeError, ValueError, TokenError, IndentationError)


def _site(rule):
    code = dispatch.code(rule)
    return code.co_filename, code.co_firstlineno


def _uses(selected):
    """The same rule can style several retained views and desktop windows."""
    for surface in tuple(styles.SURFACES):
        if surface.kind is None or surface.owner is None:
            continue
        for node, scope in surface.owner.captures.items():
            if type(scope) is not surface.kind:
                continue
            layers = (*scope.context.layers, *scope.opened)
            if any(type(layer.background) is FunctionType and layer.background in selected for layer in layers):
                yield (surface, node), scope, layers


class Calls:
    """Observe only the picked rules, including cache checks made before the drawing."""

    def __init__(self, inspections, sites):
        self.inspections = {inspection.recording: inspection for inspection in inspections}
        self.sites = sites
        if not imgui.is_mouse_down(0):
            selected = {rule for view in inspections for _, rule in view.drawing.layers
                        if type(rule) is FunctionType}
            for _, _, layers in _uses(selected):
                self.sites.update(_site(rule) for layer in layers
                                  if type(rule := styles.entry(layer.background)) is FunctionType)
        self.answers = {}
        self.pending = {}
        for recording in self.inspections:
            recording.answers = self
        self.previous = imgui.core._observe_styles(self) if sites else None

    def close(self):
        if self.sites:
            imgui.core._observe_styles(self.previous)
        for recording in self.inspections:
            recording.answers = None
        for inspection, (field, picked, rules, bound, origins) in self.pending.items():
            if field.edited:
                continue
            try:
                colors = list(_neighbors(inspection, picked, rules, bound, origins, self.answers))
                inspection.pins = field.pins = _Pins(field, colors)
            except _INCOMPLETE:
                inspection.pins = None
        self.pending.clear()
        self.answers.clear()

    def collect(self, recording, field, picked, rules, bound, origins):
        inspection = self.inspections[recording]
        field.pins = inspection.pins
        field.dragging = imgui.is_mouse_down(0)
        if field.pins is None or not field.dragging:
            # A later drawing can share an input with this one. Finish after the frame.
            self.pending[inspection] = field, picked, rules, bound, origins

    def __call__(self, rule, arguments):
        if type(rule) is not FunctionType or _site(rule) not in self.sites:
            return rule(*arguments)
        given = tuple(Vector(arg, tuple(map(Live, arg))) if type(arg) is imgui.core.StyleValue
                      else Live(arg) for arg in arguments)
        answer, segment = Recording().capture(rule, arguments, given)
        if segment is not None:
            self.answers[rule, tuple(arg.value for arg in given)] = segment
        return answer


def _refs(part):
    if isinstance(part, _Observed):
        return ()
    if isinstance(part, Expression):
        return part._order
    return (part,)


def _convert(rgb, matrix):
    return tuple(hdr_color.linear_to_srgb(c) for c in matrix(tuple(map(hdr_color.srgb_to_linear, rgb))))


class _StyleColor(_Tuple):
    """Styles calculate in Rec. 2020. Melty color controls exchange extended sRGB."""
    def __init__(self, channels, layers):
        super().__init__(channels if _refs(channels[3]) else channels[:3])
        self.used = {ref for part in self.parts for ref in _refs(part)}
        self.pins = None
        self.dragging = self.edited = False
        self.literals = {ref for ref in self.used if isinstance(ref, _Literal)}
        # Edit only the innermost contributing layer.
        self.active = set()
        self.layer = {}
        for inputs in reversed(layers):
            self.active = self.used.intersection(ref for refs in inputs.values() for ref in refs)
            if self.active:
                self.layer = inputs
                break

    @property
    def value(self):
        r, g, b, *alpha = super().value
        return (*_convert((r, g, b), hdr_color.linear_bt2020_to_srgb), *alpha)

    def solve(self, target, optimizer):
        if self.dragging and self.pins and len(target) == len(self.pins.start):
            # Unedited channels stay aimed at the press color even when the last
            # fit had to move them. Feeding that movement back makes a drag drift.
            target = tuple(start if requested == current else requested for requested, current, start in
                           zip(target, self.value, self.pins.start, strict=True))
        r, g, b, *alpha = target
        goal = (*_convert((r, g, b), hdr_color.linear_srgb_to_bt2020), *alpha)
        self.edited = True
        active = {ref: ref for ref in self.active}
        selected = self if not active else _Tuple(_restrict(part, active) for part in self.parts)
        pins = self.pins.bind(self.active) if self.pins else ()
        values = _Tuple.solve(selected, goal, optimizer, pins=pins)
        # Keep the generated numbers legible at the precision of a native color.
        return {ref: float(f'{value:.7g}') if ref in self.literals else value for ref, value in values.items()
                if abs(ref.value - value) > 1e-13 * max(1., abs(ref.value))}


def _restrict(part, active):
    """Hold the other inputs at their current values while fitting this color."""
    refs = _refs(part)
    chosen = [item for item in refs if item in active]
    if not chosen:
        return _Observed(part.value)
    if not isinstance(part, Expression):
        return active[part]
    if len(chosen) == len(refs) and all(active[item] is item for item in chosen):
        return part
    fixed = {item: item.value for item in refs if item not in active}
    return Expression(lambda **trial: part._run({**fixed, **dict(zip(chosen, trial.values()))}),
                      **{str(i): active[item] for i, item in enumerate(chosen)})


def _slot(ref):
    """Rebind a drag by source owner, even when live references were rebuilt."""
    if isinstance(ref, _Member):
        return _slot(ref.entry), ref.indices
    if isinstance(ref, _ItemRef) and hasattr(ref, 'keys'):
        return id(ref.owner), ref.keys[-1]
    return ref


class _Pins:
    """Freeze the other results at the start of the gesture."""
    def __init__(self, field, colors):
        self.start = field.value
        self.slots = {ref: _slot(ref) for ref in field.active}
        # Other branches of this same rule may have their own existing literals.
        # Leave drawing inputs, other layers and other settings alone.
        self.extra = {ref for refs in field.layer.values() for ref in refs
                      if isinstance(ref, _Literal) and ref not in field.used}
        identity = {ref: ref for ref in field.active | self.extra}
        self.rows = [(_restrict(part, identity), part.value)
                     for color in colors for part in color.parts if not field.active.isdisjoint(_refs(part))]

    def bind(self, active):
        now = {_slot(ref): ref for ref in active}
        if not all(key in now for key in self.slots.values()):
            return ()
        mapping = {ref: now[key] for ref, key in self.slots.items()}
        if all(ref is current for ref, current in mapping.items()):
            return self.rows
        mapping.update((ref, ref) for ref in self.extra)
        return [(_restrict(part, mapping), target) for part, target in self.rows]


def _neighbors(inspection, picked, rules, bound, origins, answers):
    """Walk finished captures once, joining a child's ground to the actual parent fill."""
    picked_view = inspection.cache.levels, inspection.node
    snapshots, resolved = {}, {}
    if not bound:
        return
    for node, scope, layers in _uses(set(bound)):
        snapshot = scope._paint_levels()
        if not snapshot:
            continue
        snapshots[node] = snapshot
        for layer in layers:
            if layer.background is None:
                continue
            rule = styles.entry(layer.background)
            if callable(rule):
                if rule not in bound:
                    bound[rule] = _connect(rule, answers, origins, {}), {}
                rules[layer.id] = bound[rule][0]
            else:
                amount = _fixed(rule)
                rules[layer.id] = lambda parent, delta, own, depth, amount=amount: own.offset(amount)

    def resolve(node):
        if node in resolved:
            return resolved[node]
        seat, levels = snapshots[node]
        surface, index = node
        parent = surface, surface.owner.graph.parent(index)
        base = None
        if parent in snapshots:
            above = snapshots[parent][1]
            if 0 <= seat < len(above) and above[seat][1] == levels[0][1]:
                base = resolve(parent)[seat]
        trails = [base or _trail(levels[0][1], None, rules)]
        for on, level, fill in levels[1:]:
            try:
                trail = _trail(level, trails[on] if fill else None, rules)
            except _INCOMPLETE:
                # Unknown inputs on one branch must not disable the other pins.
                trail = _trail(level, None, rules)
            trails.append(trail)
        resolved[node] = trails
        return trails

    for node, (_, levels) in snapshots.items():
        for i, trail in enumerate(resolve(node)):
            if i and levels[i][2] and (node != picked_view or i != picked):
                yield trail.styled


def _fixed(value):
    return _Tuple(map(_Observed, value)) if isinstance(value, tuple) else _Observed(value)


class Tone(_Tuple):
    """Let the normal layer fold form a delta from two bound colors."""

    def __init__(self, parts, sample=None):
        super().__init__(parts)
        self.sample = sample

    def __sub__(self, other):
        # Native cache keys use the rounded values from the preceding layer.
        sample = tuple(c_float(a - b).value for a, b in zip(self.sample, other.sample, strict=True))
        return Tone((Expression(lambda own, under: own - under, own=a, under=b)
                     for a, b in zip(self.parts, other.parts, strict=True)), sample)

    def offset(self, amount):
        if isinstance(amount, _Tuple):
            parts = amount.parts
        else:
            parts = (amount,) * 3
        return Tone(Expression(lambda own, shift: own + shift, own=c, shift=parts[i]) if i < len(parts) else c
                    for i, c in enumerate(self.parts))


def _fixed_color(value):
    return Tone(map(_Observed, value), value)


def _key(field):
    return field.sample if isinstance(field, Tone) else field.value


def _connect(rule, answers, origins, inputs):
    names = styles.named(rule)

    def resolve(arguments, key):
        segment = answers[rule, key]
        call = origins.connect(segment, arguments)
        result = segment.result
        if isinstance(result, Pack):
            result = _Tuple(call.operand(part) if part is not None and part.value is not None else None
                            for part in result.parts)
        else:
            result = call.operand(result)
        for part, label in call.extra.items():
            entry = part.entry if isinstance(part, _Member) else part
            if part in arguments or (part,) in inputs.values():
                continue
            if isinstance(part, _Literal):
                label = '@' + label if not label.startswith('@') else label
                styles.uses_literal(rule, part)
            elif isinstance(entry, _ItemRef) and hasattr(entry, 'keys'):
                if label == '@':
                    label = str(entry.keys[-1])
            else:
                continue
            while label in inputs:
                label += '#'
            inputs[label] = (part,)
        return result

    def apply(parent, delta, own, depth):
        given = {'parent': parent, 'delta': delta, '_written': own, 'depth': _Observed(depth)}
        args = tuple(given[name] for name in names)
        key = tuple(map(_key, args))
        if (rule, key) in answers:
            answer = resolve(args, key)
            parts = answer.parts if isinstance(answer, _Tuple) else (answer,) * 3
            if len(parts) == 3:
                parts = (*parts, _Observed(1.))
        else:
            # The binding may have selected the per-component comparison path.
            parts = tuple(resolve(tuple(a.parts[i] if isinstance(a, Tone) else a for a in args),
                                  tuple(k[i] if isinstance(k, tuple) else k for k in key))
                          for i in range(3)) + (None,)
        return Tone(p if p is not None else incoming for p, incoming in zip(parts, own.parts, strict=True))
    return apply


def _inputs(inputs, label, field):
    refs = tuple(ref for part in (field.parts if isinstance(field, _Tuple) else (field,)) for ref in _refs(part))
    if refs:
        inputs[label] = refs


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
        result.sample = actual
        return result

    entries = [(i, (rules.get((index, i), rules.get(i)), color)) for index, (i, _, color) in enumerate(stages)]
    return styles.fold(entries, below, _fixed_color(written), ask)


def bind_paint(result, recording, origins, dependencies, offsets):
    """Expose the resolved color alongside the drawing's original arguments."""
    path, offset, picked = recording.paint
    observer = recording.answers
    answers = observer.answers if observer else {}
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
                rules[slot] = None
                continue
            rule = styles.entry(layer.background)
            inputs = {}
            if callable(rule):
                if rule not in bound:
                    bound[rule] = _connect(rule, answers or {}, origins, inputs), inputs
                rules[slot], inputs = bound[rule]
                block = offsets.get((index, layer.id))
                if isinstance(block, _Observed) and callable(block.value):
                    blocks.append((block, inputs))
            else:
                field = offsets.get((index, layer.id))
                if field is None or isinstance(field, _Observed):
                    field = _fixed(rule)
                _inputs(inputs, f'Background {index + 1}', field)
                rules[slot] = lambda parent, delta, own, depth, amount=field: own.offset(amount)
            layers.append(inputs)
        below = None
        for level in path:
            below = _trail(level, below, rules)
        color = below.styled
    except _INCOMPLETE:
        color = _fixed_color(path[-1][1])
        layers = []
    name = 'background'
    if offset is not None:
        color = color.offset(_fixed(offset))
        color = Tone((*color.parts[:3], _Observed(1.)))
        name = 'styled color'
    field = _StyleColor(color.parts, layers)
    if observer and field.active:
        observer.collect(recording, field, picked, rules, bound, origins)
    while name in result._fields:
        name = 'styled ' + name
    result._fields[name] = field
    dependencies.direct.add(field)
    dependencies.follow(field, name)
    # Expand a rule to the inputs which actually reached the fill. A tuple in the
    # definition is in style space, so expose its numbers individually here.
    for block, inputs in blocks:
        rows = {}
        for label, refs in inputs.items():
            if field.used.isdisjoint(refs):
                continue
            if len(refs) == 1:
                rows[label] = refs[0]
            else:
                for channel, part in zip('RGBA', refs):
                    rows[f'{channel}  {label}'] = part
        if rows:
            block.value = Bindings(rows)
            object.__setattr__(block.value, '_host', result._host)
            object.__setattr__(block.value, '_revisions', origins.revisions)
