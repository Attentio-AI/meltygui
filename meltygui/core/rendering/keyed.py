"""`Keyed`: how a value is read and written as keys and items. `draw_collection` (view/common/dict_view.py)
draws every value that has one, and `draw_any` sends such a value there when no view is nearer.

    keyed_as('Module', keys=lambda module: [name for name, _ in module.named_children()], get=getattr)

A `Keyed` describes the value independently of the view. Supply at most one writer.

    keys(value)             its keys in order: a list, a tuple or a range (indexed, `len`, `.index`)
    get(value, key)         the item; LookupError or AttributeError when the key is gone
    put(value, key, item)   write in place, as with setattr
    replace(value, key, item)   return the updated value to its owner
    count(value)            current key count for checking the shape when the collection runs

Which one a type gets (`keyed`, resolved once a type; the nearest class wins):

1. A `keyed_as` registration: a type, or the `__name__` of one this code should not import.
2. What the class says of itself: a dataclass and a named tuple are keyed by their fields.
3. The built in ones below: dict, list, tuple, deque, SimpleNamespace, DictConversion.
4. Anything with `keys`, `__getitem__` and `__len__`: a mapping, writable when it has `__setitem__`
   (MappingProxyType, UserDict, ChainMap, os.environ, an h5py group, a sqlite row, a DataFrame).

A `__dict__` alone does not select the collection view. Classes and functions have their
own views. Inspect can expand a plain runtime object through `ATTRS` (inspect_state_model.py).
To register that behavior for ordinary instances, use
`keyed_as(Mine, keys=ATTRS.keys, get=getattr, put=setattr)`.

Cost: a dict lookup by type a value. For a dict and a list every function is a C one.
"""
from operator import getitem, setitem

FOUND = {}         # type -> its Keyed or None: filled on demand, cleared by a registration
KEYED = {}         # type or type name -> Keyed: the registrations
DERIVED = [FOUND]  # the caches made from KEYED, cleared by a registration: the router adds its routes


class KeyPath(str):
    """The identity a collection gives the view of one of its items: the text it always was (a
    str, which a saved state is found by), with `parts`, the keys from the top that lead to the
    item, as the Python values they are. A view is declared under the text alone
    (RetainedGui's wrapper takes the parts off); who wants the keys reads them before that."""
    def __new__(cls, text, parts, selection=None):
        made = str.__new__(cls, text)
        made.parts, made.selection = parts, selection
        return made


class LiveKeys:
    """Keys that follow edits in place. Rows must check their shape even when the count agrees."""
    __slots__ = ()

    def updated(self):
        """Whether a new reading of this whole subtree needs checking."""
        raise NotImplementedError

    def changed(self):
        raise NotImplementedError


class Keyed:
    __slots__ = ('keys', 'get', 'put', 'count', 'replace', 'writable')

    def __init__(self, keys, get=getitem, put=None, count=None, *, replace=None, writable=None):
        if put is not None and replace is not None:
            raise TypeError('Choose either put= or replace=')
        self.keys, self.get, self.put = keys, get, put
        self.count = count or (lambda value: len(keys(value)))
        self.replace, self.writable = replace, writable

    def editable(self, value, key):
        return (self.put is not None or self.replace is not None) and (
            self.writable is None or self.writable(value, key))

    def edit(self, value, key, item):
        """Return the owner after one edit. A setter's own return value is ignored."""
        if not self.editable(value, key):
            raise TypeError(f'{key!r} is read only')
        if self.replace is not None:
            return self.replace(value, key, item)
        self.put(value, key, item)
        return value


class Branch:
    """A keyed value at one location. Only a replacement needs a writable path to a parent."""
    __slots__ = ('value', 'access', 'parent', 'key')

    def __init__(self, value, access, parent, key):
        self.value, self.access, self.parent, self.key = value, access, parent, key

    def _editable(self, key, path=()):
        return self.access.editable(self.value, key) and (
            self.access.put is not None or self.parent is None or self.parent._editable(self.key, (key, *path)))

    def _edit(self, target, key, item):
        updated = self.access.edit(target, key, item)
        if updated is not self.value:
            if self.parent is not None:
                self.parent[self.key] = updated
            self.value = updated


def keyed_as(*kinds, keys, get=getitem, put=None, count=None, replace=None, writable=None):
    """Register keys and optional get, plus put(value, key, item) to mutate or replace(value, key, item)
    to return a replacement. Omit both writers for read-only rows. An optional writable(value, key)
    restricts edits to individual keys."""
    found = Keyed(keys, get, put, count, replace=replace, writable=writable)
    for kind in kinds:
        if not isinstance(kind, (type, str)):
            raise TypeError(f'keyed_as takes types and type names, not {kind!r}')
        KEYED[kind] = found
    for cache in DERIVED:
        cache.clear()
    return found


def attributes(value):
    """The public attributes of an object, without those its class hides with `@exclude`."""
    hidden = getattr(value.__class__, '__excluded_attrs__', ())
    return [name for name in vars(value) if name[0] != '_' and name not in hidden]


def _fields(value):
    from dataclasses import fields
    return [field.name for field in fields(value)]


def _record(value, key, item):
    from dataclasses import replace
    return replace(value, **{key: item})


def _tuple(value, key, item):
    if key < 0:
        key += len(value)
    if not 0 <= key < len(value):
        raise IndexError(key)
    return (*value[:key], item, *value[key + 1:])


ITEMS = keyed_as(dict, keys=list, put=setitem, count=len)
MAPPING = Keyed(lambda value: list(value.keys()), put=setitem, count=len)
FROZEN_MAPPING = Keyed(MAPPING.keys, count=len)
SEQUENCE = keyed_as(list, 'deque', keys=lambda value: range(len(value)), put=setitem, count=len)
FROZEN_SEQUENCE = keyed_as(tuple, keys=SEQUENCE.keys, count=len, replace=_tuple,
                           writable=lambda value, key: type(value) is tuple)
ATTRS = keyed_as('SimpleNamespace', 'DictConversion', keys=attributes, get=getattr, put=setattr)
FIELDS = Keyed(_fields, getattr, setattr)
FROZEN_FIELDS = Keyed(_fields, getattr, replace=_record, writable=lambda value, key: value.__dataclass_fields__[key].init)
NAMED = Keyed(lambda value: value._fields, getattr, replace=lambda value, key, item: value._replace(**{key: item}))


def resolve(kind):
    for base in kind.__mro__[:-1]:
        found = KEYED.get(base) or KEYED.get(base.__name__)
        if found is not None:
            return found
        own = vars(base)
        if '__dataclass_fields__' in own:
            return FROZEN_FIELDS if base.__dataclass_params__.frozen else FIELDS
        if '_fields' in own and issubclass(base, tuple):
            return NAMED
    if all(hasattr(kind, name) for name in ('keys', '__getitem__', '__len__')):
        return MAPPING if hasattr(kind, '__setitem__') else FROZEN_MAPPING
    return None


def keyed(kind):
    """The `Keyed` of the type `kind`, or None when its values are not collections."""
    try:
        return FOUND[kind]
    except KeyError:
        found = FOUND[kind] = resolve(kind)
        return found
