"""Session pickling: the saved graph of DictConversion objects and native view states.

A custom Pickler/Unpickler pair keeps sessions small and loadable across code edits:

  1. EXCLUSION   _-prefixed and @no_save fields and the caller's `excluded` names are
                 dropped; tensors, GL handles, weakrefs and other resources load as None.
  2. DELTA       only fields that differ from the class's `default_instance` are written.
  3. SEEDING     objects are rebuilt from a copy of `default_instance`, then the saved
                 fields overlay it, so a field added since the save gets its default.
  4. RESILIENCE  enums are saved by name, functions by module reference, old module
                 names translate through core.module_names, and a deleted class loads
                 as a placeholder that keeps its fields (missing_saved_class).

After a load every restored object gets on_load(vis, root).
"""
import importlib
import io
import logging
import os
import pickle
import sys
import threading
import types
import weakref
from enum import Enum

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.module_names import canonical_name
from meltygui.state.core_enums import generate_id
from meltygui.core.conversion.missing_saved_class import missing_saved_class
from meltygui.core.conversion.missing_saved_class import restore_saved_class

log = logging.getLogger("load_save_v2")


# ────────────────────────────────────────────────────────────────────────────
# external-resource detection (stubbed to None via persistent_id)
# ────────────────────────────────────────────────────────────────────────────
# Detected by TYPE, so a stray handle anywhere in the graph is caught whatever its name.
_EXTERNAL_TYPE_NAMES = {
    "Tensor", "Parameter",                       # torch
    "Module",                                    # nn.Module (matched via mro search)
    "RegisteredBuffer", "GLBuffer", "GLTexture", "Framebuffer",
    "DeviceAllocation", "RegisteredImage",       # pycuda
    "TensorXYRenderer", "VolumeRendererFBO",     # GL renderers (xy_renderer/xyz_renderer)
    "GLState",
}
_EXTERNAL_MODULE_HINTS = ("pycuda", "OpenGL", "glfw")


_WEAK_TYPES = (weakref.ReferenceType, weakref.ProxyType, weakref.CallableProxyType,
               weakref.WeakSet, weakref.WeakValueDictionary, weakref.WeakKeyDictionary)

# persistent_id runs on each object pickled - the type->bool verdict is memoized.
# WeakKeyDictionary so hotswapped/GC'd classes don't retain stale verdicts (M3).
_external_cache = weakref.WeakKeyDictionary()


def _torch_types():
    """Resolve PyTorch types only after PyTorch has been loaded."""
    cached = getattr(_torch_types, "_cache", False)
    if cached is False:
        torch = sys.modules.get('torch')
        if torch is None:
            return None
        try:
            cached = (torch.Tensor, torch.nn.Module)
        except AttributeError:
            return None
        _torch_types._cache = cached
    return cached


def _numpy_generic():
    """Lazily resolve numpy.generic (base of ALL numpy scalars: np.float64,
    np.int64, np.bool_, …) so they can be converted to Python primitives. Cached;
    None if numpy is absent."""
    cached = getattr(_numpy_generic, "_cache", False)
    if cached is False:
        try:
            import numpy
            cached = numpy.generic
        except Exception:
            cached = None
        _numpy_generic._cache = cached
    return cached


def _recover_numpy_scalar(dtype, *args):
    """find_class hands numpy's scalar reconstructor to THIS on load. New saves
    convert numpy scalars to Python primitives (so no numpy.scalar in the wire),
    but a LEGACY pkl written before that fix dropped the dtype to None — without a
    dtype the bytes can't be decoded, so recover as 0.0 rather than crash the load."""
    if dtype is None:
        return 0.0
    try:
        import numpy
        return numpy.core.multiarray.scalar(dtype, *args)
    except Exception:
        return 0.0


def _compute_is_external(t):
    if issubclass(t, _WEAK_TYPES):
        return True
    tt = _torch_types()
    if tt is not None and issubclass(t, tt):     # direct torch.Tensor / nn.Module
        return True
    if t.__name__ in _EXTERNAL_TYPE_NAMES:
        return True
    mod = getattr(t, "__module__", "") or ""
    if any(h in mod for h in _EXTERNAL_MODULE_HINTS):
        return True
    if mod in ("threading", "_thread", "queue", "multiprocessing"):
        return True
    for base in t.__mro__:               # torch tensors / modules / tokenizers (string fallback)
        bn, bm = base.__name__, getattr(base, "__module__", "") or ""
        if bn == "Tensor" and bm.startswith("torch"):
            return True
        if bm.startswith("torch.nn.modules"):
            return True
        if "PreTrainedTokenizer" in bn:
            return True
    return False


def _is_external(obj):
    """True for resources that must never be pickled inline (restored as None)."""
    t = type(obj)
    v = _external_cache.get(t)
    if v is None:
        v = _compute_is_external(t)
        try:
            _external_cache[t] = v
        except TypeError:        # non-weakreferenceable type key - we don't cache
            pass
    return v


_unpicklable_class_cache = weakref.WeakKeyDictionary()


def _compute_unpicklable_class(obj):
    mod = getattr(obj, "__module__", None)
    qn = getattr(obj, "__qualname__", None)
    if not mod or not qn or "<locals>" in qn:
        return True
    m = sys.modules.get(mod)
    if m is None:
        return True
    target = m                              # walk the qualname (handles nesting)
    for part in qn.split("."):
        target = getattr(target, part, None)
        if target is None:
            return True
    return target is not obj                # found a DIFFERENT object -> not referenceable


def _is_unpicklable_class(obj):
    """A class pickle can't reference by qualname (built at runtime, or `<locals>`):
    saved as None. Mirrors pickle's own findability test."""
    if not isinstance(obj, type):
        return False
    v = _unpicklable_class_cache.get(obj)
    if v is None:
        v = _compute_unpicklable_class(obj)
        try:
            _unpicklable_class_cache[obj] = v
        except TypeError:
            pass
    return v


# ────────────────────────────────────────────────────────────────────────────
# schema-safe reconstruction
# ────────────────────────────────────────────────────────────────────────────
# Never saved besides _-prefixed and @no_save fields. @exclude only hides a field
# from draw_any; `id` is saved so it stays stable across a round trip.
_BASE_SUPPRESS = frozenset({"hash"})


def _suppressed(obj, excluded=()):
    s = set(_BASE_SUPPRESS)
    if excluded:
        s |= set(excluded)                            # caller-specific field drops (C1)
    ns = getattr(type(obj), "__no_save__", None)
    if ns:
        s |= set(ns)
    inst_excl = getattr(obj, "excluded", None)        # an object's own drop list
    if inst_excl:
        try:
            s |= set(inst_excl)
        except TypeError:
            pass
    return s


_MISSING = object()


def _equals_default(v, dv):
    """Omitted on save: a scalar, enum, tuple or None equal to the default; an EMPTY
    container whose default is also empty; a pristine DictConversion that IS the
    default. Non-empty containers are always kept."""
    if isinstance(v, (int, float, str, bool, bytes, Enum, tuple, type(None))):
        try:
            return bool(v == dv)
        except Exception:
            return False
    if isinstance(v, (dict, list, set)):
        return len(v) == 0 and isinstance(dv, (dict, list, set)) and len(dv) == 0
    if isinstance(v, DictConversion):
        # Identity with the default is necessary but NOT sufficient: when a
        # field was absent from the old pickle, _reconstruct fills it with the
        # default instance's OWN object (plain Python, shared identity) - and
        # runtime mutations then land inside that shared default. Omitting on
        # identity alone silently discarded such state on every save. Omit only
        # when the object is also
        # pristine, i.e. carries no diverged state of its own.
        if v is not dv:
            return False
        try:
            return not _save_state(v)
        except Exception:
            return False
    return False


def _save_state(obj, excluded=()):
    """The fields saved for `obj`: public (non-_) and not suppressed (_BASE_SUPPRESS,
    caller-excluded, __no_save__, self.excluded), with any field equal to the class
    default OMITTED; restore seeds it back from the default, so this is lossless.
    Keys come from the DEFAULT instance, so attributes injected at runtime are
    never saved and can't accumulate across save/load cycles."""
    if getattr(type(obj), "__missing_saved_path__", None):
        # There is no schema/default to compare against. Every recovered field
        # belongs to the saved payload; delta filtering would erase it again.
        return {key: value for key, value in vars(obj).items()
                if not key.startswith("_") and key not in excluded}
    sup = _suppressed(obj, excluded)
    cls = type(obj)
    default = getattr(cls, "default_instance", None)
    if default is None:
        try:
            default = cls()
        except Exception:
            default = None
    # Iterate the default's public keys; fall back to obj's own.
    src = default if default is not None else obj
    out = {}
    for k in list(vars(src).keys()):
        if k.startswith("_") or k in sup:
            continue
        v = getattr(obj, k, None)
        if isinstance(v, types.MethodType):          # bound methods stored on the instance
            continue
        if default is not None:
            dv = getattr(default, k, _MISSING)
            if dv is not _MISSING and _equals_default(v, dv):
                continue
        out[k] = v
    # dlt_count prune countdown: ALWAYS saved decremented, bypassing the delta
    # omission, so an unused object counts down across saves to <= 0 and
    # persistent_id drops it. A used one is reset each render and survives.
    dc = getattr(obj, "dlt_count", None)
    if type(dc) is int:
        out["dlt_count"] = dc - 1
    return out


def _default_for(cls):
    """The cached pristine default instance (cls.default_instance), created once if
    absent (DictConversion.__init__ caches it). Template for fast reconstruction."""
    d = cls.__dict__.get("default_instance")     # this class's own, never an inherited base's
    if d is not None:
        return d
    try:
        cls()                       # side effect: caches cls.default_instance
    except Exception:
        return None
    return cls.__dict__.get("default_instance")


# During a load, every reconstructed DictConversion is appended here so _post_load
# can fire on_load WITHOUT re-walking the whole graph (that walk pushed every
# primitive __dict__ value - millions of list.pop/id() calls). Set to a list by
# loads(); None otherwise.
_collect = None

# Per-class copy plan: which default keys are plain (just assign), mutable
# CONTAINERS (need a fresh per-instance .copy()), or SELF-REFERENCES (rebind to the
# new instance). Computed ONCE per class from its default
# so _reconstruct doesn't isinstance() every attribute of every object (that was
# ~3.6M isinstance calls per load). 'id'/'hash' are set explicitly, skipped here.
_copy_plan_cache = weakref.WeakKeyDictionary()


def _shared_default(value):
    """Values safe to borrow from a constructor template without aliasing state."""
    if isinstance(value, (type(None), bool, int, float, complex, str, bytes, Enum,
                          type, types.FunctionType, types.BuiltinFunctionType)):
        return True
    if isinstance(value, (tuple, frozenset)):
        return all(_shared_default(item) for item in value)
    return False


def _copy_plan(cls, default):
    cached = _copy_plan_cache.get(cls)
    if cached is not None and cached[0] is default and cached[1] is _copy_plan.__code__:
        return cached[2]
    plan = None
    plain, containers, selfrefs = [], [], []
    for k, v in default.__dict__.items():
        if k in ("id", "hash") or isinstance(v, types.MethodType):
            continue                         # set explicitly, or a bound method
        if v is default:
            selfrefs.append(k)
        elif isinstance(v, (dict, list, set)):
            items = (*v.keys(), *v.values()) if isinstance(v, dict) else v
            if not all(_shared_default(item) for item in items):
                plan = False
                break
            containers.append(k)
        elif _shared_default(v):
            plain.append(k)
        else:
            # Resource owners, nested state and locks
            # must be constructed for each restored view, never borrowed
            # from the cached template or blindly deep-copied.
            plan = False
            break
    if plan is not False:
        plan = (tuple(plain), tuple(containers), tuple(selfrefs))
    try:
        _copy_plan_cache[cls] = (default, _copy_plan.__code__, plan)
    except TypeError:
        pass
    return plan


def _reconstruct(cls):
    """Copy simple defaults; construct fresh instances for resource-owning classes.
    The cached default already ran the full
    __init__/__post_init__/FieldMeta chain once, so it carries every attribute
    (incl. underscore attrs set only in __init__). Copying it skips running __init__
    per object. Pickle then overlays the saved public state.

    Uses a cached per-class plan (no per-attribute isinstance), rebinds self-loops
    to this instance, gives each instance fresh mutable
    containers via .copy() (defaultdict-safe), and a unique id (overlaid if saved).
    Uses full cls() for defaults owning resources or nested mutable state."""
    default = _default_for(cls)
    plan = _copy_plan(cls, default) if default is not None else False
    if plan is False:
        try:
            obj = cls()
        except Exception:
            obj = cls.__new__(cls)
        if _collect is not None:
            _collect.append(obj)
        return obj

    obj = cls.__new__(cls)
    d = obj.__dict__
    dd = default.__dict__
    plain, containers, selfrefs = plan
    for k in plain:
        d[k] = dd[k]
    for k in containers:
        cv = dd[k]
        try:
            d[k] = cv.copy()                     # dict/list/set/defaultdict all have .copy()
        except Exception:
            d[k] = cv
    for k in selfrefs:
        d[k] = obj
    d["id"] = generate_id()                      # unique; overlaid by pickle if saved
    d["hash"] = None
    insts = getattr(cls, "_instances", None)
    if insts is not None:
        try:
            insts.add(obj)
        except Exception:
            pass
    if _collect is not None:
        _collect.append(obj)
    return obj


# ────────────────────────────────────────────────────────────────────────────
# enum-by-name + callable-by-reference (refactor-safe)
# ────────────────────────────────────────────────────────────────────────────
def _enum_ref(e):
    """Reduce an enum member by NAME against its by-reference class.

    The class object itself is pickled by reference (resolved through find_class,
    same path as every other class) so its IDENTITY is preserved — avoiding the
    dual-module-identity mismatch get_enum_value's string re-resolution caused.
    Name-first (values churn) with a value fallback for renamed members."""
    cls = type(e)
    v = e.value if isinstance(e.value, (int, float, str, bool, type(None))) else None
    return (_resolve_enum, (cls, e.name, v))


def _resolve_enum(cls, name, value):
    if getattr(cls, "__missing_saved_path__", None):
        obj = _reconstruct(cls)
        obj.name, obj.value = name, value
        obj.__missing_enum__ = True
        return obj
    try:
        return cls[name]                      # name-first, cls identity preserved
    except KeyError:
        if value is not None:
            try:
                return cls(value)             # value fallback (renamed member)
            except ValueError:
                pass
        # Both lookups failed (member renamed AND value remapped/dropped). Current
        # system also degrades to None here - but make it VISIBLE (H2) so silent
        # field loss is diagnosable. Migration contract: keep deleted enum names as
        # stub aliases for back-compat.
        log.warning("load_save_v2: enum %s has no member %r (value=%r) — loading as None",
                    getattr(cls, "__qualname__", cls), name, value)
        return None


def serialize_callable(value):
    """A function -> (qualname, module), or None when it has no importable name."""
    module = getattr(value, "__module__", None)
    qualname = getattr(value, "__qualname__", None)
    if module and qualname and "<locals>" not in qualname:
        return (qualname, module)
    return None


def _resolve_callable(ref):
    """Inverse of serialize_callable: the live function now at that name, or None."""
    if ref is None or ref[1] == "__render_func__":
        return None
    name, module = ref[0], canonical_name(ref[1])
    path = canonical_name(f"{module}.{name}")
    if path != f"{module}.{name}":
        module, name = path.rsplit(".", 1)
    try:
        obj = importlib.import_module(module)
    except Exception as e:
        log.warning("load_save_v2: cannot import %r: %s", module, e)
        return None
    for part in name.split("."):
        obj = getattr(obj, part, None)
        if obj is None:
            log.warning("load_save_v2: %s.%s not found", module, name)
            return None
    return obj


def _needs_callable_ref(fn):
    """True only when pickle's default save_global would FAIL for this function:
    a lambda/<locals>, or (hotswap) the live object is no longer module.qualname.
    A normal function must return False and save by reference: routing every
    function through serialize_callable recurses forever, since the reduce's own
    `_resolve_callable` is a function too."""
    qn = getattr(fn, "__qualname__", "") or ""
    mod = getattr(fn, "__module__", None)
    if not mod or "<locals>" in qn or "<lambda>" in qn:
        return True
    m = sys.modules.get(mod)
    if m is None:
        return False        # not imported here; let save_global import + resolve it
    target = m
    try:
        for part in qn.split("."):
            target = getattr(target, part)
    except AttributeError:
        return True          # not findable by qualname -> save_global would fail
    return target is not fn   # identity mismatch (hotswapped) -> need a name ref


# ────────────────────────────────────────────────────────────────────────────
# Pickler / Unpickler
# ────────────────────────────────────────────────────────────────────────────
class _PicklerOverrides:
    # Shared by the C pickler (fast) and the pure-Python pickler (deep-chain safe).
    def __init__(self, *a, excluded=None, **k):
        super().__init__(*a, **k)
        # the caller's field-name drops (app_session.EXCLUDED)
        self._excluded = frozenset(excluded) if excluded else ()
        # Saving without a desktop runtime should not load the native extension.
        native = sys.modules.get('meltygui.core.rendering._gui_native')
        self._native_state_type = native.NativeState if native is not None else None

    def persistent_id(self, obj):
        # KEEP primitives, containers, enums, referenceable classes, callables, native
        # view states and DictConversion; DROP everything else to None, so a graph
        # holding helpers, C handles or weakref proxies saves without per-type rules.
        if obj is None or isinstance(obj, (bool, int, float, complex, str, bytes, bytearray)):
            return None
        if isinstance(obj, (list, tuple, dict, set, frozenset)):
            return None
        if isinstance(obj, Enum):
            return None
        if type(obj) is self._native_state_type:
            return 'DROP' if obj.dlt_count <= 0 else None
        # External resources / weakrefs/proxies. Checked via type(obj) (proxy-safe:
        # a weakref proxy masquerades as its referent through __class__) BEFORE the
        # DictConversion check below, so a proxy-to-DictConversion is still dropped.
        if _is_external(obj):
            return "DROP"
        if isinstance(obj, type):
            if getattr(obj, "__missing_saved_path__", None):
                return None
            return "DROP" if _is_unpicklable_class(obj) else None
        # Real functions/methods FIRST - kept (reducer_override / save_global by ref).
        # MUST precede the unpicklable-class check: type(a_function) is the C type
        # `function`, not exposed as builtins.function, so that check would wrongly
        # flag every function (incl. our own reduce callables) -> infinite-recursion
        # /'NoneType not type'. So whitelist genuine functions here.
        if isinstance(obj, (types.FunctionType, types.BuiltinFunctionType,
                            types.MethodType)):
            return None
        # An object whose class can't be referenced by qualname can't be rebuilt:
        # drop it BEFORE the callable-keep below, or a callable of a dynamic class
        # reaches NEWOBJ with a None class and the load fails.
        if getattr(type(obj), "__missing_saved_path__", None):
            return None
        if _is_unpicklable_class(type(obj)):
            return "DROP"
        # Other callables whose class IS referenceable -> keep.
        if callable(obj):
            return None
        if isinstance(obj, DictConversion):
            # An object whose delete countdown (dlt_count) ran out is DROPPED; its
            # slot loads as None and app_session.prune removes it.
            dc = getattr(obj, "dlt_count", None)
            if type(dc) is int and dc <= 0:
                return "DROP"
            return None                         # -> generic reduce in reducer_override
        # numpy scalars (np.bool_/np.int_ that AREN'T isinstance of a Python
        # primitive) -> kept so reducer_override converts them to a Python primitive.
        ng = _numpy_generic()
        if ng is not None and isinstance(obj, ng):
            return None
        return "DROP"                           # any other type -> None

    def reducer_override(self, obj):
        if type(obj) is self._native_state_type:
            return (type(obj), (), obj.save_state(list(self._excluded)))
        if isinstance(obj, type) and getattr(obj, "__missing_saved_path__", None):
            return (restore_saved_class, (obj.__missing_saved_path__,))
        if (getattr(type(obj), "__missing_saved_path__", None)
                and getattr(obj, "__missing_enum__", False)):
            return (_resolve_enum, (type(obj), obj.name, obj.value))
        # enums BY NAME
        if isinstance(obj, Enum):
            return _enum_ref(obj)
        # Functions: by name when save_global's identity check would fail (a
        # hotswapped function is no longer module.qualname); _resolve_callable
        # binds the current object on load.
        if isinstance(obj, (types.FunctionType, types.BuiltinFunctionType,
                            types.MethodType)):
            if _needs_callable_ref(obj):                 # only when save_global fails
                ref = serialize_callable(obj)
                # Local functions have no reference. Restore None until the caller supplies one.
                if ref is not None or isinstance(obj, types.FunctionType):
                    return (_resolve_callable, (ref,))
            return NotImplemented                        # normal fn -> save_global (no recursion)
        # Container subclasses save as the plain container plus contents: pickle's
        # NEWOBJ(subclass) fails on load when the subclass is dynamic.
        if not isinstance(obj, DictConversion):
            t = type(obj)
            if t is not dict and isinstance(obj, dict):
                return (dict, (), None, None, iter(list(obj.items())))
            if t is not list and isinstance(obj, list):
                return (list, (), None, iter(list(obj)), None)
            if t is not set and isinstance(obj, set):
                return (set, (list(obj),))
            if t is not frozenset and isinstance(obj, frozenset):
                return (frozenset, (list(obj),))
        # Any other callable that isn't a class saves by name when it has one; one
        # that can't be referenced falls through and pickle errors loudly.
        if callable(obj) and not isinstance(obj, type) and type(obj).__module__ != "builtins":
            ref = serialize_callable(obj)
            if ref is not None:
                return (_resolve_callable, (ref,))
        # DictConversion: cycle-safe 3-tuple reduce (pickle memoizes the instance
        # before applying state) with the filtered state.
        if isinstance(obj, DictConversion):
            return (_reconstruct, (type(obj),), _save_state(obj, self._excluded))
        # numpy scalars -> a Python primitive: their own reduce carries a dtype the
        # catch-all would drop to None.
        ng = _numpy_generic()
        if ng is not None and isinstance(obj, ng):
            try:
                v = obj.item()
                return (type(v), (v,))
            except Exception:
                pass
        return NotImplemented


# Concrete picklers: C (fast) for the common case, pure-Python for deep chains
# (its recursion is plain Python recursion, controllable by setrecursionlimit).
class LSDPickler(_PicklerOverrides, pickle.Pickler):
    pass


class LSDPicklerPy(_PicklerOverrides, pickle._Pickler):
    pass


class _UnpicklerOverrides:
    def persistent_load(self, pid):
        if pid == "DROP":
            return None
        raise pickle.UnpicklingError(f"unknown persistent id {pid!r}")

    def find_class(self, module, name):
        old_path = f"{module}.{name}"
        path = canonical_name(old_path)
        if path != old_path and path.endswith("." + name):
            module = path[:-(len(name) + 1)]
        elif path != old_path:
            module, name = path.rsplit(".", 1)
        else:
            module = canonical_name(module)
        # A numpy scalar pickled before primitives were enforced: recover as 0.0.
        if name == "scalar" and "numpy" in module:
            return _recover_numpy_scalar
        try:
            return super().find_class(module, name)
        except Exception as error:
            # A deleted class, or source that fails to import, must not make the
            # session unreadable: keep its fields and identity, also on re-save.
            log.warning("Cannot resolve saved class %s.%s: %s", module, name, error)
            return missing_saved_class(f"{module}.{name}")


class LSDUnpickler(_UnpicklerOverrides, pickle.Unpickler):
    pass


class LSDUnpicklerPy(_UnpicklerOverrides, pickle._Unpickler):
    pass


# ────────────────────────────────────────────────────────────────────────────
# public API
# ────────────────────────────────────────────────────────────────────────────
# A deep reference chain needs BOTH a large Python recursion limit and a large
# thread stack, so the pure-Python fallback runs on a worker thread with a big stack.
_RECURSION_LIMIT = 1_000_000
_STACK_SIZE = 256 * 1024 * 1024          # worker stack for the rare deep-graph
                                         # pure-Python fallback (only allocated then)


def _in_big_stack(fn):
    """Run fn() on a thread with a large stack + high recursion limit, so deep
    object graphs don't overflow the (small) caller-thread stack."""
    box = {}

    def run():
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(_RECURSION_LIMIT)
        try:
            box["v"] = fn()
        except BaseException as e:          # propagate to the caller thread
            box["e"] = e
        finally:
            sys.setrecursionlimit(old)

    prev = None
    try:
        prev = threading.stack_size(_STACK_SIZE)
    except (ValueError, RuntimeError):
        prev = None
    t = threading.Thread(target=run, name="load_save_v2")
    t.start()
    t.join()
    if prev is not None:
        try:
            threading.stack_size(prev)
        except Exception:
            pass
    if "e" in box:
        raise box["e"]
    return box.get("v")


def _dump_with(PicklerCls, obj, excluded):
    buf = io.BytesIO()
    PicklerCls(buf, protocol=5, excluded=excluded).dump(obj)
    return buf.getvalue()


def dumps(obj, excluded=None):
    """Pickle `obj` to bytes. `excluded` names fields never to save (app_session.EXCLUDED).

    Cycles are fine (pickle's memo handles them). Common case: the fast C pickler
    runs DIRECTLY on the calling thread — it self-limits at Python 3.12's
    C-recursion guard and raises a CATCHABLE RecursionError (no segfault). Only a
    genuinely deep reference chain falls back to the pure-Python pickler on a
    big-stack thread."""
    try:
        return _dump_with(LSDPickler, obj, excluded)
    except RecursionError:
        log.warning("load_save_v2: deep graph exceeded C pickler limit — "
                    "falling back to pure-Python pickler")
        return _in_big_stack(lambda: _dump_with(LSDPicklerPy, obj, excluded))


def loads(data, *, vis=None, root=None, run_on_load=True):
    # The pickle format is stable, so the C unpickler reads either pickler's bytes;
    # fall back to the pure-Python unpickler only if depth overflows the C one.
    # _collect gathers every reconstructed DictConversion so _post_load needn't walk.
    global _collect
    _collect = []
    try:
        try:
            obj = LSDUnpickler(io.BytesIO(data)).load()
        except RecursionError:
            log.warning("load_save_v2: deep graph exceeded C unpickler limit — "
                        "falling back to pure-Python unpickler")
            obj = _in_big_stack(lambda: LSDUnpicklerPy(io.BytesIO(data)).load())
        collected = _collect
    finally:
        _collect = None
    if run_on_load:
        _post_load(obj, collected, vis=vis, root=root if root is not None else obj)
    return obj


def save(obj, path, excluded=None):
    """Atomic save: serialize FULLY first (so a dump failure leaves the existing
    pkl untouched — never a truncated/empty file), then temp-write + rename so a
    reader never sees a half-written pkl (which would EOFError on load)."""
    data = dumps(obj, excluded=excluded)          # may raise -> leave untouched
    tmp = f"{path}.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)                          # atomic on POSIX


def load(path, *, vis=None, run_on_load=True):
    with open(path, "rb") as f:
        return loads(f.read(), vis=vis, run_on_load=run_on_load)


def _post_load(graph_root, collected, *, vis=None, root=None):
    """After a load: index every restored DictConversion by id in
    root._instantiated_objects and call on_load(vis, root) on each. `collected`
    comes from _reconstruct, so the graph is not walked again."""
    if collected is None:                        # e.g. plain-pickle path with no collect
        collected = [graph_root] if isinstance(graph_root, DictConversion) else []
    instantiated = {getattr(o, "id", id(o)): o for o in collected}

    if isinstance(root, DictConversion):
        try:
            object.__setattr__(root, "_instantiated_objects", instantiated)
        except Exception:
            pass

    for inst in collected:
        cb = getattr(inst, "on_load", None)
        if callable(cb):
            try:
                cb(vis=vis, root=root)
            except Exception:
                pass
