"""Compile source-backed drawing helpers for a single-submission layout trace."""
import ast
import inspect
import textwrap
from copy import deepcopy
from dataclasses import dataclass
from numbers import Real
from pathlib import Path
from types import CodeType, FunctionType, ModuleType

# Geometric positional arguments, excluding identifiers, labels and colours.
_SINKS = {
    "dummy": (0, 2), "button": (1, 3), "invisible_button": (1, 3), "begin_child": (1, 3),
    "same_line": (0, 2), "set_cursor_pos": (0, 1), "set_cursor_screen_pos": (0, 1),
    "set_cursor_pos_x": (0, 1), "set_cursor_pos_y": (0, 1),
    "add_rect": (0, 4), "add_rect_filled": (0, 4), "add_text": (0, 2), "add_image": (1, 3),
}
_COORDS = {"width", "height", "position", "spacing", "x", "y", "local_pos", "screen_pos",
           "pos_x", "pos_y", "upper_left_x", "upper_left_y", "lower_right_x", "lower_right_y", "a", "b"}


class _Slice(ast.NodeVisitor):
    """One symbol graph for the whole body, including control dependencies."""

    def __init__(self, calls):
        self.calls = calls
        self.draws = False
        self.returns = set()
        self.used = set()
        self.sources = {}
        self.origins = {}
        self.literals = set()
        self.controls = []
        self.exits = set()
        self.roots = set()

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.origins[node] = self.sources.get(node.id, (None,))

    def visit_Return(self, node):
        self.generic_visit(node)
        self.exits.update(self.controls)
        if node.value is not None:
            self.returns.update((node.value, *self.exits))

    def visit_If(self, node):
        self.visit(node.test)
        self.controls.append(node.test)
        before = self.sources.copy()
        for statement in node.body:
            self.visit(statement)
        yes, self.sources = self.sources, before
        for statement in node.orelse:
            self.visit(statement)
        self.controls.pop()
        for name in yes.keys() | self.sources.keys():
            left, right = yes.get(name, (None,)), self.sources.get(name, (None,))
            if left != right:
                self.sources[name] = tuple(dict.fromkeys(left + right))

    def visit_Call(self, node):
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        helper = self.calls.get(node)
        if helper is not None:
            if helper.draws:
                self.draws = True
                self.used.add(node)
                self.roots.update(helper.arguments(node))
                self.roots.update(self.controls)
                self.roots.update(self.exits)
        elif name in _SINKS:
            self.draws = True
            start, stop = _SINKS[name]
            if node.args and isinstance(node.args[0], ast.Starred) and not start:
                stop = 1
            self.roots.update(node.args[start:stop])
            self.roots.update(k.value for k in node.keywords if k.arg in _COORDS)
            self.roots.update(self.controls)
            self.roots.update(self.exits)
        self.generic_visit(node)

    def visit_GeneratorExp(self, node):
        before = self.sources.copy()
        for loop in node.generators:
            self.visit(loop.iter)
            for target in ast.walk(loop.target):
                if isinstance(target, ast.Name):
                    self.sources[target.id] = ()
            for condition in loop.ifs:
                self.visit(condition)
        self.visit(node.elt)
        self.sources = before

    def visit_For(self, node):
        # Each pass uses the original sequence. Per-item dimensions come from
        # field reads or a keyed measurement, never from a shared loop variable.
        self.visit(node.iter)
        for target in ast.walk(node.target):
            if isinstance(target, ast.Name):
                self.sources[target.id] = ()
        before = self.sources.copy()
        for statement in node.body:
            self.visit(statement)
        for name, origins in before.items():
            if self.sources[name] != origins:
                self.sources[name] = tuple(dict.fromkeys(origins + self.sources[name]))
        for statement in node.orelse:
            self.visit(statement)

    def visit_Assign(self, node):
        self.visit(node.value)
        for target in node.targets:
            for part in ast.walk(target):
                if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Store):
                    self.sources[part.id] = (node.value, *self.controls)
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, Real):
                        self.literals.add(node.value)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit_Assign(ast.Assign(targets=[node.target], value=node.value))

    def visit_AugAssign(self, node):
        self.visit(node.value)
        if isinstance(node.target, ast.Name):
            name = node.target.id
            self.origins[node.target] = self.sources.get(name, (None,))
            self.sources[name] = (node.target, node.value, *self.controls)

    def sites(self, include_return):
        pending = list(self.roots | self.returns if include_return else self.roots)
        expanded, sites = set(), {}
        while pending:
            ref = pending.pop()
            if ref in expanded:
                continue
            expanded.add(ref)
            if ref in self.calls:
                self.used.add(ref)
                pending.extend(self.calls[ref].arguments(ref))
                continue
            pending.extend(ast.iter_child_nodes(ref))
            if (isinstance(ref, ast.Attribute) and isinstance(ref.ctx, ast.Load)
                    and isinstance(ref.value, (ast.Name, ast.Attribute))):
                sites[ref] = ast.unparse(ref)
            if (isinstance(ref, ast.Subscript) and isinstance(ref.ctx, ast.Load)
                    and isinstance(ref.slice, ast.Constant) and isinstance(ref.slice.value, str)):
                sites[ref] = ast.unparse(ref)
            for value in self.origins.get(ref, ()):
                if value is None:
                    sites[ref] = ref.id
                elif value in self.literals:
                    sites[value] = ref.id
                else:
                    pending.append(value)
        return sites


class _Instrument(ast.NodeTransformer):
    """All injected names live in the copy. The application's modules are never patched."""

    def __init__(self, sites, calls, candidates, parameters):
        self.sites = sites
        self.calls = calls
        self.candidates = candidates
        self.scope = parameters

    def visit_For(self, node):
        # The iterable runs before the loop variables exist.
        node.iter = self.visit(node.iter)
        outer = self.scope
        self.scope = tuple(n.id for n in ast.walk(node.target) if isinstance(n, ast.Name))
        node.body = [part for stmt in node.body for part in self._statements(stmt)]
        self.scope = outer
        node.orelse = [part for stmt in node.orelse for part in self._statements(stmt)]
        return node

    def _statements(self, stmt):
        result = self.visit(stmt)
        return result if isinstance(result, list) else [result]

    def visit_GeneratorExp(self, node):
        outer = self.scope
        for gen in node.generators:
            gen.iter = self.visit(gen.iter)
            self.scope = tuple(n.id for n in ast.walk(gen.target) if isinstance(n, ast.Name))
            gen.ifs = [self.visit(test) for test in gen.ifs]
        node.elt = self.visit(node.elt)
        self.scope = outer
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if node not in self.calls:
            return node
        name, keyed = self.calls[node]
        node.func = ast.Name(name, ast.Load())
        if keyed:
            scope = ast.Call(ast.Name("__layout_locals", ast.Load()), [], [])
            return ast.copy_location(ast.Call(ast.Name(name + "_item", ast.Load()), [node, scope], []), node)
        return node

    def _read(self, name, value):
        if isinstance(value, ast.Attribute):
            args = [ast.Constant(name), value.value, ast.Constant(value.attr), ast.Constant(False)]
            return ast.Call(ast.Name("__layout_field", ast.Load()), args, [])
        if isinstance(value, ast.Subscript):
            args = [ast.Constant(name), value.value, value.slice, ast.Constant(True)]
            return ast.Call(ast.Name("__layout_field", ast.Load()), args, [])
        return ast.Call(ast.Name("__layout_read", ast.Load()), [ast.Constant(name), value], [])

    def visit_AugAssign(self, node):
        # The first read of an argument may be implicit, as in height += gap.
        name = self.sites.pop(node.target, None)
        self.generic_visit(node)
        if name is None:
            return node
        start = ast.Assign([node.target], self._read(name, ast.Name(name, ast.Load())))
        return [ast.copy_location(start, node), node]

    def visit(self, node):
        result = super().visit(node)
        if node in self.sites:
            result = ast.copy_location(self._read(self.sites[node], result), node)
        if node in self.candidates and (self.scope or isinstance(self.candidates[node], str)):
            owners = ast.Tuple([ast.Name(name, ast.Load()) for name in self.scope], ast.Load())
            args = [ast.Constant(self.candidates[node]), result, owners]
            result = ast.copy_location(ast.Call(ast.Name("__layout_measure", ast.Load()), args, []), node)
        return result


def _source(draw):
    source, start = inspect.getsourcelines(draw)
    tree = ast.parse(textwrap.dedent("".join(source)))
    body, = tree.body
    if not isinstance(body, ast.FunctionDef):
        raise TypeError("Expected a source-backed draw function")
    unsupported = (ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Global, ast.Nonlocal,
                   ast.Yield, ast.YieldFrom, ast.While, ast.AsyncFor, ast.SetComp, ast.ListComp, ast.DictComp,
                   ast.NamedExpr, ast.FunctionDef)
    if any(isinstance(n, unsupported) for stmt in body.body for n in ast.walk(stmt)):
        raise ValueError(f"Unsupported scope in layout function {draw.__qualname__}")
    # Bind live defaults without evaluating a decorator, annotation or default again.
    body.decorator_list = []
    body.returns = None
    args = body.args
    args.defaults = []
    args.kw_defaults = [None] * len(args.kwonlyargs)
    for arg in ast.walk(args):
        if isinstance(arg, ast.arg):
            arg.annotation = None
    return tree, body, start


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


def _path(expr):
    parts = []
    while isinstance(expr, ast.Attribute):
        parts.append(expr.attr)
        expr = expr.value
    if isinstance(expr, ast.Name):
        return (expr.id, *reversed(parts))
    return ()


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

    def arguments(self, call):
        if any(isinstance(x, ast.Starred) for x in call.args) or any(k.arg is None for k in call.keywords):
            raise ValueError(f"Unpack arguments before tracing calls to {self.fn.__name__}")
        bound = self.signature.bind(*call.args, **{k.arg: k.value for k in call.keywords})
        return [value for name, value in bound.arguments.items() if name in self.parameters]


def _compile(fn, tree, start, sites, rewrite, candidates, parameters):
    _Instrument(sites, rewrite, candidates, parameters).visit(tree)
    ast.increment_lineno(ast.fix_missing_locations(tree), start - 1)
    module = compile(tree, fn.__code__.co_filename, "exec")
    code, = (c for c in module.co_consts if isinstance(c, CodeType))
    return code


class _Compiler:
    def __init__(self, draw, per_item, helpers, visual, automatic):
        self.automatic = automatic
        self.visual = visual
        self.sources = []
        self.root = _function(draw)
        self.folder = Path(self.root.__code__.co_filename).parent
        self.per_item = per_item
        self.helpers = helpers
        self.bodies = {}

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
        tree, body, start = _source(fn)
        calls = {}
        for node in ast.walk(body):
            if isinstance(node, ast.Call) and (path := _path(node.func)):
                child = _resolve(fn, owner, path)
                if self.local(child):
                    calls[node] = self.compile(child)
        if self.automatic:
            from meltygui.core.styling.layout_style import check_body

            check_body(body, calls)
        graph = _Slice(calls)
        graph.visit(body)
        sites = graph.sites(fn is not self.root)
        signature = inspect.signature(target)
        params = {ref.id for ref in sites if isinstance(ref, ast.Name)} & signature.parameters.keys()
        links, rewrite = {}, {}
        for node, child in calls.items():
            if node in graph.used:
                name = f"__layout_call_{len(links)}"
                links[name] = (_path(node.func), child)
                rewrite[node] = name, child.fn in self.per_item
        candidates = {}
        if self.visual:
            # The same syntax site can run for many rows. Split occurrences at
            # submission time, keeping a common identity for the measure and paint passes.
            for node in ast.walk(body):
                if node in rewrite and not calls[node].draws:
                    source = calls[node].fn
                elif node in sites and isinstance(node, ast.Attribute):
                    source = sites[node]
                else:
                    continue
                candidates[node] = len(self.sources)
                self.sources.append(source)
        path = {node: binding for node, binding in rewrite.items()
                if binding[1] or node in candidates or calls[node].placement is not None}
        placement = None
        parameters = tuple(signature.parameters)
        if path or candidates:
            plain, changes, points = deepcopy((tree, path, candidates))
            placement = _compile(fn, plain, start, {}, changes, points, parameters)
        if self.visual:
            # Record the caller of each paint in the same order as the native
            # tape. Use it to limit derivative queries to the selected group.
            marks = {"add_rect_filled": "fill", "add_image": "image", "add_text": "text"}
            for node in ast.walk(body):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in marks:
                    candidates[node] = marks[node.func.attr]
        code = _compile(fn, tree, start, sites, rewrite, candidates, parameters)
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
        if offsets is None:
            from meltygui_imgui.layout import Recorder

            self.tape = Recorder()
            self.inputs = {}
            self.seeds = {}
            self.suffixes = {}
            self.owners = {}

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
        self.inputs[label] = float(value)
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
                key = ("field", id(fn.__globals__), name, False)
            return self.seed(key, name, value)

        namespace["__layout_locals"] = locals
        if self.measure is not None:
            namespace["__layout_measure"] = self.measure
        if not live:
            namespace.update(__layout_read=read, __layout_field=self.field)
        for name, (_, child) in body.calls.items():
            if live and self.measure is None and child.placement is None and child.fn not in self.per_item:
                continue
            namespace[name] = self.bind(child, copies)
            if child.fn in self.per_item:
                namespace[name + "_item"] = self.adjustment(child.fn)
        code = body.placement if live else body.code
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
        self.bodies = tuple(linked.values())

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
        visual = None
        if self.visual:
            from meltygui.core.styling.layout_inverse import Visual

            visual = Visual(self.root, self.sources, args, kwargs)
            run.measure = visual.recorder(run)
            if self.automatic:
                from meltygui.core.styling.layout_style import entry_points

                run.before = entry_points(run, visual)
        submit = run.bind(self.root, {}, root=True)
        with run.tape:
            result = submit(*args, **kwargs)
            if visual is not None:
                from meltygui import imgui

                imgui.get_cursor_screen_pos()
        if visual is not None:
            visual.observations(run)
        return self.probe(run.tape, run.inputs, visual), result
