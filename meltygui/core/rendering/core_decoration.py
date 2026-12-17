"""`Core.melty`, the Melty handle for modules imported before Melty, and the field
markers `@no_save`, `@exclude` and `@no_save_exclude`.

`@no_save` fields stay out of the session pickle (load_save_v2._suppressed).
`@exclude` fields are hidden from `draw_any` (keyed.attributes).
"""


class _MockNode:
    """A lazy reference to a location reachable from the mock Melty, e.g.
    ``Core.melty.cache.invalidate_all``. Attribute and item access build further
    nodes; writes and calls append to the shared op-log instead of acting."""

    def __init__(self, ops, path):
        object.__setattr__(self, "_ops", ops)
        object.__setattr__(self, "_path", path)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return _MockNode(self._ops, self._path + (("attr", name),))

    def __setattr__(self, name, value):
        self._ops.append((self._path + (("attr", name),), "set", value))

    def __getitem__(self, key):
        return _MockNode(self._ops, self._path + (("item", key),))

    def __setitem__(self, key, value):
        self._ops.append((self._path + (("item", key),), "set", value))

    # Without these, ``x in node`` falls back to the sequence protocol and calls
    # __getitem__(0), __getitem__(1), ... forever. A pre-init collection is empty.
    def __contains__(self, key):
        return False

    def __iter__(self):
        return iter(())

    def __call__(self, *args, **kwargs):
        self._ops.append((self._path, "call", (args, kwargs)))
        return _MockNode(self._ops, self._path + (("call", args, kwargs),))


class MockMelty:
    """Stand-in for ``Melty`` until melty.py imports: this module must not import
    meltygui (circular). Every write and call is logged; ``replay`` applies the log
    to the real Melty, then melty.py sets ``Core.melty = Melty``."""

    def __init__(self):
        object.__setattr__(self, "_ops", [])

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return _MockNode(self._ops, (("attr", name),))

    def __setattr__(self, name, value):
        self._ops.append(((("attr", name),), "set", value))

    @staticmethod
    def _walk(target, path):
        cur = target
        for kind, *rest in path:
            if kind == "attr":
                cur = getattr(cur, rest[0])
            elif kind == "item":
                cur = cur[rest[0]]
            elif kind == "call":
                args, kwargs = rest
                cur = cur(*args, **kwargs)
        return cur

    def _apply(self, target, path, kind, payload):
        if kind == "set":
            container = self._walk(target, path[:-1])
            last_kind, last_arg = path[-1]
            if last_kind == "attr":
                setattr(container, last_arg, payload)
            else:
                container[last_arg] = payload
        elif kind == "call":
            args, kwargs = payload
            self._walk(target, path)(*args, **kwargs)

    def replay(self, target):
        """Apply every recorded op to the real Melty. A failing op is reported and
        skipped: pre-init read chains re-run naturally at runtime."""
        applied = skipped = 0
        for path, kind, payload in self._ops:
            try:
                self._apply(target, path, kind, payload)
                applied += 1
            except Exception as exc:
                skipped += 1
                names = ".".join(str(s[1]) for s in path if len(s) > 1)
                print(f"MockMelty.replay: skipped {kind} on '{names}': {exc!r}")
        return applied, skipped


class Core:
    melty = MockMelty()


def _marker(*attributes):
    """A class decorator adding field names to each of `attributes` on the class,
    merged with what its bases declare. Takes names, or one list, set or tuple."""
    def marker(*args, **kwargs):
        names = set(args[0]) if len(args) == 1 and isinstance(args[0], (list, set, tuple)) else set(args)

        def decorator(cls):
            for attribute in attributes:
                setattr(cls, attribute, getattr(cls, attribute, set()) | names)
            return cls
        return decorator
    return marker


no_save = _marker('__no_save__')
exclude = _marker('__excluded_attrs__')
no_save_exclude = _marker('__excluded_attrs__', '__no_save__')
