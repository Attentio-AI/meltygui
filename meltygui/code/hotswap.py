"""Hotswap a module's new source into the running process, in place.

    error = _recompile_module(module, source, path)     # None, or the exception; a SyntaxError raises

Every function keeps its identity (its code is swapped, `core/definition_hotswap.py`), every class
its identity and instances (members patched, `_hotswap_class`), every enum member its identity
(`_reconcile_enum_members`). A plain data binding keeps its live value unless its source expression
changed (`_keep_live_attr` against the `__hotswap_attr_src__` baseline). A swap registers a
restore callback with `hotswap_guard`. The @gui error boundary currently reports runtime
errors without calling the rollback hook.

The trigger is the caller's: `core/automation/mcp_hotswap.py` (the MCP `hotswap` tool).
@gui views compare `func.__code__` and run the new code on their next frame.
"""
import ast
import copy
import inspect
import traceback
import types
from enum import EnumMeta
from pathlib import Path

import meltygui.code.hotswap_guard as _hotswap_guard
from meltygui.core.definition_hotswap import canonicalize_definitions
from meltygui.core.definition_hotswap import patch_function


def _class_code_objects(cls: type) -> set:
    """All code-object ids reachable from a class's methods — used to attribute a
    runtime traceback frame back to a hotswapped class."""
    ids: set = set()
    for val in vars(cls).values():
        fn = None
        if isinstance(val, types.FunctionType):
            fn = val
        elif isinstance(val, (staticmethod, classmethod)):
            fn = val.__func__
        if fn is not None and isinstance(getattr(fn, "__code__", None), types.CodeType):
            ids |= _hotswap_guard.collect_code_ids(fn.__code__)
    return ids


def _snapshot_class(cls: type) -> type:
    """A throwaway clone of `cls` whose members mirror the current class — copies
    of each method (so its live __code__ is preserved even as the original is
    patched in place) plus a snapshot of every other attribute. Rolling back means
    `_hotswap_class(cls, snapshot)`, which writes these members back over cls."""
    members = {}
    for name, val in list(vars(cls).items()):
        if name in ("__dict__", "__weakref__", "__slots__"):
            continue
        if isinstance(val, types.MemberDescriptorType):
            # Slot descriptors: copying one alongside __slots__ means type()
            # raises "conflicts with class variable", and the original class
            # keeps its own descriptors anyway - nothing to snapshot.
            continue
        if isinstance(val, types.FunctionType):
            if val.__dict__.get("__melty_relocated__"):
                val = inspect.unwrap(val)
            clone = types.FunctionType(val.__code__, val.__globals__, val.__name__,
                                       val.__defaults__, val.__closure__)
            clone.__kwdefaults__ = val.__kwdefaults__
            clone.__annotations__ = dict(val.__annotations__ or {})
            clone.__doc__ = val.__doc__
            clone.__qualname__ = val.__qualname__
            members[name] = clone
        elif isinstance(val, (staticmethod, classmethod)):
            inner = val.__func__
            if inner.__dict__.get("__melty_relocated__"):
                inner = inspect.unwrap(inner)
            clone = types.FunctionType(inner.__code__, inner.__globals__, inner.__name__,
                                       inner.__defaults__, inner.__closure__)
            clone.__kwdefaults__ = inner.__kwdefaults__
            clone.__annotations__ = dict(inner.__annotations__ or {})
            clone.__qualname__ = inner.__qualname__
            members[name] = type(val)(clone)
        else:
            members[name] = val
    # Enum members are shared BY IDENTITY across the app and are patched IN
    # PLACE by _reconcile_enum_members (see there) - so the plain alias stored
    # here is NOT a snapshot: it's the same object, and it will already carry
    # the new value by the time a rollback runs. Snapshot their state instead;
    # _hotswap_class recognises this key as the rollback direction.
    if isinstance(cls, EnumMeta):
        members["_enum_member_state_"] = {
            name: dict(vars(m)) for name, m in cls.__members__.items()}
    # The snapshot itself uses object as its base (Enums/C extension layouts
    # cannot be reconstructed freely); retain the real bases for rollback.
    members["__hotswap_bases__"] = cls.__bases__
    return type(f"_snapshot_{cls.__name__}", (), members)


def _patch_constructor_literals(cls: type, source: str) -> None:
    """Backfill new literal state fields without rerunning live constructors.

    Only unconditional ``self.field = <literal>`` assignments are safe to
    initialize without constructor arguments or side effects. Existing values,
    including runtime edits and fields with computed initializers, stay intact.
    """
    instances = vars(cls).get('_instances')
    if instances is None or not instances:
        return
    node = ast.parse(source)
    for name in cls.__qualname__.split('.'):
        node = next((child for child in node.body
                     if isinstance(child, ast.ClassDef) and child.name == name), None)
        if node is None:
            return
    init = next((child for child in node.body
                 if isinstance(child, ast.FunctionDef) and child.name == '__init__'), None)
    if init is None or not init.args.args:
        return
    self_name = init.args.args[0].arg
    for statement in init.body:
        if isinstance(statement, ast.Assign):
            targets, value = statement.targets, statement.value
        elif isinstance(statement, ast.AnnAssign):
            targets, value = [statement.target], statement.value
        else:
            continue
        try:
            default = ast.literal_eval(value)
        except (ValueError, TypeError, SyntaxError):
            continue
        for target in targets:
            if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                    and target.value.id == self_name):
                for instance in list(instances):
                    if target.attr not in vars(instance):
                        setattr(instance, target.attr, copy.deepcopy(default))


def _announce_hotswap(live) -> None:
    """A function, class or module was swapped in place. @gui views see the new
    code by its identity on their next frame; this tells the consumers that read
    the running process (the editor's `Analysis`, launch overrides)."""
    try:
        from meltygui.core.runtime.extensions import call
        call('definition_hotswapped', live)
    except Exception:
        traceback.print_exc()


def _recompile_module(module: types.ModuleType, source: str,
                      filename: str) -> None:
    old_attrs = dict(module.__dict__)

    code = compile(source, filename, "exec")
    # The exec also re-runs the module's `extensions.register(...)` lines with the
    # throwaway functions. Success points those services at the live functions;
    # a rollback restores them, so a new callback never runs against old classes.
    from meltygui.core.runtime import extensions
    _pre_services = dict(extensions._services)
    # Per-member snapshot of the PREVIOUS compiled state, taken BEFORE patching so
    # in-place edits don't clobber it (old_attrs aliases the live objects, whose
    # __code__ we update below). Each entry is a zero-arg restore closure.
    _member_restores = []
    _swapped_classes = []
    new_code_ids = set()
    src_map = _attr_source_map(source)
    module_baseline = old_attrs.get("__hotswap_attr_src__")
    live_by_name = {}
    try:
        exec(code, module.__dict__)

        new_attrs = dict(module.__dict__)
        replacements = {
            id(new_attrs[name]): (new_attrs[name], old)
            for name, old in old_attrs.items()
            if name in new_attrs and new_attrs[name] is not old
            and ((isinstance(old, types.FunctionType) and isinstance(new_attrs[name], types.FunctionType))
                 or (isinstance(old, type) and isinstance(new_attrs[name], type)))
        }
        # Enum members are also identity-bearing definitions. Module tuples
        # such as LEFT_ANCHORS are evaluated with the throwaway enum during
        # exec; rebinding only the class leaves live window anchors outside
        # every classification tuple after a state-module hotswap.
        for new_definition, live_definition in list(replacements.values()):
            if isinstance(new_definition, EnumMeta) and isinstance(live_definition, EnumMeta):
                for member_name, member in new_definition.__members__.items():
                    live_member = live_definition.__members__.get(member_name)
                    if live_member is not None:
                        replacements[id(member)] = (member, live_member)
        canonicalize_definitions(replacements)
        for service, callback in list(extensions._services.items()):
            replacement = replacements.get(id(callback))
            if replacement is not None and replacement[0] is callback:
                extensions._services[service] = replacement[1]

        for name, old_obj in old_attrs.items():
            new_obj = new_attrs.get(name)
            if new_obj is old_obj or new_obj is None:
                continue

            if isinstance(old_obj, types.FunctionType) and isinstance(new_obj, types.FunctionType):
                # Patch the RAW function. For decorated functions (@gui,
                # @wraps) old/new are both generic wrapper closures sharing the
                # same wrapper code object - copying that __code__ is a no-op and
                # the old wrapper keeps calling its OLD inner via its closure
                # cell. The behavior lives in the inner raw, so patch that.
                old_raw = inspect.unwrap(old_obj)
                new_raw = inspect.unwrap(new_obj)
                both_wrapped = old_raw is not old_obj and new_raw is not new_obj
                tgt, src = (old_raw, new_raw) if both_wrapped else (old_obj, new_obj)

                _member_restores.append(patch_function(tgt, src))
                old_obj.__module__ = new_obj.__module__
                old_obj.__qualname__ = new_obj.__qualname__
                module.__dict__[name] = old_obj
                new_code_ids |= _hotswap_guard.collect_code_ids(src.__code__)
                live_by_name[name] = old_obj

            elif isinstance(old_obj, type) and isinstance(new_obj, type):
                _snap = _snapshot_class(old_obj)

                def _restore_cls(o=old_obj, s=_snap):
                    _hotswap_class(o, s, force=True)
                _member_restores.append(_restore_cls)

                # Rebind the module attr to the LIVE class FIRST. The exec left
                # the throwaway bound there, and the patch below can run code
                # that accesses the that state - a Modes._LazyMode resolving
                # `Mode[...]` during the enum reconcile latched a member of the
                # throwaway and cached it forever (the mode edit then applied
                # everywhere EXCEPT views holding a lazy handle). old_obj is
                # what the binding ends up as regardless, so moving it up is
                # free and closes the window for every hotswappable class.
                module.__dict__[name] = old_obj
                class_source_map = src_map
                if new_obj.__module__ != module.__name__:
                    import sys
                    owner = sys.modules.get(new_obj.__module__)
                    owner_path = vars(owner).get("__file__") if owner is not None else None
                    if owner_path is not None:
                        class_source_map = _attr_source_map(Path(owner_path).read_text())
                _hotswap_class(old_obj, new_obj, src_map=class_source_map, qualname=new_obj.__qualname__)
                new_code_ids |= _class_code_objects(new_obj)
                _swapped_classes.append(old_obj)
                live_by_name[name] = old_obj

            elif (not (name.startswith("__") and name.endswith("__"))
                  and not isinstance(old_obj, (types.FunctionType, type, types.ModuleType))
                  and not isinstance(new_obj, (types.FunctionType, type, types.ModuleType))):
                # Module-level data binding (`registry = {}`, `host = RenderHost(...)`,
                # `event_handler = EventHandler()`): same rule as class attrs -
                # an unchanged source expression keeps the live object.
                if _keep_live_attr(module_baseline, name, old_obj, new_obj, src_map.get("")):
                    module.__dict__[name] = old_obj

        _stamp_attr_src(module, src_map.get("", {}))
        # Canonicalize immutable module constants too. The general definition
        # pass visits exports and function metadata, deliberately not arbitrary
        # runtime containers; classification tuples need this narrow pass.
        def live_constant(value):
            replacement = replacements.get(id(value))
            if replacement is not None and replacement[0] is value:
                return replacement[1]
            if isinstance(value, tuple):
                items = tuple(live_constant(item) for item in value)
                if any(old is not new for old, new in zip(value, items)):
                    return items
            return value

        for name, value in tuple(module.__dict__.items()):
            if isinstance(value, tuple):
                module.__dict__[name] = live_constant(value)
        _repoint_attribute_bindings(module, source, live_by_name)
    except Exception as e:
        # Roll back to old attributes on error
        module.__dict__.update(old_attrs)
        extensions._services.clear()
        extensions._services.update(_pre_services)
        print(f"Error recompiling module '{module.__name__}': {e}")
        return e

    # Register a whole-module rollback: re-applying every member restore reverts
    # the module to its last compiled state if any patched member throws at
    # runtime. Module bodies compile at file/buffer line numbers → base 0.
    def _restore_module(restores=tuple(_member_restores)):
        for r in restores:
            try:
                r()
            except Exception as ex:
                print(f"[hotswap_guard] module member restore failed: {ex}")
    _hotswap_guard.register(module, _restore_module, new_code_ids, line_base=0)

    for c in _swapped_classes:
        _patch_constructor_literals(c, source)
    _announce_hotswap(module)


_ENUM_INTERNALS = frozenset({
    "_member_map_", "_member_names_", "_value2member_map_",
    "_unhashable_values_", "_member_type_", "_value_repr_",
})


def _norm_expr(text):
    return "".join(text.split()) if isinstance(text, str) else text


def _segment(lines, node):
    """ast.get_source_segment's byte-offset slicing over a PRE-SPLIT line
    list. The stdlib helper re-splits the ENTIRE source on every call
    (`_splitlines_no_ff`), making the boot baseline pass O(assignments ×
    file size) — measured as seconds of GIL-held CPU on the
    hotswap-baselines thread, convoying the render thread's per-GL-call
    GIL reacquisitions into the post-boot 1000ms frame burst."""
    try:
        if node.end_lineno is None or node.end_col_offset is None:
            return None
        lineno = node.lineno - 1
        end_lineno = node.end_lineno - 1
        col_offset = node.col_offset
        end_col_offset = node.end_col_offset
    except AttributeError:
        return None
    if end_lineno == lineno:
        return lines[lineno].encode()[col_offset:end_col_offset].decode()
    first = lines[lineno].encode()[col_offset:].decode()
    last = lines[end_lineno].encode()[:end_col_offset].decode()
    return "".join([first, *lines[lineno + 1:end_lineno], last])


def _attr_source_map(source: str) -> dict:
    """{qualname: {attr: expr_text}} for the module body ("" key) and every
    class body in `source` (nested classes under their dotted qualname). Only
    direct body assignments count; classes inside functions are skipped.
    Expression text is whitespace-normalized so a dedented class span and the
    whole module compare equal."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    try:
        lines = ast._splitlines_no_ff(source)   # exact get_source_segment lines
    except AttributeError:                      # private helper moved/renamed
        lines = source.splitlines(keepends=True)
    out = {}

    def _collect(body, key):
        m = out.setdefault(key, {})
        for node in body:
            if isinstance(node, ast.Assign):
                seg = _norm_expr(_segment(lines, node.value))
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        m[target.id] = seg
            elif (isinstance(node, ast.AnnAssign) and node.value is not None
                  and isinstance(node.target, ast.Name)):
                m[node.target.id] = _norm_expr(_segment(lines, node.value))
            elif isinstance(node, ast.ClassDef):
                _collect(node.body, f"{key}.{node.name}" if key else node.name)

    _collect(tree.body, "")
    return out


def _keep_live_attr(baseline, name, old_val, new_val, attr_src) -> bool:
    """True when a plain data attribute keeps its LIVE value across a swap:
    its source expression is unchanged against the baseline, or (no baseline)
    the compiled value is the empty shape of runtime-populated state."""
    if attr_src is not None and baseline is not None and name in attr_src and name in baseline:
        return baseline[name] == attr_src[name]
    return ((new_val is None or _is_empty_value(new_val))
            and not (old_val is None or _is_empty_value(old_val)))


def _stamp_attr_src(obj, attrs) -> None:
    try:
        if isinstance(obj, types.ModuleType):
            obj.__dict__["__hotswap_attr_src__"] = dict(attrs)
        else:
            type.__setattr__(obj, "__hotswap_attr_src__", dict(attrs))
    except Exception:
        pass


def _apply_attr_map(module: types.ModuleType, src_map: dict) -> None:
    """Stamp a precomputed _attr_source_map onto a module and its classes."""
    _stamp_attr_src(module, src_map.get("", {}))
    for qual, attrs in src_map.items():
        if not qual:
            continue
        obj = module
        for part in qual.split("."):
            obj = getattr(obj, part, None)
            if obj is None:
                break
        if isinstance(obj, type) and getattr(obj, "__module__", None) == module.__name__:
            _stamp_attr_src(obj, attrs)


def stamp_module_baseline(module: types.ModuleType, source: str = None) -> None:
    """Record the current source expressions of the module's data bindings
    and of every class defined in it (nested included) as the hotswap
    baseline. `source` defaults to the module's file on disk."""
    if source is None:
        f = getattr(module, "__file__", None)
        if not f:
            return
        source = Path(f).read_text(encoding="utf-8")
    _apply_attr_map(module, _attr_source_map(source))


def _repoint_attribute_bindings(module: types.ModuleType, source: str, live_by_name: dict) -> None:
    """Module-level `holder.attr = Name` statements re-ran during the exec and
    bound the THROWAWAY object (meltygui.py: `Core.melty = Melty`). Re-point each
    at the live object the module dict holds for that name."""
    if not live_by_name:
        return
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not isinstance(value, ast.Name) or value.id not in live_by_name:
            continue
        live = live_by_name[value.id]
        for target in targets:
            if not isinstance(target, ast.Attribute):
                continue
            try:
                holder = eval(compile(ast.Expression(target.value), "<hotswap>", "eval"),
                              module.__dict__)
                if getattr(holder, target.attr, None) is not live:
                    setattr(holder, target.attr, live)
            except Exception:
                continue


def _hotswap_class(old_cls: type, new_cls: type, src_map: dict = None,
                   qualname: str = None, force: bool = False) -> None:
    """Patch an existing class in place with new methods and attributes.

    Plain data attributes follow the state-preservation rule above
    (`_keep_live_attr`, keyed by `src_map[qualname]`); `force=True` (rollback
    to a snapshot) writes every member unconditionally. Nested classes are
    patched recursively so their identity survives too."""
    attr_src = src_map.get(qualname) if (src_map and qualname) else None
    baseline = vars(old_cls).get("__hotswap_attr_src__") if not force else None
    _is_enum = isinstance(old_cls, EnumMeta)
    # Pure-Python mixins can change without replacing held instances. Let
    # Python reject incompatible C/slot layouts before any methods are patched.
    bases = vars(new_cls).get("__hotswap_bases__", new_cls.__bases__)
    if old_cls.__bases__ != bases:
        old_cls.__bases__ = bases

    for name in list(vars(old_cls)):
        if name.startswith("__") and name.endswith("__"):
            continue
        if isinstance(vars(old_cls).get(name), types.MemberDescriptorType):
            # Slot descriptor: deleting it or removing the slot breaks every live
            # instance (AttributeError on access) - the descriptor can't be
            # removed in place anyway.
            continue
        if name not in vars(new_cls):
            try:
                delattr(old_cls, name)
            except AttributeError:
                pass

    for name, new_val in vars(new_cls).items():
        # __class__ is the metaclass slot, not a reconcilable member - a class
        # that defines `__class__` as a property (transparent-proxy pattern,
        # e.g. _LazyMode) puts it in vars(); setattr(old_cls, '__class__', prop)
        # then raises "must be set to a class". Never patch it in place.
        if name in ("__dict__", "__weakref__", "_instances", "__class__", "__hotswap_bases__"):
            continue
        if _is_enum and name in _ENUM_INTERNALS:
            continue

        old_val = vars(old_cls).get(name)

        if (isinstance(new_val, types.MemberDescriptorType)
                or isinstance(old_val, types.MemberDescriptorType)):
            # Slot descriptors are tied to their defining class. Copying the
            # new class's onto the old one makes EVERY slot access on existing
            # instances raise "descriptor doesn't apply" (the stale-LiveHandle
            # crash). The old class keeps its own descriptors - the slot
            # layout can't change in place.
            continue

        if (isinstance(old_val, types.FunctionType)
                and isinstance(new_val, types.FunctionType)):
            if not (old_val.__qualname__.startswith(old_cls.__qualname__ + ".")
                    and new_val.__qualname__.startswith(new_cls.__qualname__ + ".")):
                # A function-valued attribute (e.g. view_func=draw_text) is
                # a closure, not a method defined by this class. Rebind it;
                # patching its code would mutate the shared renderer itself.
                setattr(old_cls, name, new_val)
                continue
            patch_function(old_val, new_val, force=force)
        elif type(old_val) is staticmethod and type(new_val) is staticmethod:
            patch_function(old_val.__func__, new_val.__func__, force=force)
        elif type(old_val) is classmethod and type(new_val) is classmethod:
            patch_function(old_val.__func__, new_val.__func__, force=force)
        elif isinstance(new_val, property):
            try:
                setattr(old_cls, name, new_val)
            except (AttributeError, TypeError):
                pass
        elif (isinstance(old_val, type) and isinstance(new_val, type)
              and old_val is not new_val
              and getattr(new_val, "__qualname__", "").startswith(new_cls.__qualname__ + ".")):
            # Nested class: patch in place (identity + runtime state survive).
            _hotswap_class(old_val, new_val, src_map=src_map,
                           qualname=f"{qualname}.{name}" if qualname else None,
                           force=force)
        else:
            if old_val is new_val:
                continue
            if not force and _keep_live_attr(baseline, name, old_val, new_val, attr_src):
                continue
            try:
                setattr(old_cls, name, new_val)
            except (AttributeError, TypeError):
                pass

    if attr_src is not None and not force:
        _stamp_attr_src(old_cls, attr_src)

    # AFTER the attribute loop: an edited enum __init__ (Mode's, which derives
    # `unwrapped` from the value) is patched above, and the member state copied
    # below was produced by the NEW body running under it.
    if isinstance(old_cls, EnumMeta):
        _reconcile_enum_members(old_cls, new_cls)


def _is_empty_value(value) -> bool:
    """An empty container — the shape a member has before module-level code
    populates it (see the class-route guard in _reconcile_enum_members)."""
    return isinstance(value, (dict, list, tuple, set, frozenset, str)) and not value


def _reconcile_enum_members(old_cls: type, new_cls: type) -> None:
    """Refresh a live enum's MEMBERS after its class body was recompiled.

    Enum members are shared by identity, not by copy: `Mode.CODE_UI` is ONE
    object that every view, draw_state kwarg (`current_mode`) and Modes handle
    holds a reference to. `_hotswap_class`'s normal attribute loop can't touch
    them — EnumMeta.__setattr__ refuses to reassign a member ("cannot reassign
    member"), so the setattr silently lands in its except and the recompiled
    values never reach the app. That's why editing mode.py used to need a
    restart even though the swap reported success.

    Rather than swap in the throwaway class's members (which would strand every
    reference already held), the EXISTING member objects are mutated in place:
    each keeps its identity and simply starts reporting the new `_value_` (plus
    whatever the enum's `__init__` derived from it — `Mode.unwrapped`). Every
    holder therefore sees the edit with no per-view update at all.

    Members ADDED by the edit are constructed onto the live class (the enum
    registries have to be extended by hand — EnumMeta only builds them at class
    creation). Members REMOVED are left in place: something in the app may still
    hold one, and a dangling reference is worse than a stale one.

    `new_cls` may also be a `_snapshot_class` clone carrying `_enum_member_state_`
    — the rollback direction, restoring the pre-swap state the same way.
    """
    snapshot = getattr(new_cls, "_enum_member_state_", None)
    if isinstance(snapshot, dict):
        new_state = snapshot
    elif isinstance(new_cls, EnumMeta):
        new_state = {name: dict(vars(m)) for name, m in new_cls.__members__.items()}
    else:
        return

    changed = []
    added = []
    for name, state in new_state.items():
        old_m = old_cls.__members__.get(name)
        if old_m is None:
            added.append((name, state))
            continue
        # `state` is the full copy of the fresh member's __dict__ (_name_,
        # _value_, and whatever the enum's __init__ derived - Mode.unwrapped),
        # so replacing wholesale also drops attrs the new body stopped setting.
        # EXCEPT when the copied member is empty and the live one isn't: a
        # member the module fills after the class body (`CODE = {}` populated
        # by a later call) would be blanked by a wholesale copy.
        # Empty-over-nonempty is never a change worth applying; genuinely
        # emptying a member needs a restart.
        merged = dict(state)
        for key, live_val in vars(old_m).items():
            if _is_empty_value(merged.get(key)) and not _is_empty_value(live_val):
                merged[key] = live_val
        if vars(old_m) == merged:
            continue
        old_m.__dict__.clear()
        old_m.__dict__.update(merged)
        # ...except __objclass__, which the copied state points at the
        # throwaway class. The member belongs to the LIVE class.
        old_m.__objclass__ = old_cls
        changed.append(old_m)

    for name, state in added:
        try:
            member = object.__new__(old_cls)
            member.__dict__.update(state)
            member._name_ = name
            member.__objclass__ = old_cls
            # type.__setattr__ bypasses EnumMeta's "cannot reassign member"
            # guard, which also blocks the initial ASSIGNMENT of a new one.
            type.__setattr__(old_cls, name, member)
            old_cls._member_map_[name] = member
            if name not in old_cls._member_names_:
                old_cls._member_names_.append(name)
            changed.append(member)
        except Exception as e:
            print(f"[hotswap] could not add enum member {old_cls.__name__}.{name}: {e}")

    if not changed:
        return
    # Value lookup (Mode(value)) indexes members by value at class creation.
    # Mode's values are dicts - unhashable - so the map only ever holds the
    # hashable ones and py3.12 keeps the rest in _unhashable_values_ for
    # _missing_ to scan; rebuild both from the current state.
    try:
        old_cls._value2member_map_ = {}
        unhashable = [] if hasattr(old_cls, "_unhashable_values_") else None
        for m in old_cls.__members__.values():
            try:
                old_cls._value2member_map_[m._value_] = m
            except TypeError:
                if unhashable is not None:
                    unhashable.append(m._value_)
        if unhashable is not None:
            old_cls._unhashable_values_ = unhashable
    except Exception as e:
        print(f"[hotswap] enum value map rebuild failed for {old_cls.__name__}: {e}")
