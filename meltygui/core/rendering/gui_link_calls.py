"""Links for a plain view: what each view it calls shows, read from its own code.

    @gui
    def dimensions(input_value: dict):
        a, input_value["height"] = draw_int(input_value["height"])

The call says what the control shows: the key 'height' of the dict the view was given. Nothing else
has to: `calls(function)` reads every such call from the function's source once, and `Called` is the
locator (core/rendering/gui_links.py) of a running view of it: each view it called, at the address its
value was spelled as. A value is found when it is spelled as items and attributes of a parameter or of
a module level name (`input_value["size"]`, `state.gain`, `Mixer.gain`).

Which running child is which call is told as the framework tells them apart: by `name=`, else by the
order of the calls of that view. So a call is only read where that order is the code's: not in a loop,
an `if` or a nested function, and not with `key=`. One such call of a view leaves all calls of that
view unread (the others cannot be counted). `draw_any(...)` calls are the children no other call explains.

Cost: one `ast.parse` per view function, at its first frame beside a linked view; then a lookup per
child when the view's children were declared anew. Lever: `SKIP`, the modules whose views are not read.
"""
import ast
import inspect
import textwrap

from meltygui.core.rendering.gui_links import Address, canonical

# Lever: views of these packages are not read: the framework's own controls show one value, and its
# collections and editors say where things are themselves.
SKIP = ('meltygui.view.', 'meltygui.core.', 'meltygui.editor.', 'meltygui.model.')
ANY = 'draw_any'           # the callee of a `draw_any(...)` call: whichever view the value is routed to
TABLES = {}                # code object -> [(callee, ident, root, steps)], () when nothing can be read
DYNAMIC = (ast.For, ast.AsyncFor, ast.While, ast.If, ast.IfExp, ast.BoolOp, ast.ListComp, ast.SetComp,
           ast.DictComp, ast.GeneratorExp, ast.Lambda, ast.Try, ast.Match)


def spelled(node, roots):
    """(root name, steps) of an expression spelled as items and attributes of a name in `roots`, or None."""
    steps = []
    while True:
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            steps.append(('item', node.slice.value))
        elif isinstance(node, ast.Attribute):
            steps.append(('attr', node.attr))
        else:
            break
        node = node.value
    if isinstance(node, ast.Name) and steps and (roots is None or node.id in roots):
        return node.id, tuple(reversed(steps))
    return None


def calls(function):
    """What the views called in `function` are passed: [(callee, ident, root, steps)]. `callee` is the
    called view's function (or ANY), `ident` its `name=` or its place among the calls of that view,
    `root` the parameter or module name the value starts at and `steps` the items and attributes from it."""
    code = function.__code__
    found = TABLES.get(code)
    if found is not None:
        return found
    TABLES[code] = found = []
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    except (OSError, TypeError, SyntaxError, IndentationError):
        return found
    body = next((node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
    if body is None:
        return found
    scope = {**function.__globals__, **(inspect.getclosurevars(function).nonlocals if function.__closure__ else {})}
    from meltygui.core.rendering.gui_any import draw_any
    counts, unsure = {}, set()

    def callee(node):
        """The view a call's function names, ANY for draw_any, None for anything else."""
        names = []
        while isinstance(node, ast.Attribute):
            names.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name) or node.id not in scope:
            return None
        target = scope[node.id]
        for name in reversed(names):
            target = getattr(target, name, None)
        if target is draw_any:
            return ANY
        definition = getattr(target, '__gui_definition__', None)
        return definition[0] if definition is not None else None

    def visit(node, dynamic):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not body:
            return
        if isinstance(node, ast.Call):
            view = callee(node.func)
            if view is not None:
                keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                name = keywords.get('name')
                if isinstance(name, ast.Constant) and isinstance(name.value, str) and name.value:
                    ident = ('name', name.value)
                elif dynamic or 'key' in keywords or name is not None:
                    unsure.add(view)
                    ident = None
                else:
                    ident = ('at', counts.get(view, 0))
                    counts[view] = ident[1] + 1
                value = spelled(node.args[0], None) if node.args else None
                if ident is not None and value is not None:
                    found.append((view, ident, *value))
        dynamic = dynamic or isinstance(node, DYNAMIC)
        for child in ast.iter_child_nodes(node):
            visit(child, dynamic)

    visit(body, False)
    parameters = set(inspect.signature(function).parameters)
    # A root is a parameter, or a module level name that is not one of the function's own variables.
    local = set(code.co_varnames) - parameters
    found[:] = [entry for entry in found
                if not (entry[0] in unsure and entry[1][0] == 'at') and entry[2] not in local
                and (entry[2] in parameters or entry[2] in scope)]
    return found


class Called:
    """The locator of one running plain view: the views it called, each at the address of what it was passed."""

    def __init__(self, cache, node, function, table):
        self.cache, self.node, self.function, self.table = cache, node, function, table
        self.key, self.held = None, []         # the children `held` was read for; [(Address, child node)]

    def read(self):
        """[(Address, child)] for the children that a call of the table explains."""
        cache = self.cache
        children = cache.graph.info(self.node)['children']
        records, invocations = cache.records, cache.invocations
        mine = invocations.get(self.node)
        key = (tuple(children), id(mine[0]) if mine is not None else 0)
        if key == self.key:
            return self.held
        self.key, self.held = key, []
        named, placed, direct = {}, {}, {entry[0] for entry in self.table if entry[0] is not ANY}
        for child in children:
            record, invocation = records.get(child), invocations.get(child)
            if record is None or invocation is None:
                continue
            name = invocation[1].get('name')
            view = record[2] if record[2] in direct else ANY
            if name:
                named[(view, name)] = child
            else:
                placed.setdefault(view, []).append(child)
        if mine is None:
            return self.held
        parameters = inspect.signature(self.function).parameters
        first = next(iter(parameters), None)
        for view, (kind, ident), root, steps in self.table:
            child = named.get((view, ident)) if kind == 'name' else (
                placed[view][ident] if ident < len(placed.get(view, ())) else None)
            if child is None:
                continue
            try:
                if root == first:
                    value = mine[0]
                elif root in parameters:
                    value = mine[1][root] if root in mine[1] else getattr(cache.states[self.node], root)
                else:
                    value = self.function.__globals__[root]
                for step, key_ in steps[:-1]:
                    value = value[key_] if step == 'item' else getattr(value, key_)
            except Exception:
                continue           # the value is not there in this run: an empty or loading input
            self.held.append((Address(canonical(value), steps[-1][1]), child))
        return self.held

    def rect(self, child):
        graph = self.cache.graph
        x, y = graph.origin(child, self.node, True)
        _, _, width, height = graph.rect(child)
        return x, y, width, height

    def stamp(self):
        return tuple(self.rect(child) for _, child in self.read()), self.scroll()

    def layout(self):
        return tuple(self.rect(child) for _, child in self.read())

    def scroll(self):
        if self.cache.graph.is_scrollable(self.node):
            return tuple(self.cache.states[self.node].scroll_offset)
        return 0., 0.

    def reach(self):
        return 0.

    def scroll_to(self, y):
        pass

    def focus(self):
        return None

    def visible(self, margin):
        return [(address, self.rect(child)) for address, child in self.read()]

    def locate(self, address):
        for held, child in self.read():
            if held == address:
                return self.rect(child), True
        return None


def scan(links):
    """Give every plain view of the surface whose code says what its children show a `Called` locator.
    Looked at when views ran since the last look; a view that already says where things are is left alone."""
    cache = links.cache
    for node, (_, _, function) in cache.records.items():
        held = links.locators.get(node)
        if held is not None and (held.__class__ is not Called or held.function is function):
            continue
        module = getattr(function, '__module__', None) or ''
        if module.startswith(SKIP):
            continue
        table = calls(function)
        if table:
            links.locators[node] = Called(cache, node, function, table)
