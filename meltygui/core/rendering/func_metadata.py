"""Live type and member information for the native editor.

Record values when instrumented code runs. Look up members by the function
and local name so completion can use the observed type without holding the value.
"""

import builtins as _builtins
import inspect

# Numbers carry only object/number dunders that nobody worth completing, and a
# full dir() per kwarg adds up, so we skip the member snapshot for them.
_PRIMITIVE_NO_MEMBERS = (int, float, bool, complex)


def _safe_dir(obj):
    """``dir(obj)`` as a list, swallowing anything that misbehaves."""
    try:
        return list(dir(obj))
    except Exception:
        return []


def _safe_members(value):
    """dir() snapshot of a live value as a tuple (empty for bare numbers/None)."""
    if value is None or isinstance(value, _PRIMITIVE_NO_MEMBERS):
        return ()
    return tuple(_safe_dir(value))


def _type_name(t):
    """Short display name for a type (``DrawState``), or '' when unknown."""
    if t is None:
        return ""
    return getattr(t, "__name__", None) or str(t)


class VarMeta:
    """What runtime observation told us about one in-scope name.

    ``type`` is the observed class (exact, even when the signature is unhinted).
    ``members`` is dir() of the observed VALUE at capture time -- so it includes
    instance attributes set in ``__init__``, which ``dir(type)`` alone would miss.
    Both are cheap, GC-safe snapshots (a class ref + a tuple of strings); the live
    object itself is never retained."""

    __slots__ = ("type", "members")

    def __init__(self, type=None, members=()):
        self.type = type
        self.members = members

    def __repr__(self):
        return f"VarMeta(type={_type_name(self.type)!r}, {len(self.members)} members)"


def _meta_key(func):
    """Stable cache key for ``func``: ``(co_filename, co_qualname)`` of the
    unwrapped body when it has code, else the object itself. This folds the
    render_func WRAPPER and its inner body into one slot (writers hold either
    identity — the eval REPL records under the wrapper, the stack-capture
    recorder resolves frames to the inner), and the slot SURVIVES HOTSWAP: the
    replacement function keeps its file/qualname while the old object dies, so
    types recorded before a swap still answer afterwards."""
    inner = _unwrap(func)
    code = getattr(inner, "__code__", None)
    if code is not None:
        return (code.co_filename, code.co_qualname)
    return func


class FuncsMetadata:
    """Process-wide cache of observed scope metadata, keyed per function via
    ``_meta_key`` (file + qualname when available — wrapper/inner-agnostic and
    hotswap-stable)."""

    metadata = {}  # _meta_key(func) -> {name: VarMeta}

    @classmethod
    def record(cls, func, scope):
        """Merge observed runtime types/members for ``func`` from a ``{name:
        value}`` scope. Later observations refine earlier ones (the eval tab's
        approximate pre-capture is overwritten by run_scoped_eval's exact ns).
        Individual names are skipped silently when introspection raises."""
        if func is None or not scope:
            return None
        key = _meta_key(func)
        slot = cls.metadata.get(key)
        if slot is None:
            slot = cls.metadata[key] = {}
        for name, value in scope.items():
            if not isinstance(name, str):
                continue
            try:
                slot[name] = VarMeta(type=type(value), members=_safe_members(value))
            except Exception:
                continue
        return slot

    @classmethod
    def record_value(cls, func, name, value):
        """Record ONE observed name — the per-publish entry point for live_view
        captures. Unlike ``record``, this is called from hot paths (an
        instrumented run republishes every assignment; a training-loop publisher
        fires per iteration), so it skips the ``dir()`` member snapshot whenever
        the name's TYPE is unchanged since the last record — steady-state cost
        is two dict hits and a type compare."""
        if func is None or not isinstance(name, str) or not name:
            return
        key = _meta_key(func)
        slot = cls.metadata.get(key)
        if slot is None:
            slot = cls.metadata[key] = {}
        prev = slot.get(name)
        if prev is not None and prev.type is type(value):
            return
        try:
            slot[name] = VarMeta(type=type(value), members=_safe_members(value))
        except Exception:
            pass

    @classmethod
    def get(cls, func):
        """``{name: VarMeta}`` observed for ``func``, or ``{}`` if never
        recorded. The ``_meta_key`` normalization means a reader holding the
        wrapper, the inner body, or a post-hotswap replacement all find the
        same slot."""
        if func is None:
            return {}
        return cls.metadata.get(_meta_key(func), {})

    @classmethod
    def clear(cls, func=None):
        """Drop one function's metadata, or the whole cache when ``func`` is None."""
        if func is None:
            cls.metadata.clear()
        else:
            cls.metadata.pop(_meta_key(func), None)


_MISSING = object()


def _unwrap(func):
    try:
        return inspect.unwrap(func)
    except Exception:
        return func


def _lookup_live(func, name, globals_ns=None):
    """The live object a free ``name`` resolves to in ``func``'s scope -- a module
    global or a builtin -- or ``_MISSING``. Lets ``imgui.``/``len.`` complete
    against the real object (exact, chainable) without holding anything: the
    module/builtin already lives forever. ``globals_ns`` overrides the globals
    dict consulted (the code editor passes the edited file's live module dict;
    the eval box has a real ``func`` and passes nothing)."""
    g = globals_ns if globals_ns is not None else (
        getattr(_unwrap(func), "__globals__", None) or {})
    if name in g:
        return g[name]
    if hasattr(_builtins, name):
        return getattr(_builtins, name)
    return _MISSING


def _live_member_kind(obj, name):
    """method/class/mod/attr tag for member ``name`` of live object ``obj``.
    Resolved with getattr_static so completion never fires a property/descriptor
    (a DrawState geometry property, a lazy loader) just to classify its row."""
    try:
        attr = inspect.getattr_static(obj, name)
    except Exception:
        try:
            attr = inspect.getattr_static(type(obj), name)
        except Exception:
            return "attr"
    if isinstance(attr, (staticmethod, classmethod)):
        return "method"
    if (inspect.isfunction(attr) or inspect.ismethod(attr)
            or inspect.isbuiltin(attr) or inspect.ismethoddescriptor(attr)):
        return "method"
    if isinstance(attr, type):
        return "class"
    if inspect.ismodule(attr):
        return "mod"
    return "attr"


def _type_member_kind(t, name):
    """method/attr tag for ``name`` on class ``t`` without an instance."""
    try:
        attr = inspect.getattr_static(t, name)
    except Exception:
        try:
            attr = getattr(t, name, None)
        except Exception:
            attr = None
    if attr is None:
        return "attr"
    if isinstance(attr, (staticmethod, classmethod)):
        return "method"
    if (inspect.isfunction(attr) or inspect.ismethod(attr)
            or inspect.isbuiltin(attr) or inspect.ismethoddescriptor(attr)):
        return "method"
    return "attr"


def _attr_type(t, name):
    """Best-effort TYPE of attribute ``name`` on class ``t`` (annotation, else the
    class-level value's type). ``None`` when undeterminable -- the chain stops."""
    try:
        import typing
        hints = typing.get_type_hints(t)
        h = hints.get(name)
        if isinstance(h, type):
            return h
    except Exception:
        pass
    try:
        attr = inspect.getattr_static(t, name)
    except Exception:
        attr = getattr(t, name, None)
    if isinstance(attr, type):
        return attr
    if attr is not None and not callable(attr):
        return type(attr)
    return None


def _defining_class(t, name):
    """The class in ``t``'s MRO whose __dict__ defines ``name``, or None —
    None for a member seen on a VALUE but on no class, i.e. an instance
    attribute (set in ``__init__``)."""
    for c in getattr(t, "__mro__", ()) or ():
        if name in getattr(c, "__dict__", {}):
            return c
    return None


def _ranked_member_rows(t, names, kind_fn, instance_names=()):
    """``[(name, kind)]`` ordered and tagged by WHERE each member lives:
    instance attributes first (tag ``self`` — set in ``__init__``, on no
    class), then members defined on ``t`` itself (their method/attr/... kind),
    then inherited members grouped by MRO distance (tag ``↑Base`` names the
    defining superclass; ``object``'s dunders land last). Within each group
    public names precede ``_private`` precede ``__dunder``, keeping dir()'s
    alphabetical order otherwise. The popup's usage re-rank only reorders rows
    with buffer usage counts, so this ordering survives for the rest. A ``t``
    with no MRO (module member lists, odd proxies) returns flat rows."""
    mro = list(getattr(t, "__mro__", ()) or ())
    if not mro:
        return [(n, kind_fn(n)) for n in names]
    keyed = []
    for n in names:
        cls = _defining_class(t, n)
        if cls is None or n in instance_names:
            group, tag = 0, "self"
        elif cls is mro[0]:
            group, tag = 1, kind_fn(n)
        else:
            group, tag = 2 + mro.index(cls), "↑" + (getattr(cls, "__name__", None) or "?")
        sub = 2 if n.startswith("__") else 1 if n.startswith("_") else 0
        keyed.append(((group, sub), (n, tag)))
    keyed.sort(key=lambda r: r[0])
    return [r[1] for r in keyed]


def member_completions(func, receiver, globals_ns=None):
    """``[(name, kind)]`` for ``receiver.``<caret>. The receiver resolves either
    to a LIVE object (module global / builtin -> walked with getattr, exact and
    chainable) or to a recorded scope var (-> its captured member snapshot for the
    first hop, a static type-chain walk for deeper hops). ``[]`` when unresolved
    (the caller falls through to jedi / keeps the popup closed). ``globals_ns``
    substitutes the globals the receiver head resolves in -- the code editor
    passes the edited file's live module dict, so any module-level name in the
    file being edited completes instantly against the running process.

    Rows are ordered/tagged by origin via ``_ranked_member_rows``: instance
    attrs (``self``), then the class's own members, then inherited ones
    (``↑Base``). Module receivers keep flat dir() order — no MRO to rank by."""
    if not receiver:
        return []
    segs = receiver.split(".")
    head, rest = segs[0], segs[1:]

    live = _lookup_live(func, head, globals_ns)
    if live is not _MISSING:
        obj = live
        for seg in rest:
            try:
                obj = getattr(obj, seg)
            except Exception:
                return []
        names = _safe_dir(obj)
        kind_fn = lambda n: _live_member_kind(obj, n)
        if inspect.ismodule(obj):
            return [(n, kind_fn(n)) for n in names]
        if isinstance(obj, type):
            return _ranked_member_rows(obj, names, kind_fn)
        try:
            inst = frozenset(vars(obj))
        except TypeError:
            inst = ()      # __slots__ / CObject - slots classify by class
        return _ranked_member_rows(type(obj), names, kind_fn, inst)

    vm = FuncsMetadata.get(func).get(head)
    if vm is None:
        return []
    if not rest:
        # First hop off a recorded scope var: use its dir(value) snapshot.
        # Instance attrs fall out naturally - they're in the snapshot but on no
        # MRO class, so _defining_class(name) groups them first.
        names = vm.members or _safe_dir(vm.type)
        return _ranked_member_rows(vm.type, names,
                                   lambda n: _type_member_kind(vm.type, n))
    cur = vm.type
    for seg in rest:
        cur = _attr_type(cur, seg)
        if cur is None:
            return []
    return _ranked_member_rows(cur, _safe_dir(cur),
                               lambda n: _type_member_kind(cur, n))


def _receiver_before(text, anchor):
    """The dotted receiver expression ending at the '.' just left of ``anchor``
    (the index where the half-typed member begins). ``'draw_state.foo.|'`` ->
    ``'draw_state.foo'``; ``''`` when no identifier precedes the dot."""
    dot = anchor - 1  # the '.' that triggered member access
    i = dot - 1
    while i >= 0 and (text[i].isalnum() or text[i] in "_."):
        i -= 1
    return text[i + 1:dot]
