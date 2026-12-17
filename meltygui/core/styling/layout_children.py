"""Local layout measurements for imperative ImGui children.

Only the executed row entry, the contribution to a length and a wrapping
edge are observed. All other code, including the event loop, stays opaque.
"""
import re
from inspect import CO_VARARGS, CO_VARKEYWORDS
from opcode import opmap
from types import FunctionType

from meltygui import imgui
from meltygui.core.styling.layout_trace import _closure, _Edits, _expressions, _source

_LINK = "__gui_layout__"
_CURSOR = "get_cursor_screen_pos"
_BUTTON = "invisible_button"
_PLACE = {"set_cursor_pos", "set_cursor_pos_y", "set_cursor_screen_pos"}
_PAINT = "add_rect_filled"
_WIDTHS = {"get_content_region_available", "get_content_region_available_width"}


def _name(path):
    return path.rsplit(".", 1)[-1]


def _last_arg(text, args, definitions):
    """Find the bottom coordinate even when the same tuple also feeds a stroke."""
    if len(args) >= 4 and text[args[0][1]:args[0][1]+1] != b"*":
        return args[3][1:]
    if not args:
        return
    _, a, b = args[0]
    if text[a:a+1] != b"*":
        return
    bound = definitions.get(text[a+1:b].decode())
    if not bound:
        return
    # Let the same lexer split the tuple; a component can contain calls.
    from meltygui.model.source_model import Source

    start, stop = bound
    prefix = b"def f():\n    f("
    _, _, calls, _, _ = Source._layout((prefix + text[start:stop] + b")").decode())
    parts = calls[0][4]
    if len(parts) == 4:
        _, a, b = parts[-1]
        return start + a-len(prefix), start + b-len(prefix)


def _edge(text, lo, hi, reads, totals):
    """Evaluate operands once, outside the tape. Only plain arithmetic receives a seed."""
    expression, operands, keys = [], [], []
    pos = lo
    for a, b, name, _, _ in reads:
        if lo <= a < hi:
            expression.extend((text[pos:a].decode(), f"v[{len(operands)}]"))
            operands.append(text[a:b].decode())
            if name in totals:
                keys.append(len(operands)-1)
            pos = b
    expression.append(text[pos:hi].decode())
    formula = "".join(expression)
    if (len(keys) != 1 or "//" in formula or "**" in formula or
            not re.fullmatch(r"(?:v\[\d+\]|[.\d()+*/\s-])+", formula)):
        return
    return f"{_LINK}.edge(lambda v: ({formula}), {keys[0]}, {', '.join(operands)})"


def _compile(fn, repeated, widths):
    text, body, statements, calls, reads, _ = _source(fn, partial=True)
    edits = _Edits()
    code = fn.__code__
    names = set(code.co_names)
    entries = []
    definitions, totals = {}, set()
    loops = {name for _, pos, stop, op, *_ in statements if op == "for"
             for i, _, name, _, _ in reads if pos <= i < stop}
    for level, start, end, kind, rhs, targets, _, loop, element in statements:
        local = [(a, hi, b, _name(path), args) for a, hi, b, path, args, _ in calls if start <= a < end]
        if kind == "=":
            for target in targets:
                definitions[target] = rhs, end
                totals.discard(target)
        if len(targets) == 1 and ((kind == "+=" and loop) or
                                  (element and any(name == "sum" for _, _, _, name, _ in local))):
            totals.add(targets[0])

        for a, hi, b, name, args in local:
            if name == _CURSOR and not args and (loop or repeated):
                entries = [(level, a, hi, b, end)]
            elif name == _BUTTON and entries and len(args) >= 3:
                depth, left, right, stop, after = entries.pop()
                if depth != level or (text[start:a].strip() and rhs != a):
                    continue
                # Require a row allocated from the available width, not a
                # button in a grid, or a small handle inside a row.
                _, x, y = args[1]
                w = text[x:y].decode()
                span = definitions.get(w, (x, y))
                if not any(span[0] <= lo < span[1] and _name(path) in widths
                           for lo, _, _, path, *_ in calls):
                    continue
                if any(after <= lo < a and _name(path) in _PLACE | {"dummy", "same_line", "begin_child"}
                       for lo, _, _, path, *_ in calls):
                    continue
                edits.replace(left, stop, f"{_LINK}.cursor({text[left:right].decode()})")
            elif name == _PAINT and totals:
                bottom = _last_arg(text, args, definitions)
                if not bottom:
                    continue
                lo, hi = bottom
                formula = _edge(text, lo, hi, reads, totals)
                if formula:
                    edits.replace(lo, hi, formula)
                    edits.wrap(a, b, f"{_LINK}.panel(", ")")
        if entries and (level != entries[0][0] or
                        (kind != "=" and not any(name == "push_id" for _, _, _, name, _ in local))):
            entries.clear()

        if not (names & _PLACE and kind == "=" and len(targets) == 1 and
                any(n == "get_content_region_available" and text[b:end].lstrip().startswith((b".y", b"[1]"))
                    for _, _, b, n, _ in local)):
            continue
        # A centering calculation receives the same signed advance as
        # each live row. Preserve the app's own scaling, clamp and branch.
        uses = [i for i, _, key, _, _ in reads if i >= end and key == targets[0]]
        if not any(_name(path) in _PLACE and any(a < i < b for i in uses)
                   for a, _, b, path, *_ in calls):
            continue
        if (element and any(n == "sum" for _, _, _, n, _ in local) and
                any(element[1] <= i < end and key in loops for i, _, key, _, _ in reads)):
            edits.wrap(*element[:2], f"{_LINK}.stride(", ")")
        for a, _, b, name, args in local:
            if name != "len" or len(args) != 1:
                continue
            if text[args[0][1]:args[0][2]].decode() not in loops:
                continue
            right = min((hi for op, lo, hi in _expressions(fn, text)
                         if op == opmap["BINARY_OP"] and lo == a and b < hi <= end), default=b)
            if text[b:right].lstrip().startswith(b"*"):
                edits.wrap(text.index(b"*", b, right)+1, right, f"{_LINK}.stride(", ")")
    if not edits.parts:
        return
    # A hosted function may contain rewritten waits or host calls. Keep
    # those bodies opaque. CPython's method-call flags can differ for module
    # imports, so compare opcodes and names independently of those flags.
    if not code.co_freevars:
        original = _Edits().compile(fn, text, body)
        if (original.co_code[::2] != code.co_code[::2] or original.co_names != code.co_names
                or original.co_varnames != code.co_varnames):
            return
    return edits.compile(fn, text, body)


def _partitions(functions):
    """Link a returned (key, origin, extent) sequence to a cursor placement.
    A helper used along both axes is ambiguous."""
    candidates = {name for name, fn in functions.items()
                  if fn.__code__.co_argcount == 1 and "append" in fn.__code__.co_names}
    axes = {}
    for fn in functions.values():
        names = fn.__code__.co_names
        if candidates.isdisjoint(names) or _PLACE.isdisjoint(names):
            continue
        try:
            text, _, statements, calls, _, _ = _source(fn, partial=True)
        except (OSError, TypeError, ValueError):
            continue
        for _, lo, hi, kind, _, local, *_ in statements:
            if kind != "for" or len(local) < 3:
                continue
            builders = [name for a, _, _, name, args, _ in calls
                        if lo < a < hi and name in candidates and len(args) == 1]
            if len(builders) != 1:
                continue
            for a, _, _, path, args, loop in calls:
                if a <= hi or loop != local or _name(path) not in _PLACE or len(args) != 1:
                    continue
                _, x, y = args[0]
                pair = text[x:y].decode().strip(" ()").split(",")
                for axis, item in enumerate(pair):
                    if len(pair) == 2 and item.strip() == local[-2]:
                        axes.setdefault(builders[0], set()).add(axis)
    for name, directions in axes.items():
        if len(directions) == 1:
            yield functions[name], directions.pop()


def _partition(fn):
    """Limit a temporary scalar to local arithmetic and an owned result list.
    Unknown calls may supply data but must never receive a measured value."""
    code = fn.__code__
    if (code.co_kwonlyargcount or code.co_flags & (CO_VARARGS | CO_VARKEYWORDS) or
            {opmap["STORE_ATTR"], opmap["STORE_SUBSCR"], opmap["STORE_GLOBAL"]}.intersection(code.co_code[::2])):
        return
    text, body, statements, calls, reads, _ = _source(fn, partial=True)
    param = code.co_varnames[0]
    tracked = {param}
    lists = set()
    edits = _Edits()
    for _, lo, hi, kind, rhs, targets, *_ in statements:
        if kind == "opaque":
            if any(key in re.findall(r"\b\w+\b", text[lo:hi].decode()) for key in tracked):
                return
            continue
        if kind == "=" and targets and text[rhs:hi].lstrip().startswith(b"[]"):
            lists.add(targets[0])
        names = [(a, key) for a, _, key, _, _ in reads if rhs <= a < hi and key in tracked]
        if not names:
            continue
        if re.search(rb"//|\*\*|[%@<>&|^~]", text[rhs:hi]):
            return
        for a, b, end, path, args, _ in calls:
            if not any(a < start < end for start, _ in names):
                continue
            if path in ("min", "max") and len(args) == 2 and path not in fn.__globals__:
                edits.replace(a, b, f"{_LINK}.tape.{'minimum' if path == 'min' else 'maximum'}")
            elif path.endswith(".append") and path[:-7] in lists:
                tracked.add(path[:-7])
            elif path != "zip" or "zip" in fn.__globals__:
                return
        if kind in ("=", "+=", "-=", "for"):
            tracked.update(targets)
        elif kind != "return" and kind not in lists:
            return
    if not lists or any(op in code.co_names for op in ("eval", "exec", "locals", "globals")):
        return
    original = _Edits().compile(fn, text, body)
    if (original.co_code[::2] != code.co_code[::2] or original.co_names != code.co_names
            or original.co_varnames != code.co_varnames):
        return
    wrapper = _Edits()
    wrapper.replace(body, len(text), f"\n    return {_LINK}.allocate({fn.__name__!r}, {param})")
    build = FunctionType(code, fn.__globals__)
    traced = FunctionType(edits.compile(fn, text, body), fn.__globals__) if edits.parts else build
    return wrapper.compile(fn, text, body), build, traced


def _bodies(functions):
    """Discover repeat sites, without resolving properties or calling helpers."""
    candidates, widths = {}, _WIDTHS.copy()
    for name, fn in functions.items():
        names = set(fn.__code__.co_names)
        if names & _WIDTHS:
            widths.add(name)
        if ((_CURSOR in names and _BUTTON in names) or
                (_PAINT in names and ("sum" in names or opmap["FOR_ITER"] in fn.__code__.co_code[::2])) or
                (names & _PLACE and "get_content_region_available" in names)):
            candidates[name] = fn
    repeated = set()
    for fn in functions.values():
        if not candidates.keys().isdisjoint(fn.__code__.co_names) and opmap["FOR_ITER"] in fn.__code__.co_code[::2]:
            try:
                calls = _source(fn, partial=True)[3]
            except (OSError, ValueError, TypeError):
                continue
            repeated.update(path for _, _, _, path, _, loop in calls if loop)
    for name, fn in candidates.items():
        try:
            code = _compile(fn, name in repeated, widths)
        except (OSError, ValueError, TypeError, SyntaxError, RecursionError):
            continue
        if code is not None:
            yield fn, code


class Children:
    """Compiled local sites, shared only within one hosted app or retained view."""

    @classmethod
    def hosted(cls, namespace):
        held = namespace.get(_LINK)
        return held if isinstance(held, cls) else cls(namespace)

    def __init__(self, namespace=None):
        self.scope = self.wrapping = None
        self.sites = ()
        if namespace is None or _LINK in namespace:
            return
        local = {name: fn for name, fn in namespace.items()
                 if type(fn) is FunctionType and fn.__globals__ is namespace and
                 not fn.__closure__ and name == fn.__name__}
        bodies = list(_bodies(local))
        self.builders = {}
        for fn, axis in _partitions(local):
            try:
                plan = _partition(fn)
            except (OSError, TypeError, ValueError, SyntaxError, RecursionError):
                continue
            if plan:
                wrapper, build, traced = plan
                self.builders[fn.__name__] = axis, build, traced
                bodies.append((fn, wrapper))
        self.sites = tuple(fn.__qualname__ for fn, _ in bodies)
        if bodies:
            namespace[_LINK] = self
            for fn, code in bodies:
                fn.__code__ = code

    @classmethod
    def direct(cls, fn):
        # A private copy reads the latest globals and closed-over objects
        # on each submission. Writes to a different namespace are unsafe.
        code = fn.__code__
        if ({opmap["STORE_GLOBAL"], opmap["DELETE_GLOBAL"]}.intersection(code.co_code[::2]) or
                {"globals", "exec", "eval"}.intersection(code.co_names)):
            return
        try:
            placed = _compile(fn, False, _WIDTHS)
        except (OSError, TypeError, ValueError, SyntaxError, RecursionError):
            return
        if placed is not None:
            plan = cls()
            plan.placed = placed
            plan.sites = (fn.__qualname__,)
            return plan

    def submit(self, fn, args):
        namespace = fn.__globals__.copy()
        namespace.update((key, cell.cell_contents) for key, cell in _closure(fn).items())
        namespace[_LINK] = self
        submit = FunctionType(self.placed, namespace, fn.__name__, fn.__defaults__)
        submit.__kwdefaults__ = fn.__kwdefaults__
        return submit(**args)

    def allocate(self, name, span):
        """Measure the executed arithmetic once. Return only ordinary numbers
        to all consumers, including callers that just align to these slots."""
        axis, build, trace = self.builders[name]
        if self.scope is None or type(span) not in (int, float):
            return build(span)
        sides = imgui.core._layout_space(self.scope)
        gap = sides[axis] + sides[axis+2]
        if not gap:
            return build(span)
        from meltygui_imgui.layout import Recorder, _Scalar

        from meltygui.core.styling.layout_axes import allocation
        from meltygui.core.styling.layout_style import _plain

        with Recorder() as tape:
            self.tape = tape
            try:
                slots = trace(tape.seed("span", span))
            finally:
                self.tape = None
        if (type(slots) is not list or len(slots) < 2 or tape.losses or
                any(type(item) is not tuple or len(item) != 3 or type(item[0]) is _Scalar
                    or any(type(v) not in (int, float, _Scalar) for v in item[1:]) for item in slots)):
            return _plain(slots, {})
        amount = -gap * (len(slots)-1)
        point = tape.at(span=span+amount)
        result, original, placed = [], [], []
        for n, (key, x, size) in enumerate(slots):
            old_x, left = (x.value, point._known_value(x)) if type(x) is _Scalar else (x, x)
            old_w, width = (size.value, point._known_value(size)) if type(size) is _Scalar else (size, size)
            if left is None or width is None:
                return _plain(slots, {})
            original.append((old_x, old_x + old_w))
            placed.append((left, left + width))
            result.append((key, left+n*gap, width))
        if not allocation(original, placed, amount) or any(kind == "guard" for kind, _ in point.boundaries()):
            return _plain(slots, {})
        self.partitions += 1
        return result

    def cursor(self, read):
        if self.scope is not None and read is imgui.get_cursor_screen_pos:
            top, bottom = imgui.core._layout_row(self.scope, True)
            self.rows += 1
            self.advance += top + bottom
        return read()

    def stride(self, value):
        if self.scope is None or type(value) not in (int, float) or value <= 0:
            return value
        top, bottom = imgui.core._layout_row(self.scope, False)
        self.lengths += 1
        return max(0., value + top + bottom) if top or bottom else value

    def edge(self, measure, index, *values):
        self.wrapping = None
        if self.scope is None or any(type(v) not in (float, int) for v in values):
            return measure(values)
        from meltygui_imgui.layout import Recorder, _Scalar

        # Probe only the arithmetic from a total to this edge. An opaque
        # getter can neither see a dual number nor run a second time.
        with Recorder() as tape:
            operands = list(values)
            delta = tape.seed("advance", 0)
            delta.value = 0
            operands[index] += delta
            end = measure(operands)
        if not isinstance(end, _Scalar):
            return end
        if all((value := tape.at(advance=d)._known_value(end)) is not None
               and abs(value - end.value - d) < 1e-5 for d in (-1., 1.)):
            self.wrapping = end.value
        return end.value

    def panel(self, value):
        if self.scope is not None and self.wrapping is not None:
            self.panels += imgui.core._layout_panel(self.scope, self.wrapping)
        self.wrapping = None
        return value

    def draw(self, layout, scope, run, *args):
        self.scope = scope
        self.rows = self.panels = self.lengths = self.partitions = 0
        self.advance = 0.
        layout.applied = None
        try:
            result = run(*args)
            if self.rows or self.partitions:
                layout.applied = self
            return result
        finally:
            self.scope = self.wrapping = None
