"""What the running process knows about code, for the editor (`model/editor_model.py`, `editor/suggest.py`).

    _Collector().run(tree)                  # scopes, bindings and attribute chains of a parsed text
    _walk_chain(_LiveCtx(module, declared), scope, base, attrs)    # a missing attribute on a live module
    _live_spec(callable, name)              # the parameters a live callable takes (C/Cython: its doc line)
    _suggest_import_for_path(name, path)    # the import statements that would bind `name`
    project_importables()                   # every name an import could bring, for completion

Every rule errs on SILENCE: a missed problem beats a false alarm in an editor
that flags while you type. Chains only walk through module objects, never
arbitrary instances; a module with a PEP 562 `__getattr__` is never judged.
Name resolution follows Python's rule (local, enclosing function scopes,
module, builtins) plus the LIVE module's namespace when the path maps to an
entry in sys.modules (`_module_for`).
"""

import ast
import builtins
import inspect
import os
import sys
import types


_MISS = object()


class _Scope:

    def __init__(self, kind, parent):
        self.kind = kind            # 'module' | 'function' | 'class' | 'comp'
        self.parent = parent
        self.binds = set()          # every name bound somewhere in this scope
        self.import_binds = set()   # names bound by an import statement
        self.other_binds = set()    # names bound by anything else
        self.loads = []             # (name, lineno) Name loads made in this scope
        self.global_names = set()   # names declared `global` here

    def bind(self, name, is_import=False):
        self.binds.add(name)
        (self.import_binds if is_import else self.other_binds).add(name)


def _unwind_chain(node):
    """node and its .value ancestry as (base Name, [(attr, node)…]) when the
    whole chain is Name.attr.attr…, else (None, None)."""
    attrs = []
    cur = node
    while isinstance(cur, ast.Attribute):
        attrs.append((cur.attr, cur))
        cur = cur.value
    if isinstance(cur, ast.Name) and isinstance(cur.ctx, ast.Load):
        attrs.reverse()
        return cur, attrs
    return None, None


def _handler_catches(handler_type, names):
    if handler_type is None:
        return True                                  # bare except
    if isinstance(handler_type, ast.Tuple):
        return any(_handler_catches(e, names) for e in handler_type.elts)
    return isinstance(handler_type, ast.Name) and handler_type.id in names


def _analysis_checkpoint():
    """Let a frame draw between bounded pieces of background analysis."""
    from meltygui.core.windowing.glfw_utils import park
    park()      # nothing on the render thread


def _parse_for_analysis(text):
    _analysis_checkpoint()
    result = ast.parse(text)
    _analysis_checkpoint()
    return result


class _Collector:
    """One pass over the tree building the scope graph + the check worklists."""

    def __init__(self):
        self._visited = 0
        self.module = _Scope("module", None)
        self.scopes = [self.module]
        self.calls = []             # (Call node, scope, type_guarded)
        self.attr_chains = []       # (base Name node, [(attr, node)...], scope, guarded)
        self.declared_attrs = set() # dotted paths the buffer itself makes visible:
                                    # `import a.b` / `from a.b import c` / `a.b = ...`
        self.star_import = False
        self.star_modules = []      # `from X import *` source module names
        self._name_guard = 0        # >0 inside try guarded by except NameError
        self._type_guard = 0        # >0 inside try guarded by except TypeError/AttributeError

    def run(self, tree):
        self._body(tree.body, self.module)

    def __del__(self):
        # The scope graph is cyclic: child.parent points up while the
        # collector's scopes and chains hold ast nodes, so every pass left the
        # ENTIRE parsed tree as cyclic garbage that only a full gc pass could reclaim (the
        # gc profile of this session's boot collect: 680k objects, ~all ast.*
        # nodes + their __dict__/body lists). Collectors are function-local
        # everywhere, so cut the up-edges here and the tree frees by refcount
        # the moment the pass returns.
        for s in self.scopes:
            s.parent = None

    # ── plumbing ────────────────────────────────────────────────────────────
    def _new_scope(self, kind, parent):
        s = _Scope(kind, parent)
        self.scopes.append(s)
        return s

    def _body(self, stmts, scope):
        for stmt in stmts:
            self._visit(stmt, scope)

    def _visit(self, node, scope):
        self._visited += 1
        if self._visited % 128 == 0:
            _analysis_checkpoint()
        meth = getattr(self, "_v_" + type(node).__name__, None)
        if meth is not None:
            meth(node, scope)
            return
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)

    # ── scope makers ────────────────────────────────────────────────────────
    def _function(self, node, scope, name=None):
        if name is not None:
            scope.bind(name)
        for dec in getattr(node, "decorator_list", []):
            self._visit(dec, scope)
        a = node.args
        for default in list(a.defaults) + [d for d in a.kw_defaults if d is not None]:
            self._visit(default, scope)
        # node.returns / arg annotations deliberately not handled (see above).
        child = self._new_scope("function", scope)
        all_args = list(a.posonlyargs) + list(a.args) + list(a.kwonlyargs)
        for arg in all_args:
            child.bind(arg.arg)
        for var in (a.vararg, a.kwarg):
            if var is not None:
                child.bind(var.arg)
        body = node.body if isinstance(node.body, list) else [node.body]
        self._body(body, child)

    def _v_FunctionDef(self, node, scope):
        self._function(node, scope, name=node.name)

    def _v_AsyncFunctionDef(self, node, scope):
        self._function(node, scope, name=node.name)

    def _v_Lambda(self, node, scope):
        self._function(node, scope)

    def _v_ClassDef(self, node, scope):
        scope.bind(node.name)
        for dec in node.decorator_list:
            self._visit(dec, scope)
        for base in list(node.bases) + list(node.keywords):
            self._visit(base, scope)
        child = self._new_scope("class", scope)
        self._body(node.body, child)

    def _comp(self, node, scope):
        child = self._new_scope("comp", scope)
        first = True
        for gen in node.generators:
            self._visit(gen.iter, scope if first else child)
            first = False
            self._visit(gen.target, child)
            for cond in gen.ifs:
                self._visit(cond, child)
        for field in ("elt", "key", "value"):
            sub = getattr(node, field, None)
            if sub is not None:
                self._visit(sub, child)

    _v_ListComp = _v_SetComp = _v_GeneratorExp = _v_DictComp = _comp

    def _try(self, node, scope):
        # Code in a guarded try body is PROBING - that's the handled case, not
        # a bug. except NameError guards the name pass; except TypeError /
        # AttributeError guard the signature / missing-attr pass. The broad
        # handlers guard everything.
        broad = ("Exception", "BaseException")
        name_guarded = any(_handler_catches(h.type, ("NameError",) + broad)
                           for h in node.handlers)
        type_guarded = any(_handler_catches(h.type, ("TypeError", "AttributeError") + broad)
                           for h in node.handlers)
        self._name_guard += name_guarded
        self._type_guard += type_guarded
        self._body(node.body, scope)
        self._name_guard -= name_guarded
        self._type_guard -= type_guarded
        for h in node.handlers:
            self._visit(h, scope)
        self._body(node.orelse, scope)
        self._body(node.finalbody, scope)

    _v_Try = _v_TryStar = _try

    # ── binders and loads ─────────────────────────────────────────────────────
    def _v_Name(self, node, scope):
        if isinstance(node.ctx, ast.Load):
            if not self._name_guard:
                scope.loads.append((node.id, node.lineno))
        else:
            scope.bind(node.id)
            if node.id in scope.global_names:
                self.module.bind(node.id)

    def _v_Global(self, node, scope):
        scope.global_names.update(node.names)
        for name in node.names:
            # Permissive both ways: resolvable here, and at module level (this
            # function may be the module-level name's only definer).
            scope.bind(name)
            self.module.bind(name)

    def _v_Nonlocal(self, node, scope):
        # compile() already rejected a nonlocal with no enclosing binding.
        for name in node.names:
            scope.bind(name)

    def _v_Import(self, node, scope):
        for alias in node.names:
            scope.bind(alias.asname or alias.name.partition(".")[0],
                       is_import=True)
            # `import a.b.c` guarantees a.b and a.b.c exist as attributes.
            parts = alias.name.split(".")
            for i in range(1, len(parts) + 1):
                self.declared_attrs.add(".".join(parts[:i]))

    def _v_ImportFrom(self, node, scope):
        if node.module and not node.level:
            parts = node.module.split(".")
            for i in range(1, len(parts) + 1):
                self.declared_attrs.add(".".join(parts[:i]))
        for alias in node.names:
            if alias.name == "*":
                self.star_import = True
                # Which module the * came from (None for relative imports) -
                # _module_text_binds resolves the export list through the
                # LIVE module so a star import doesn't force the whole
                # binds answer to "unknowable".
                self.star_modules.append(node.module if not node.level else None)
            else:
                scope.bind(alias.asname or alias.name, is_import=True)
                if node.module and not node.level:
                    # `from a.b import c` makes c an attribute of a.b too.
                    self.declared_attrs.add(f"{node.module}.{alias.name}")

    def _v_ExceptHandler(self, node, scope):
        if node.name:
            scope.bind(node.name)
        if node.type is not None:
            self._visit(node.type, scope)
        self._body(node.body, scope)

    def _v_NamedExpr(self, node, scope):
        # A walrus binds in the nearest enclosing non-comprehension scope; bind
        # in the comp scope too so later use inside the same comp resolves.
        target = scope
        while target.kind == "comp":
            target = target.parent
        target.bind(node.target.id)
        if scope is not target:
            scope.bind(node.target.id)
        self._visit(node.value, scope)

    def _v_AnnAssign(self, node, scope):
        self._visit(node.target, scope)   # binds (Store ctx)
        if node.value is not None:
            self._visit(node.value, scope)
        # node.annotation deliberately ignored.

    def _v_MatchAs(self, node, scope):
        if node.name:
            scope.bind(node.name)
        if node.pattern is not None:
            self._visit(node.pattern, scope)

    def _v_MatchStar(self, node, scope):
        if node.name:
            scope.bind(node.name)

    def _v_MatchMapping(self, node, scope):
        if node.rest:
            scope.bind(node.rest)
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)

    def _v_TypeAlias(self, node, scope):  # py3.12 `type X = ...` - annotation-like
        if isinstance(node.name, ast.Name):
            scope.bind(node.name.id)

    def _v_Call(self, node, scope):
        self.calls.append((node, scope, self._type_guard > 0))
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)

    def _v_Attribute(self, node, scope):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            # `obj.flag = True` makes the attr exist at runtime - declare the
            # whole dotted path so a later LOAD of it doesn't flag as missing.
            base, attrs = _unwind_chain(node.value)
            if base is not None:
                self.declared_attrs.add(
                    ".".join([base.id] + [a for a, _ in attrs] + [node.attr]))
            self._visit(node.value, scope)
            return
        base, attrs = _unwind_chain(node)
        if base is not None:
            self.attr_chains.append(
                (base, attrs, scope, self._name_guard > 0 or self._type_guard > 0))
            # We don't recurse into the chain, so record the base node here.
            if not self._name_guard:
                scope.loads.append((base.id, base.lineno))
            return
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)

    def _v_Compare(self, node, scope):
        # `'name' in globals()` is a deliberate is-it-re-bound-yet guard
        # (latent_descent's server hooks). Treat the tested name as module-bound
        # so the guarded load it gates doesn't flag.
        if (len(node.ops) == 1 and isinstance(node.ops[0], ast.In)
                and isinstance(node.left, ast.Constant)
                and isinstance(node.left.value, str)
                and node.left.value.isidentifier()
                and isinstance(node.comparators[0], ast.Call)
                and isinstance(node.comparators[0].func, ast.Name)
                and node.comparators[0].func.id in ("globals", "locals", "vars", "dir")):
            self.module.bind(node.left.value)
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)


# ── name resolution ──────────────────────────────────────────────────────────

def _resolves(scope, name):
    """Python's lookup rule: own scope, then enclosing scopes SKIPPING class
    scopes (a class body is invisible to the functions nested inside it)."""
    own = True
    s = scope
    while s is not None:
        if (own or s.kind != "class") and name in s.binds:
            return True
        own = False
        s = s.parent
    return False


def _binding_scope(scope, name):
    """The scope whose binding a load of `name` would see, or None."""
    own = True
    s = scope
    while s is not None:
        if (own or s.kind != "class") and name in s.binds:
            return s
        own = False
        s = s.parent
    return None


# ── call-signature matching ──────────────────────────────────────────────

class _Spec:
    """One callable's parameters, however we learned them (buffer ast,
    inspect.signature, or a Cython embedsignature doc line)."""

    def __init__(self):
        self.named = []             # positional(-or-keyword) names, in order
        self.n_posonly = 0          # leading slice of `named` not passable by kw
        self.required = set()       # names with no default (positional + kwonly)
        self.kwonly = []
        self.kw_required = set()
        self.has_var_pos = False
        self.has_var_kw = False
        self.types = {}             # name -> 'float'|'int'|'str'|'bool', only
                                    # where known (doc C type / annotation)


def _spec_from_signature(sig):
    P = inspect.Parameter
    spec = _Spec()
    for p in sig.parameters.values():
        ann = p.annotation
        if isinstance(ann, type) and ann.__name__ in _CHECKED_TYPES:
            spec.types[p.name] = ann.__name__
        elif isinstance(ann, str) and ann in _CHECKED_TYPES:
            spec.types[p.name] = ann
        if p.kind in (P.POSITIONAL_ONLY, P.POSITIONAL_OR_KEYWORD):
            spec.named.append(p.name)
            if p.kind == P.POSITIONAL_ONLY:
                spec.n_posonly = len(spec.named)
            if p.default is P.empty:
                spec.required.add(p.name)
        elif p.kind == P.KEYWORD_ONLY:
            spec.kwonly.append(p.name)
            if p.default is P.empty:
                spec.kw_required.add(p.name)
                spec.required.add(p.name)
        elif p.kind == P.VAR_POSITIONAL:
            spec.has_var_pos = True
        elif p.kind == P.VAR_KEYWORD:
            spec.has_var_kw = True
    return spec


def _split_top_level(text):
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


def _spec_from_doc(fname, doc):
    """Cython embedsignature fallback: pyimgui-style C functions raise on
    inspect.signature but lead their docstring with `dummy(width, height)` /
    `arrow_button(str label, ImGuiDir direction=DIRECTION_NONE)`. Parse that
    line into a spec; param tokens may carry a C type prefix (drop it). Anything
    that doesn't look exactly like a signature line → None (no check)."""
    if not doc:
        return None
    lines = doc.strip().split("\n")
    line = lines[0].strip()
    # The doc line may sign itself with an ALIAS TARGET's name - pyimgui's
    # set_cursor_position shares set_cursor_pos's doc ("set_cursor_pos(
    # local_position)") - so accept any identifier-headed signature line and use
    # ITS name for the overload scan; `fname` stays the alias's spelling for
    # messages. Prose first lines fail the identifier/paren test here or the
    # strict per-piece validation below.
    docname = line.partition("(")[0].strip()
    if not docname.isidentifier() or not line.startswith(docname + "("):
        return None
    # Polymorphic callables document each overload on its own line - bare
    # ("slice(stop)" / "slice(start, stop[, step])") or directive-marked the way
    # torch does (".. function:: mean(input, dim, ...)"). The first line alone
    # is a lie, so any bare overload line disqualifies the whole fallback.
    for more in lines[1:]:
        more = more.strip()
        for marker in (".. function::", ".. method::"):
            if more.startswith(marker):
                more = more[len(marker):].strip()
        if more.startswith(docname + "("):
            return None
    # Take exactly the BALANCED paren group after the name - torch-style lines
    # carry a return annotation after it ("sort(input, ...) -> (Tensor,
    # LongTensor)") that must not leak into the spec.
    head = line[len(docname):]
    inner = tail = None
    depth = 0
    for i, ch in enumerate(head):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                inner = head[1:i].strip()
                tail = head[i + 1:].strip()
                break
    if inner is None or (tail and not tail.startswith("->")):
        return None
    spec = _Spec()
    if not inner:
        return spec
    kwonly = False
    for piece in _split_top_level(inner):
        piece = piece.strip()
        if not piece or piece == "...":
            return None             # can't check a partial signature
        if piece == "/":
            spec.n_posonly = len(spec.named)
            continue
        if piece == "*":
            kwonly = True
            continue
        if piece.startswith("**"):
            spec.has_var_kw = True
            continue
        if piece.startswith("*"):
            # Native docstrings use variadic notation for overload families,
            # not necessarily Python binding rules: torch.rand(*size) also
            # accepts size=(...). Without a real signature we cannot safely
            # reject keywords or infer collisions/required arguments.
            return None
        name_part = piece.split("=", 1)[0].strip()
        tokens = name_part.split()
        pname = tokens[-1] if tokens else ""
        if not pname.isidentifier():
            return None
        if len(tokens) >= 2:
            # C type prefix ("float position") - convert the ones the literal
            # type check knows; unknown types simply aren't checked.
            t = _DOC_TYPE_MAP.get(tokens[-2].lstrip("*"))
            if t is not None:
                spec.types[pname] = t
        has_default = "=" in piece
        if kwonly:
            spec.kwonly.append(pname)
            if not has_default:
                spec.kw_required.add(pname)
                spec.required.add(pname)
        else:
            # A required positional AFTER a default one is illegal in real
            # Python - the doc line is describing overload shorthand (torch's
            # "arange(start=0, end, step=1)"), not a signature. Trust nothing.
            if not has_default and any(n not in spec.required for n in spec.named):
                return None
            spec.named.append(pname)
            if not has_default:
                spec.required.add(pname)
    return spec


def _match_spec(fname, spec, call):
    """One mismatch message, or None. Mirrors CPython's binding rules but
    checks only what the call makes knowable: *args in the call hides
    positional counts, ** hides keyword coverage."""
    # A *splat normally makes the positional count unknowable - EXCEPT a
    # literal tuple/list (`f(*(0, 0))`), whose count is right there.
    star_args = False
    npos = 0
    for x in call.args:
        if isinstance(x, ast.Starred):
            v = x.value
            if (isinstance(v, (ast.Tuple, ast.List))
                    and not any(isinstance(e, ast.Starred) for e in v.elts)):
                npos += len(v.elts)
            else:
                star_args = True
        else:
            npos += 1
    kw_expand = any(k.arg is None for k in call.keywords)
    kw_names = [k.arg for k in call.keywords if k.arg is not None]

    if not spec.has_var_kw:
        allowed = set(spec.named[spec.n_posonly:]) | set(spec.kwonly)
        for k in kw_names:
            if k not in allowed:
                return f"{fname}() got an unexpected keyword argument '{k}'"

    if star_args:
        return None                 # positional count unknowable from here on

    if npos > len(spec.named) and not spec.has_var_pos:
        plural = "s" if len(spec.named) != 1 else ""
        return (f"{fname}() takes {len(spec.named)} positional argument{plural} "
                f"but {npos} were given")

    consumed = set(spec.named[:npos])
    for k in kw_names:
        if k in consumed:
            return f"{fname}() got multiple values for argument '{k}'"

    if not kw_expand:
        kw_set = set(kw_names)
        missing = [p for i, p in enumerate(spec.named)
                   if i >= npos and p in spec.required and p not in kw_set]
        missing += [k for k in spec.kwonly if k in spec.kw_required and k not in kw_set]
        if missing:
            listed = ", ".join(f"'{m}'" for m in missing)
            plural = "s" if len(missing) != 1 else ""
            return f"{fname}() missing required argument{plural}: {listed}"
    return _literal_type_mismatch(fname, spec, call)


# Declared param types the literal check knows, and the literal types each
# accepts. Deliberately narrower than Python's coercion rules: bool→float is
# LEGAL at runtime (bool is an int) but `same_line(False)` is a bug every
# time it's written, so numeric params reject bool literals. None literals
# are never checked (Optional params are indistinguishable statically).
_CHECKED_TYPES = frozenset({"float", "int", "str", "bool"})
_TYPE_ACCEPTS = {
    "float": ("float", "int"),
    "int": ("int",),
    "str": ("str",),
    "bool": ("bool",),
}
# Doc C-type spellings → the checked type they mean; anything else unchecked.
_DOC_TYPE_MAP = {
    "float": "float", "double": "float",
    "int": "int", "long": "int", "short": "int", "unsigned": "int",
    "size_t": "int", "Py_ssize_t": "int",
    "bool": "bool", "bint": "bool",
    "str": "str", "string": "str",
}


def _literal_arg_type(node):
    """'bool'/'int'/'float'/'str' when the argument is that LITERAL (unary
    +/- kept for numbers), else None — expressions, names, calls and None
    literals are never type-checked."""
    if isinstance(node, ast.Constant):
        v = node.value
        if v is True or v is False:
            return "bool"           # before int - bool subclasses int
        if isinstance(v, float):
            return "float"
        if isinstance(v, int):
            return "int"
        if isinstance(v, str):
            return "str"
        return None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        t = _literal_arg_type(node.operand)
        return t if t in ("int", "float") else None
    return None


def _literal_type_mismatch(fname, spec, call):
    """A wrong-TYPE message for a LITERAL argument against a DECLARED param
    type (doc C type or float/int/str/bool annotation), or None. Runs last in
    _match_spec, so the call already binds; only (declared, literal) pairs
    the tables above know are judged — everything else is silence."""
    if not spec.types:
        return None
    try:
        from meltygui.core.runtime.toggles import Toggles
        if not Toggles.TextEditor.lint_literal_types:
            return None
    except Exception:
        pass
    flat = []                       # positional args incl. any splats
    for x in call.args:
        if isinstance(x, ast.Starred):
            flat.extend(x.value.elts)   # unknowable splats bailed earlier
        else:
            flat.append(x)
    pairs = list(zip(spec.named, flat))
    pairs += [(k.arg, k.value) for k in call.keywords
              if k.arg is not None and k.arg in spec.types]
    for pname, node in pairs:
        want = spec.types.get(pname)
        if want is None:
            continue
        got = _literal_arg_type(node)
        if got is None or got in _TYPE_ACCEPTS[want]:
            continue
        if want == "int" and got == "float":
            # An INTEGRAL float literal (drag_int(min_value=0.0)) coerces
            # losslessly and is common working code - only a fractional
            # literal (2.5) is provably wrong.
            try:
                v = ast.literal_eval(node)
            except Exception:
                continue
            if isinstance(v, float) and v.is_integer():
                continue
        return f"{fname}() expected {want} for '{pname}', got {got}"
    return None


# ── live-module resolution ───────────────────────────────────────────────────

class _LiveCtx:

    def __init__(self, module, declared):
        try:
            self.ns = dict(vars(module)) if module is not None else None
        except TypeError:
            self.ns = None
        self.declared = declared


def _module_for(path):
    """The live module object whose __file__ is `path`, or None — covers
    hotswap/exec-injected globals no static binding accounts for. The same
    file can appear in sys.modules under SEVERAL names (the studio holds both
    `src.lsd...` and `lsd...` aliases, one of them a barely-initialized stub) —
    take the match with the richest namespace, that's the one that actually
    ran."""
    if not path:
        return None
    target = str(path)
    try:
        target_real = os.path.realpath(target)
    except OSError:
        target_real = target
    best = None
    best_size = -1
    for mod in list(sys.modules.values()):
        f = getattr(mod, "__file__", None)
        if f is not None and (f == target or f == target_real):
            try:
                size = len(vars(mod))
            except TypeError:
                continue
            if size > best_size:
                best, best_size = mod, size
    return best


def _import_only(scope, name):
    """True when the binding a load would see comes ONLY from import statements
    — the one case where the live module's value for the name is trustworthy
    (an assignment/def in the buffer may not match the running process yet)."""
    s = _binding_scope(scope, name)
    return (s is not None and name in s.import_binds
            and name not in s.other_binds)


def _resolve_live_base(ctx, scope, name):
    if ctx.ns is None or not _import_only(scope, name):
        return _MISS
    return ctx.ns.get(name, _MISS)


def _walk_chain(ctx, scope, base, attrs):
    """Resolve base.attr.attr… through LIVE objects. Returns (object, report):
    object is _MISS when unresolvable, report is a (line, msg) missing-attr
    finding. Only ever steps through MODULE objects — instances can hide
    anything behind descriptors/__getattr__, so we stop (silently) at them
    unless they're the final resolved value."""
    obj = _resolve_live_base(ctx, scope, base.id)
    if obj is _MISS:
        return _MISS, None
    dotted = base.id
    for attr, node in attrs:
        if not isinstance(obj, types.ModuleType):
            return _MISS, None
        dotted += "." + attr
        nxt = inspect.getattr_static(obj, attr, _MISS)
        if nxt is _MISS:
            if dotted in ctx.declared or "__getattr__" in vars(obj):
                return _MISS, None  # buffer imports/assigns it, or lazy module
            return _MISS, (node.lineno,
                           f"module '{obj.__name__}' has no attribute '{attr}'")
        obj = nxt
    return obj, None


def _is_cython_function(obj):
    """Cython 3 compiles `def` to its own function type (introspectable, unlike
    Cython 0.29's builtin functions); the embedded doc signature still carries
    the C types."""
    return type(obj).__name__ == "cython_function_or_method"


def _live_spec(obj, fname):
    if hasattr(obj, "__wrapped__"):
        return None                 # a wrapper (`@gui`) may fill arguments of its own
    if _is_cython_function(obj):
        spec = _spec_from_doc(fname, getattr(obj, "__doc__", None))
        if spec is not None:
            return spec
    try:
        return _spec_from_signature(inspect.signature(obj))
    except (ValueError, TypeError):
        # C/Cython callable hiding its signature - pyimgui embeds it in the
        # docstring's first line instead. Real function objects only: a
        # callable INSTANCE hiding its signature (PyOpenGL's glDrawBuffers
        # wrapper) documents C args that parse into the wrong arity.
        if not isinstance(obj, (types.BuiltinFunctionType, types.MethodType)):
            return None
        return _spec_from_doc(fname, getattr(obj, "__doc__", None))


def _check_call_live(ctx, call, scope):
    """Signature check against the LIVE object a call resolves to: a bare
    import-bound name, a builtin, or a dotted module-attribute chain."""
    func = call.func
    obj, fname = _MISS, None
    if isinstance(func, ast.Name):
        fname = func.id
        obj = _resolve_live_base(ctx, scope, fname)
        if obj is _MISS and not _resolves(scope, fname):
            obj = getattr(builtins, fname, _MISS)   # len(), isinstance(x), ...
    elif isinstance(func, ast.Attribute):
        base, attrs = _unwind_chain(func)
        if base is not None:
            obj, _ = _walk_chain(ctx, scope, base, attrs)
            fname = attrs[-1][0]
    if obj is _MISS or not callable(obj):
        return None
    spec = _object_spec(obj, fname)
    return _match_spec(fname, spec, call) if spec is not None else None


# ── import suggestions - a SEPARATE channel from errors ─────────────────────
#
# These are what the editor's quick-fix reads ({line: [statements]},
# built by collect_import_suggestions below), never encoded into error
# messages: an error describes what's wrong ("expected NAME", "name 'json' is
# not defined") whereas suggestions propose a fix, and the two travel side by
# side through the chain payload (`lint` vs `imports`).

# How many candidate statements a symbol gets (the editor shows them in a
# dropdown; past a handful they're meaningless, their choice).
_MAX_IMPORT_CANDIDATES = 4

_import_suggestion_cache = {}   # name -> [import statements] (possibly empty)


def _suggest_import(name):
    """The import statements that would bind `name`, best-ranked first — []
    when nothing importable answers to it (then it's just a typo/unassigned
    variable).

    Three probes, cheapest first, results cached per name:
      * `name` is a top-level module already loaded in this process
      * other LIVE modules bind `name` — to a module (`np` → numpy ⇒
        `import numpy as np`) or to an object its defining module really
        exports (`Path` ⇒ `from pathlib import Path`); candidates rank by how
        many live modules vote for them
      * `name` is an importable-but-not-yet-loaded module (find_spec — path
        search only, nothing executes)
    """
    if name in _import_suggestion_cache:
        return _import_suggestion_cache[name]
    stmts = []
    if name in sys.modules and "." not in name:
        stmts.append(f"import {name}")
    votes = {}
    for mod in list(sys.modules.values()):
        try:
            obj = vars(mod).get(name, _MISS)
        except TypeError:
            continue
        if obj is _MISS:
            continue
        if isinstance(obj, types.ModuleType):
            top = obj.__name__
            if top.endswith("." + name) and (stmts
                                             or top == f"{getattr(mod, '__name__', '')}.{name}"):
                # A nested `*.json`-style module, either the binder's own
                # submodule attribute (datasets.utils.json - not an alias
                # vote), or trumped by the exact top-level module when one
                # exists (`import json` beats any wrapper of it).
                continue
            cand = (f"import {top}" if top == name
                    else f"import {top} as {name}")
        else:
            owner = getattr(obj, "__module__", None)
            owner_mod = sys.modules.get(owner) if owner else None
            if (owner_mod is None
                    or getattr(owner_mod, name, _MISS) is not obj):
                continue            # not really importable as `name` from there
            cand = f"from {owner} import {name}"
        votes[cand] = votes.get(cand, 0) + 1
    for cand, _n in sorted(votes.items(), key=lambda kv: -kv[1]):
        if cand not in stmts:
            stmts.append(cand)
    if not stmts:
        import importlib.util
        try:
            if "." not in name and importlib.util.find_spec(name) is not None:
                stmts.append(f"import {name}")
        except Exception:
            pass
    stmts = stmts[:_MAX_IMPORT_CANDIDATES]
    _import_suggestion_cache[name] = stmts
    return stmts


_project_import_suggestion_cache = {}


def _suggest_import_for_path(name, path, cached_only=False):
    if path is None:
        return _import_suggestion_cache.get(name) if cached_only else _suggest_import(name)
    key = (str(path), name)
    if cached_only:
        return _project_import_suggestion_cache.get(key)
    from meltygui.core.runtime.extensions import get
    provider = get('source_imports')
    statements = provider(name, path) if provider else _suggest_import(name)
    _project_import_suggestion_cache[key] = statements[:_MAX_IMPORT_CANDIDATES]
    return _project_import_suggestion_cache[key]


_project_importables_cache = None   # (src_module_count, rows, stmts, loaded module count)


def project_importables():
    """(rows, stmts) for the completion popup's import shortcuts: `rows` is a
    sorted [(name, "auto_import")] list of the main package's top-level classes
    and modules, `stmts` maps each name to the import statement that binds it
    (`DrawState` → `from src.…draw_state import DrawState`, `draw_state` →
    `from src.…core_model import draw_state`). Only the canonical `src.`
    module identities are scanned (the bare `lsd.` aliases of the same files
    would spell imports the project doesn't use). Classes win a name collision
    with a module. Cached; rebuilt when the number of loaded src. modules
    changes (imports only ever add modules mid-session)."""
    global _project_importables_cache
    # (Asked once per word typed, on the render thread: no module came or went, nothing is looked at.)
    if _project_importables_cache is not None and _project_importables_cache[3] == len(sys.modules):
        return _project_importables_cache[1], _project_importables_cache[2]
    from meltygui.code.fileref import is_editable_source
    src_mods = {n: m for n, m in list(sys.modules.items())
                if m is not None and getattr(m, "__file__", None)
                and is_editable_source(m.__file__)}
    stamp = len(src_mods)
    if (_project_importables_cache is not None
            and _project_importables_cache[0] == stamp):
        _project_importables_cache = (*_project_importables_cache[:3], len(sys.modules))
        return _project_importables_cache[1], _project_importables_cache[2]
    stmts = {}
    for mod_name in sorted(src_mods):
        mod = src_mods[mod_name]
        try:
            ns = vars(mod)
        except TypeError:
            continue
        for attr, obj in list(ns.items()):
            if (not attr.startswith("_") and isinstance(obj, type)
                    and getattr(obj, "__module__", None) == mod_name):
                stmts.setdefault(attr, f"from {mod_name} import {attr}")
    for mod_name in sorted(src_mods):
        parent, _, base = mod_name.rpartition(".")
        if parent and not base.startswith("_"):
            stmts.setdefault(base, f"from {parent} import {base}")
    rows = [(n, "auto_import") for n in sorted(stmts)]
    _project_importables_cache = (stamp, rows, stmts, len(sys.modules))
    return rows, stmts


def _object_spec(obj, fname):
    """The spec a call to `obj` checks against: live introspection."""
    return _live_spec(obj, fname)
