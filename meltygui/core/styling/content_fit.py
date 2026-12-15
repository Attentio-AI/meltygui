"""A2, experimental layout for measured wraps and additive row heights.

Compile once beside the caller. Only the private drawing namespace sees new
dimensions. The original functions, input dictionaries and hard bounds stay put.
"""
import ast
import linecache
from types import FunctionType

from meltygui import imgui


def names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def calls(node):
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


def verb(call):
    return getattr(call.func, 'attr', getattr(call.func, 'id', ''))


def targets(tree):
    # A scalar label height needs measured width and a label on the same fill.
    labels, line, measured, wraps = {}, set(), set(), set()
    rows = {}
    helpers = {}
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        sites = calls(node)
        ops = {verb(site) for site in sites}
        helpers[node.name] = ops
        wrapped = 'calc_text_size' in ops and any(k.arg == 'wrap_width' for s in sites for k in s.keywords)
        if wrapped and ({'add_rect_filled', 'text_wrapped'} <= ops or any(
                isinstance(n, ast.Return) and n.value and 'calc_text_size' in {verb(c) for c in calls(n.value)}
                for n in node.body)):
            wraps.add(node.name)
        if {'add_text', 'calc_text_size', 'add_rect_filled'} <= ops:
            for site in sites:
                if verb(site) != 'add_rect_filled' or len(site.args) < 4:
                    continue
                y, bottom = site.args[1], site.args[3]
                if (isinstance(bottom, ast.BinOp) and isinstance(bottom.op, ast.Add)
                        and isinstance(bottom.right, ast.Name) and ast.dump(y) == ast.dump(bottom.left)):
                    labels[bottom.right.id] = node.name
                    measured.add(node.name)
        for site in sites:
            if verb(site) in ('selectable', 'invisible_button') and site.args and isinstance(site.args[-1], ast.Name):
                ys = [n.args[1] for n in sites if verb(n) == 'add_text' and len(n.args) >= 2]
                if len(ys) > 1:
                    line.update(set.union(*map(names, ys)) - set.intersection(*map(names, ys)))
                rows[site.args[-1].id] = node.name
    wraps = {fn for fn in wraps if 'add_rect_filled' in helpers[fn] or any(
        {fn, 'begin_child', 'text_wrapped'} <= ops for ops in helpers.values())}
    for fn in tuple(measured):
        measured.update(child for child in helpers[fn] if 'calc_text_size' in helpers.get(child, ())
                        and 'add_text' not in helpers[child])
    heights = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.targets[0], ast.Name):
            continue
        key = node.targets[0].id
        if key not in rows or not names(node.value).intersection(labels):
            continue
        # Limit the replay to pure, additive dimension formulae.
        if all(isinstance(n, (ast.Name, ast.Load, ast.BinOp, ast.Add, ast.Mult, ast.Constant))
               for n in ast.walk(node.value)):
            heights[key] = node.value
    terms = set().union(*(names(expr) for expr in heights.values()))
    return wraps, measured, heights, terms.intersection(line), terms.intersection(labels)


def amount(expr, values):
    if isinstance(expr, ast.Name):
        return values[expr.id]
    if isinstance(expr, ast.Constant):
        return expr.value
    a, b = amount(expr.left, values), amount(expr.right, values)
    return a + b if isinstance(expr.op, ast.Add) else a * b

class Measure:
    def __init__(self, api, labels, grow):
        self.api = api
        self.labels = labels
        self.grow = grow

    def __getattr__(self, name):
        return getattr(self.api, name)

    def calc_text_size(self, text, hide_text_after_double_hash=False, wrap_width=-1.0):
        if hide_text_after_double_hash or not (wrap_width > 0 or self.labels):
            return self.api.calc_text_size(text, hide_text_after_double_hash, wrap_width)
        x, y = imgui.get_cursor_screen_pos()
        size = imgui.core._fit_text(text, wrap_width, 1, x + 1, y + 1)[0]
        if self.grow:
            original = self.api.calc_text_size(text, wrap_width=wrap_width)
            if size.y < original.y:
                return original
        return size


class Fit:
    def __init__(self, draw, grow_only=False):
        self.draw = draw
        self.code = draw.__code__
        self.grow = grow_only
        self.original = draw.__globals__
        self.ns = self.original.copy()
        tree = ast.parse(''.join(linecache.getlines(draw.__code__.co_filename)))
        wraps, labels, self.heights, self.lines, self.tags = targets(tree)
        self.enabled = (bool(wraps or self.heights) and hasattr(imgui.core, '_fit_text')
                        and 'imgui' in self.original and self.original.get(draw.__name__) is draw
                        and all(type(self.original.get(key)) in (int, float)
                                for expr in self.heights.values() for key in names(expr)))
        self.copies = {}
        if not self.enabled:
            return
        # A helper can measure one level before painting. Leave unrelated measurements alone.
        self.private = []
        for name, fn in self.original.items():
            if type(fn) is not FunctionType or fn.__globals__ is not self.original:
                continue
            scope = self.ns
            if name in wraps or name in labels:
                scope = self.ns.copy()
                self.private.append((scope, Measure(self.original['imgui'], name in labels, self.grow)))
            copy = FunctionType(fn.__code__, scope, fn.__name__, fn.__defaults__, fn.__closure__)
            copy.__kwdefaults__ = fn.__kwdefaults__
            self.copies[name] = copy

    def __call__(self, *args, **kw):
        if not self.enabled:
            return self.draw(*args, **kw)
        x, y = imgui.get_cursor_screen_pos()
        if imgui.core._fit_text('', -1, 0, x + 1, y + 1)[2] < 0:
            return self.draw(*args, **kw)
        self.ns.update(self.original)
        self.ns.update(self.copies)
        if self.heights:
            for fills, terms in enumerate((self.lines, self.tags)):
                _, written, _, _, drawn = imgui.core._fit_text('', -1, fills, x + 1, y + 1)
                delta = drawn - written
                if self.grow:
                    delta = max(0, delta)
                for name in terms:
                    self.ns[name] = max(1, self.original[name] + delta)
            for name, formula in self.heights.items():
                self.ns[name] = amount(formula, self.ns)
        for scope, api in self.private:
            scope.update(self.ns)
            scope['imgui'] = api
        return self.copies[self.draw.__name__](*args, **kw)
