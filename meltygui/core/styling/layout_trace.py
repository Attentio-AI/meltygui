"""Compile source-backed drawing helpers for a single-submission layout trace."""
import inspect
import linecache
from bisect import bisect_left
from dataclasses import dataclass
from functools import partial as _partial
from itertools import pairwise
from numbers import Real
from opcode import opmap
from pathlib import Path
from types import CodeType, FunctionType, ModuleType

# Geometric positional arguments, excluding identifiers, labels and colours.
_SINKS = {
    "dummy": (0, 2), "button": (1, 3), "invisible_button": (1, 3), "begin_child": (1, 3),
    "same_line": (0, 2), "set_cursor_pos": (0, 1), "set_cursor_screen_pos": (0, 1),
    "set_cursor_pos_x": (0, 1), "set_cursor_pos_y": (0, 1),
    "add_rect": (0, 4), "add_rect_filled": (0, 4), "push_clip_rect": (0, 4),
    "add_text": (0, 2), "add_image": (1, 3),
}
_COORDS = {"width", "height", "position", "spacing", "x", "y", "local_pos", "screen_pos",
           "pos_x", "pos_y", "upper_left_x", "upper_left_y", "lower_right_x", "lower_right_y", "a", "b"}


_MARKS = {"add_rect_filled": "fill", "add_image": "image", "add_text": "text"}
_FLOW = {
    "dummy": ("width", "height"), "invisible_button": ("width", "height"),
    "button": ("width", "height"), "begin_child": ("width", "height"),
    "same_line": ("position", "spacing"), "set_cursor_pos_x": ("x",), "set_cursor_pos_y": ("y",),
    "set_cursor_pos": ("position",), "set_cursor_screen_pos": ("position",),
}


@dataclass(eq=False, slots=True)
class _Delta:
    """A zero-valued input local to an expression and an item."""
    __name__: str
    contribution: bool = False


def _source(fn, *, partial=False, lines=None):
    """`lines`: the text the code was compiled from, from a caller that keeps it (input_trace.py)."""
    from meltygui.model.source_model import Source

    code = fn.__code__
    first = code.co_firstlineno
    last = max(end or 0 for _, end, _, _ in code.co_positions())
    if lines is None:
        linecache.checkcache(code.co_filename)
        lines = linecache.getlines(code.co_filename, fn.__globals__)[first-1:last]
    if not lines:
        raise OSError(f"No source for {fn.__qualname__}")
    text = "".join(lines)
    body, statements, calls, reads, safe = Source._layout(text, partial=partial)
    return text.encode(), body, statements, calls, reads, safe


class _Slice:
    """Follow reaching definitions and decisions backwards from geometric uses."""

    def __init__(self, text, statements, calls, reads, helpers, include_return):
        self.used = set()
        self.draws = False
        self.sites = {}
        self.updates = {}
        self.accumulators = set()
        self.elements = {}
        self.indices = set()
        carried = {}
        self.arguments = {}
        self.expanded = set()
        self.parameters = set()
        positions = [r[0] for r in reads]
        call_at = {call[0]: call for call in calls}
        roots, origins, definitions, literals, augmented = [], {}, {}, {}, {}
        blocks, exits = [], []
        index = 0
        for indent, start, end, kind, rhs, names, literal, scope, element in statements:
            while blocks and blocks[-1][0] >= indent:
                _, guard, before = blocks.pop()
                for name, values in before.items():
                    if definitions[name] != values:
                        definitions[name] = tuple(dict.fromkeys(values + definitions[name]))
            guards = [guard for _, guard, _ in blocks if guard]
            if element:
                a, b, items = element
                self.elements[a, b] = (names[0] if names else "sum", items)
            if kind == "return":
                exits.extend(guards)
                if include_return:
                    roots.extend([(start, end), *exits])
            for r in range(bisect_left(positions, start), bisect_left(positions, end)):
                lo, _, name, _, loop = reads[r]
                origins[lo] = () if name in loop else definitions.get(name, (None,))
            while index < len(calls) and calls[index][0] < end:
                lo, _, hi, path, args, loop = calls[index]
                index += 1
                name = path.rsplit(".", 1)[-1]
                if kind == "for" and path == "range":
                    self.indices.add(tuple(names))
                if lo in helpers:
                    child = helpers[lo]
                    if not child.draws:
                        continue
                    roots.extend(child.arguments(args))
                    self.used.add(lo)
                elif name in _SINKS:
                    first, stop = _SINKS[name]
                    if args and not first and text[args[0][1]:].startswith(b"*"):
                        stop = 1
                    for n, (kw, a, b) in enumerate(args):
                        if (kw in _COORDS if kw else first <= n < stop):
                            roots.append((a, b))
                            if text[a:a+1] != b"*":
                                label = kw or (_FLOW[name][n-first] if name in _FLOW else str(n))
                                self.arguments[a, b] = (name, label, loop)
                else:
                    continue
                self.draws = True
                roots.extend(guards)
                roots.extend(exits)
            if kind in ("if", "elif", "else", "for"):
                guard = (start, end) if kind in ("if", "elif") else None
                for name in names:
                    definitions[name] = ()
                blocks.append((indent, guard, definitions.copy()))
            elif names:
                span = rhs, end
                for name in names:
                    deps = (span, *guards)
                    if kind != "=":
                        previous = definitions.get(name)
                        if previous is None:
                            augmented[span] = start, name
                        else:
                            deps += previous
                    elif literal:
                        literals[span] = name
                    definitions[name] = deps
                if len(names) == 1 and not element:
                    self.updates[span] = (names[0], scope)
                    if scope and kind in ("+=", "-="):
                        self.accumulators.add(span)
                        carried.setdefault(names[0], []).append((span, scope))

        # A cursor accumulator can feed a draw earlier in the *next*
        # iteration. Include that back edge in the geometric slice.
        while roots:
            span = roots.pop()
            if span in self.expanded:
                continue
            self.expanded.add(span)
            start, end = span
            if span in literals:
                self.sites[span] = literals[span], 0, ()
            if span in augmented:
                at, name = augmented[span]
                self.sites[at, at] = name, 0, ()
                self.parameters.add(name)
            skip = start
            for r in range(bisect_left(positions, start), bisect_left(positions, end)):
                lo, hi, name, split, loop = reads[r]
                if lo < skip:
                    continue
                if lo in helpers:
                    self.used.add(lo)
                    _, _, skip, _, args, _ = call_at[lo]
                    roots.extend(helpers[lo].arguments(args))
                elif split:
                    self.sites[lo, hi] = name, split, loop
                elif "." not in name:
                    for update, scope in carried.get(name, ()):
                        if scope == loop and lo < update[0]:
                            roots.append(update)
                    for value in origins[lo]:
                        if value is None:
                            self.sites[lo, hi] = name, 0, loop
                            self.parameters.add(name)
                        else:
                            roots.append(value)


def _indexed_rows(text, reads, indices, parameters):
    """Resolve a range index only when it selects one unambiguous row argument."""
    owners = {index: set() for index in indices}
    for left, right in pairwise(reads):
        _, end, name, _, loop = left
        start, stop, index, _, _ = right
        if (loop == [index] and (index,) in owners and name in parameters
                and text[end:start].strip() == b"[" and text[stop:].lstrip().startswith(b"]")):
            owners[(index,)].add(name)
    return {key: (f"__layout_index({next(iter(sequences))}, {key[0]})",) if len(sequences) == 1 else ()
            for key, sequences in owners.items()}


def _index(sequence, i):
    # An extra lookup must never run an application-defined __getitem__.
    if type(sequence) in (tuple, list) and type(i) is int and -len(sequence) <= i < len(sequence):
        return sequence[i]
    return None


class _Edits:
    """Nested wrappers use the original byte offsets even for multiline expressions."""

    def __init__(self):
        self.parts = []

    def replace(self, start, end, value):
        self.parts.append((start, 2, 0, end, value.encode()))

    def wrap(self, start, end, prefix, suffix):
        self.parts.append((start, 1, -end, start, prefix.encode()))
        self.parts.append((end, 0, -start, end, suffix.encode()))

    def store(self, start, end):
        # The write boundary encloses any measurement of the whole expression.
        self.parts.append((start, 0, 0, start, b"__layout_store(("))
        self.parts.append((end, 1, 0, end, b"))"))

    def enter(self, text, start, names):
        # Preserve the original line when possible, including one-line loops.
        indent = text[text.rfind(b"\n", 0, start)+1:start]
        end = b"; " if indent.strip() else b"\n" + indent
        call = f"__layout_enter and __layout_enter({start}, ({', '.join(names)},))"
        self.parts.append((start, -1, 0, start, call.encode() + end))

    def compile(self, fn, text, body):
        # Bind live defaults and never re-evaluate annotations or decorators.
        params = [p.replace(default=p.empty, annotation=p.empty) for p in inspect.signature(fn).parameters.values()]
        header = f"def {fn.__name__}{inspect.Signature(params)}:"
        first = fn.__code__.co_firstlineno + text[:body].count(b"\n")
        chunks = [b"\n" * (first-1), header.encode()]
        pos = body
        for start, _, _, end, part in sorted(self.parts):
            if start < pos:
                raise ValueError("Overlapping layout expressions")
            chunks.extend((text[pos:start], part))
            pos = end
        chunks.append(text[pos:])
        module = compile(b"".join(chunks), fn.__code__.co_filename, "exec", dont_inherit=True)
        code, = (c for c in module.co_consts if isinstance(c, CodeType))
        return code


def _function(target):
    return target.__func__ if inspect.ismethod(target) else target


def _closure(fn):
    return dict(zip(fn.__code__.co_freevars, fn.__closure__ or (), strict=True))


def _resolve(fn, owner, path):
    """Resolve only plain references. Do not run properties to discover a call."""
    code = fn.__code__
    name, *attrs = path
    if name in code.co_varnames:
        if owner is None or name != code.co_varnames[0] or not attrs:
            return None
        value = owner
    elif name in code.co_freevars:
        value = _closure(fn)[name].cell_contents
    else:
        value = fn.__globals__.get(name)
    for attr in attrs:
        obj = value
        value = inspect.getattr_static(obj, attr, None)
        if isinstance(value, staticmethod):
            value = value.__func__
        elif isinstance(value, classmethod):
            value = value.__get__(None, obj if isinstance(obj, type) else type(obj))
        elif (inspect.isfunction(value) and not isinstance(obj, type)
              and inspect.getattr_static(type(obj), attr, None) is value):
            value = value.__get__(obj)
    return value


@dataclass
class _Body:
    fn: object
    owner: object
    original: CodeType
    code: CodeType
    placement: CodeType | None
    signature: inspect.Signature
    parameters: set
    draws: bool
    calls: dict

    def arguments(self, args):
        bound = self.signature.bind(*[(a, b) for kw, a, b in args if not kw],
                                    **{kw: (a, b) for kw, a, b in args if kw})
        return [value for name, value in bound.arguments.items() if name in self.parameters]


def _expressions(fn, text):
    """Python already supplies the extent of each arithmetic operation and chained call."""
    starts = [0, *(i+1 for i, c in enumerate(text) if c == 10)]
    first = fn.__code__.co_firstlineno
    ops = opmap["BINARY_OP"], opmap["CALL"]
    for code in (fn.__code__, *(c for c in fn.__code__.co_consts if isinstance(c, CodeType))):
        for op, (line, end, left, right) in zip(code.co_code[::2], code.co_positions()):
            if op in ops and left is not None and right is not None and first <= line <= end < first+len(starts):
                yield op, starts[line-first]+left, starts[end-first]+right


def _untraced(name, namespace):
    """Numeric globals a plain read or an uninstrumented callback can see."""
    pending = [name]
    seen = set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        value = namespace.get(key)
        if type(value) in (int, float):
            yield key
        elif type(value) is FunctionType and value.__globals__ is namespace:
            pending.extend(value.__code__.co_names)


class _Compiler:
    def __init__(self, draw, per_item, helpers, visual, automatic, *, folder=None, lines=None, constants=None):
        """Without `draw` there is no drawing root: every function compiled is a helper read for what
        it returns, beside `folder` (input_trace.py). `lines(fn)` gives the text a function was compiled
        from; `constants(fn, text, taken)` the spans of the numbers written in it that are inputs."""
        self.automatic = automatic
        self.visual = visual
        self.sources = []
        self.root = _function(draw) if draw is not None else None
        self.folder = folder or Path(self.root.__code__.co_filename).parent
        self.lines, self.constants = lines, constants
        self.per_item = per_item
        self.helpers = helpers
        self.bodies = {}
        self.external = set()

    def local(self, target):
        fn = _function(target)
        if not inspect.isfunction(fn) or fn.__name__ == "<lambda>" or hasattr(fn, "__wrapped__"):
            return False
        if self.helpers is not None:
            return fn in self.helpers or fn in self.per_item
        return fn in self.per_item or Path(fn.__code__.co_filename).parent == self.folder

    def compile(self, target):
        fn = _function(target)
        owner = target.__self__ if inspect.ismethod(target) else None
        key = fn, id(owner)
        if key in self.bodies:
            if self.bodies[key] is None:
                raise ValueError(f"Recursive layout helper {fn.__qualname__}")
            return self.bodies[key]
        self.bodies[key] = None
        text, body, statements, calls, reads, safe = _source(fn, lines=self.lines(fn) if self.lines else None)
        helpers = {}
        if self.automatic:
            from meltygui.core.styling.layout_style import _CALLS

            if not safe:
                raise TypeError("Not a plain drawing body")
        for start, _, _, path, args, _ in calls:
            child = _resolve(fn, owner, path.split("."))
            if self.local(child):
                if any(text[a:a+1] == b"*" for _, a, _ in args):
                    raise ValueError("Unpack arguments before tracing a helper")
                helpers[start] = self.compile(child)
            elif self.automatic and path.rsplit(".", 1)[-1] not in _CALLS:
                raise TypeError("Not a plain geometry call")
        graph = _Slice(text, statements, calls, reads, helpers, fn is not self.root)
        # Only the binary overload has a tape equivalent.
        for start, stop, _, name, args, _ in calls:
            if name in ("min", "max") and (len(args) != 2 or any(kw for kw, _, _ in args)):
                graph.sites.pop((start, stop), None)
        if self.automatic and "range" in fn.__code__.co_names:
            # Changing a loop bound changes the set of submitted items. Preserve
            # integer semantics when a geometric value is also an iteration count.
            measured = graph.parameters | {name for span, (name, _) in graph.updates.items()
                                           if span in graph.expanded}
            for start, _, end, path, _, _ in calls:
                if path == "range" and any(start < a < end and name in measured for a, _, name, _, _ in reads):
                    raise ValueError("A geometric input also determines the loop count")
        signature = inspect.signature(target)
        params = graph.parameters & signature.parameters.keys()
        links, candidates = {}, {}
        trace, live = _Edits(), _Edits()
        for start, name_end, end, path, args, loop in calls:
            if start not in graph.used:
                continue
            child = helpers[start]
            name = f"__layout_call_{len(links)}"
            links[name] = (tuple(path.split(".")), child)
            keyed = child.fn in self.per_item
            if self.visual and not child.draws:
                candidates[start, end] = child.fn, loop
            for edits in (trace, live):
                if edits is live and not (keyed or child.placement or (start, end) in candidates):
                    continue
                edits.replace(start, name_end, name)
                if keyed:
                    edits.wrap(start, end, name + "_item(", ", __layout_locals())")

        if not safe:
            for _, start, end, kind, rhs, *_ in statements:
                if kind in ("=", "+=", "-=", "*=", "/="):
                    target = text[start:rhs]
                    if b"[" in target or b"." in target:
                        trace.store(rhs, end)

        # One global can feed both traced arithmetic and an opaque operation.
        # Pass the original object through the latter and guard only its direction.
        namespace = fn.__globals__
        for start, end, name, _, _ in reads:
            if (start in graph.used or name not in namespace or name in fn.__code__.co_varnames
                    or name in fn.__code__.co_freevars):
                continue
            if (start, end) in graph.sites:
                self.external.add((id(namespace), name))
            elif keys := tuple(_untraced(name, namespace)):
                trace.wrap(start, end, "__layout_opaque(", f", {keys!r})")

        for (start, end), (name, split, loop) in graph.sites.items():
            if start == end:
                trace.replace(start, end, f"{name} = __layout_read({name!r}, {name}); ")
            elif split:
                base = text[start:split].decode()
                item = text[split:split+1] == b"["
                member = text[split+1:end-1].decode() if item else repr(name.rsplit(".", 1)[-1])
                trace.replace(start, end, f"__layout_field({name!r}, {base}, {member}, {item})")
                if self.visual:
                    candidates[start, end] = name, loop
            else:
                trace.replace(start, end, f"__layout_read({name!r}, {text[start:end].decode()})")

        if self.constants is not None:
            # A number written in the slice is an input like a read is: the submission's hook seeds it.
            for start, end in self.constants(fn, text, graph.sites):
                if any(a <= start and end <= b for a, b in graph.expanded):
                    trace.wrap(start, end, "__layout_constant(", f", {start}, {end})")

        if self.visual:
            # Margins need the flow and shared sizes. A terminal paint coordinate
            # is an observation only for margins, but can be a resize input in a probe.
            pairs = set()
            for span, (name, label, loop) in graph.arguments.items():
                if name in ("set_cursor_pos", "set_cursor_screen_pos"):
                    pairs.add(span)
                    candidates[span] = _Delta(name), loop
                elif name in _FLOW or not self.automatic:
                    candidates.setdefault(span, (_Delta(f"{name}.{label}"), loop))
            for span, (name, loop) in graph.updates.items():
                if span in graph.expanded:
                    candidates.setdefault(span, (_Delta(name, span in graph.accumulators), loop))
            for (a, b), (name, loop) in graph.elements.items():
                if any(start <= a < b <= end for start, end in graph.expanded):
                    candidates.setdefault((a, b), (_Delta(name, contribution=True), loop))
            call_starts = {}
            for op, start, end in _expressions(fn, text):
                if op == opmap["CALL"]:
                    call_starts[end] = start
                elif not self.automatic and (start, end) not in candidates:
                    for (a, b), (_, loop) in tuple(candidates.items()):
                        if a <= start < end <= b:
                            candidates[start, end] = _Delta(f"{fn.__name__}@{start}"), loop
                            break
            indexed = _indexed_rows(text, reads, graph.indices, signature.parameters) if graph.indices else {}
            for (start, end), (source, loop) in candidates.items():
                scope = indexed.get(tuple(loop), loop or signature.parameters)
                if not scope:
                    continue
                site = len(self.sources)
                if (start, end) in pairs:
                    self.sources.extend((_Delta(source.__name__ + ".x"), _Delta(source.__name__ + ".y")))
                    measure = "__layout_pair"
                else:
                    self.sources.append(source)
                    measure = "__layout_measure"
                for edits in (trace, live):
                    edits.wrap(start, end, f"{measure}({site}, (", f"), ({', '.join(scope)},))")
            # An inline row has the same entry point as a drawing helper.
            if self.automatic:
                paint = {a for a, _, _, path, _, loop in calls if loop and path.rsplit(".", 1)[-1] in _MARKS}
                for n, (indent, _, end, kind, _, names, *_) in enumerate(statements):
                    if kind != "for":
                        continue
                    scope = indexed.get(tuple(names), names)
                    if not scope:
                        continue
                    stop = next((a for level, a, *_ in statements[n+1:] if level <= indent), len(text))
                    if any(end <= a < stop for a in paint):
                        for edits in (trace, live):
                            edits.enter(text, statements[n+1][1], scope)
            for start, _, end, path, _, loop in calls:
                mark = _MARKS.get(path.rsplit(".", 1)[-1])
                if mark:
                    scope = indexed.get(tuple(loop), loop or signature.parameters)
                    owners = f"({', '.join(scope)},)" if scope else "()"
                    start = call_starts.get(end, start)
                    trace.wrap(start, end, f"__layout_measure({mark!r}, ", f", {owners})")

        placement = live.compile(fn, text, body) if live.parts else None
        code = trace.compile(fn, text, body)
        result = _Body(fn, owner, fn.__code__, code, placement, signature, params, graph.draws, links)
        self.bodies[key] = result
        return result


class _Submission:
    """Only the numeric tape survives a submission, never the rows or view instances."""

    def __init__(self, per_item, offsets=None):
        self.per_item = per_item
        self.offsets = offsets
        self.measure = None
        self.before = None
        self.constant = None        # (fn, value, start, end) -> the seed of a number written in `fn`
        if offsets is None:
            from meltygui_imgui.layout import Recorder

            self.tape = Recorder()
            self.inputs = {}
            self.seeds = {}
            self.suffixes = {}
            self.owners = {}
            self.lost = set()

    def seed(self, key, name, value):
        if key in self.seeds:
            label, seed = self.seeds[key]
            if self.inputs[label] != value:
                raise ValueError(f"{label} changed during layout recording")
            return seed
        suffix = self.suffixes.get(name, 0) + 1
        label = name if suffix == 1 else f"{name}#{suffix}"
        while label in self.inputs:
            suffix += 1
            label = f"{name}#{suffix}"
        self.suffixes[name] = suffix
        self.inputs[label] = value if type(value) is int else float(value)
        seed = self.tape.seed(label, value)
        self.seeds[key] = label, seed
        return seed

    def field(self, name, owner, member, item):
        value = owner[member] if item else getattr(owner, member)
        if isinstance(value, bool) or not isinstance(value, Real):
            return value
        if isinstance(owner, ModuleType):
            owner = vars(owner)
        elif not item and member not in getattr(owner, "__dict__", {}):
            # A plain numeric class default belongs to its defining class.
            # Keep descriptor results (including slots) local to the instance.
            cls = owner if isinstance(owner, type) else type(owner)
            for base in cls.__mro__:
                if member in vars(base):
                    if isinstance(vars(base)[member], Real):
                        owner = base
                    break
        self.owners[id(owner)] = owner
        return self.seed(("field", id(owner), member, item), name, value)

    def adjustment(self, fn):
        key = self.per_item[fn]
        if self.offsets is not None:
            changes = self.offsets.get(fn)
            if not changes:
                return lambda value, scope: value

        def apply(value, scope):
            item = key(scope)
            if item is None:
                return value
            if self.offsets is not None:
                delta = changes.get(item, 0)
                return value + delta if delta else value
            return value + self.seed(("item", fn, item), f"{fn.__name__}[{item!r}]", 0)

        return apply

    @staticmethod
    def store(value):
        from meltygui_imgui.layout import _Scalar

        if isinstance(value, _Scalar):
            value.tape.lost(value.node, "measurement written to application state")
            return value.value
        return value

    def pair(self, site, value, scope):
        x, y = value
        return self.measure(site, x, scope), self.measure(site+1, y, scope)

    def bind(self, body, copies, root=False):
        if id(body) in copies:
            return copies[id(body)]
        fn = body.fn
        live = self.offsets is not None
        if live and body.placement is None:
            return fn if body.owner is None else fn.__get__(body.owner)
        cells = _closure(fn)
        namespace = fn.__globals__.copy()
        namespace.update((name, cell.cell_contents) for name, cell in cells.items())

        def external(name, value):
            token = id(fn.__globals__)
            self.owners[token] = fn.__globals__
            return self.seed(("field", token, name, False), name, value)

        def read(name, value):
            if value is max:
                return self.tape.maximum
            if value is min:
                return self.tape.minimum
            if isinstance(value, bool) or not isinstance(value, Real):
                return value
            if name in cells:
                key = ("closure", id(cells[name]))
            elif name in body.original.co_varnames:
                # Explicit helper arguments have already been traced at the call.
                if not root and name in body.signature.parameters:
                    return value
                key = ("local", fn, name)
            else:
                return external(name, value)
            return self.seed(key, name, value)

        def opaque(value, keys):
            for name in keys:
                key = id(fn.__globals__), name
                if key in self.external and key not in self.lost and type(namespace.get(name)) in (int, float):
                    seed = external(name, namespace[name])
                    self.tape._tape.lost(seed.node, f"untraced read of {name}")
                    self.lost.add(key)
            return value

        namespace["__layout_locals"] = locals
        if self.measure is not None:
            namespace["__layout_measure"] = self.measure
            namespace["__layout_pair"] = self.pair
            namespace["__layout_index"] = _index
        if not live:
            namespace.update(__layout_read=read, __layout_field=self.field, __layout_opaque=opaque,
                             __layout_store=self.store)
            if self.constant is not None:
                namespace["__layout_constant"] = _partial(self.constant, fn)
        for name, (_, child) in body.calls.items():
            if live and self.measure is None and child.placement is None and child.fn not in self.per_item:
                continue
            namespace[name] = self.bind(child, copies)
            if child.fn in self.per_item:
                namespace[name + "_item"] = self.adjustment(child.fn)
        code = body.placement if live else body.code
        if "__layout_enter" in code.co_names:
            def enter(site, scope):
                self.before((fn, site), scope, {})
            namespace["__layout_enter"] = enter if self.before else None
        submit = FunctionType(code, namespace, fn.__name__, fn.__defaults__)
        submit.__kwdefaults__ = fn.__kwdefaults__
        if body.owner is not None:
            submit = submit.__get__(body.owner)
        if self.before is not None and body.draws and not root:
            original = submit

            def submit(*args, **kwargs):
                self.before(fn, args, kwargs)
                return original(*args, **kwargs)
        copies[id(body)] = submit
        return submit


class Plan:
    """A caller-owned set of compiled drawing functions. No global cache."""

    def __init__(self, draw, probe, per_item, helpers, visual, *, automatic=False):
        self.automatic = automatic
        if visual and per_item:
            raise ValueError("Choose visual discovery or explicit item selectors")
        self.visual = visual
        self.draw = draw
        self.probe = probe
        self.per_item = {_function(f): key for f, key in (per_item or {}).items()}
        self.helpers = None if helpers is None else {_function(f) for f in helpers}
        self._build()

    def _build(self):
        compiler = _Compiler(self.draw, self.per_item, self.helpers, self.visual, self.automatic)
        root = compiler.compile(self.draw)
        linked = {}
        pending = [root]
        while pending:
            body = pending.pop()
            if id(body) not in linked:
                linked[id(body)] = body
                pending.extend(child for _, child in body.calls.values())
        missing = self.per_item.keys() - {body.fn for body in linked.values() if body is not root}
        if missing:
            names = ", ".join(f.__qualname__ for f in missing)
            raise ValueError(f"No measurement on this drawing path for {names}")
        self.root = root
        self.sources = tuple(compiler.sources)
        self.external = compiler.external
        self.bodies = tuple(linked.values())
        self.viewport = any({"get_content_region_available", "get_window_size"}.intersection(b.original.co_names)
                            for b in self.bodies)

    def _current(self):
        for body in self.bodies:
            if body.fn.__code__ is not body.original:
                return False
            for path, child in body.calls.values():
                target = _resolve(body.fn, body.owner, path)
                if _function(target) is not child.fn or getattr(target, "__self__", None) is not child.owner:
                    return False
        return True

    def place(self, offsets, /, *args, **kwargs):
        """Draw once with {helper: {item_key: additive_change}} and return the view result."""
        if not offsets:
            return self.draw(*args, **kwargs)
        if not self._current():
            self._build()
        if self.visual:
            offsets.check(self.root, args, kwargs)
            run = _Submission({}, {})
            run.measure = offsets.measure
            run.before = offsets.before
            return run.bind(self.root, {}, root=True)(*args, **kwargs)
        changes = {_function(f): values for f, values in offsets.items()}
        for fn in changes:
            if fn not in self.per_item:
                raise KeyError(fn)
        run = _Submission(self.per_item, changes)
        return run.bind(self.root, {}, root=True)(*args, **kwargs)

    def __call__(self, *args, **kwargs):
        return self._record(args, kwargs)[0]

    def _record(self, args, kwargs):
        if not self._current():
            self._build()
        run = _Submission(self.per_item)
        run.external = self.external
        visual = None
        if self.visual:
            from meltygui.core.styling.layout_inverse import Visual

            visual = Visual(self.root, self.sources, args, kwargs)
            run.measure = visual.recorder(run)
            if self.automatic:
                from meltygui.core.styling.layout_style import entry_points

                run.before = entry_points(run, visual)
        from meltygui import imgui

        submit = run.bind(self.root, {}, root=True)
        room = imgui.get_content_region_available() if self.viewport else None
        with run.tape:
            if room is not None:
                x, y = (run.seed(("viewport", d), f"available.{d}", v) for d, v in zip("xy", room, strict=True))
                run.tape._tape.viewport(x.node, y.node)
            result = submit(*args, **kwargs)
            if visual is not None:
                imgui.get_cursor_screen_pos()
        if visual is not None:
            visual.observations(run)
        return self.probe(run.tape, run.inputs, visual), result
