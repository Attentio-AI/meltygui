"""Dispatchers: a function's code swapped in place for one that asks what to run.

    record = instrument(chip, asker)        # any Python function: no decorator, no change where it is defined

`chip` stays the object it was, with its defaults and its closure, so every reference to it, taken
before or after, runs the dispatcher. That one has the function's own signature and does one thing:

    if asker.on:  return asker.call(record, args, kwargs)       # the asker runs what it likes, around what it likes
    else:         return record.original(...)                   # the code the function had

A function instrumented as `written` hands the asker exactly the positional and keyword
arguments the caller wrote, for a replacement to bind as its own; the original still binds
its defaults when it runs. Ask for it only where a replacement is run: it packs every call.

`record.original` is a function with that code, the same globals and the same closure cells. This
file knows functions and nothing of who asks: an asker is any object with `on` and `call`.

- A function written in C has no code to swap: `instrument` raises TypeError.
- A source edit swaps code too (core/definition_hotswap.py). It reads and writes a function's code
  through `code` and `recode` here, so an edit of an instrumented function reaches the kept original
  and the dispatcher is made again for the new signature.

Cost of a call while the asker is off (Python 3.12, this machine, a value and three
keywords): +30 ns with the function's own parameters, +250 ns as `written`. A function nobody
instrumented costs nothing. An asker that gives `scope`, a ContextVar and the value that means
off, is tested in the dispatcher itself; any other is asked for `on`.

Levers: `source` writes the dispatcher (what it tests and what it hands the asker); `TEMPLATES`
keeps one compiled per signature; a signature that cannot be written out (`nameable`: a
parameter of a generator expression, a keyword) is instrumented as `written`.
"""
import keyword
import types
import unicodedata
import warnings
import weakref
from functools import lru_cache

VARARGS, VARKEYWORDS = 0x04, 0x08       # code flags: the function takes *args, **kwargs
# What stands in the dispatcher's source for the three objects it holds as constants.
ASKER, RECORD, ORIGINAL = '\0dispatch asker', '\0dispatch record', '\0dispatch original'
SCOPE, OFF = '\0dispatch scope', '\0dispatch off'      # an asker's `scope`: the ContextVar and its off value
# (parameter layout, free variables) -> the dispatcher's code before its constants are filled in.
TEMPLATES = {}


class Record:
    """One instrumented function: `function` is the live object, `original` runs the code it had,
    `asker` is asked for each call while it is on.
    The function's code holds this record, so the record holds the function weakly (`live`, called
    to read it: what an asker does for each call): an instrumented function is no cycle, and goes
    with its last name as any other does."""
    __slots__ = ('live', 'original', 'asker', 'written')

    def __init__(self, function, original, asker, written=False):
        self.live, self.original, self.asker, self.written = weakref.ref(function), original, asker, written

    function = property(lambda self: self.live())

    def defaults(self, live):
        original = self.original
        if original.__defaults__ is not live.__defaults__:
            original.__defaults__ = live.__defaults__
        if original.__kwdefaults__ is not live.__kwdefaults__:
            original.__kwdefaults__ = live.__kwdefaults__
        return original

    def forward(self, args, kwargs):
        original = self.defaults(self.live())
        if self.asker.on:
            return self.asker.call(self, args, kwargs)
        return original(*args, **kwargs)


def recorded(function):
    """The record of an instrumented function, or None. (A dispatcher's last constant is its record;
    code written over it by anything else has none, and the function is plain again.)"""
    return record_at(function.__code__)


def record_at(body):
    consts = body.co_consts
    return consts[-1] if consts and type(consts[-1]) is Record else None


def body(function):
    """The Python body of a view or plain function."""
    if type(function) is types.FunctionType:
        return getattr(function, '__gui_definition__', (function,))[0]


trace_target = None
_choosers = {}


def chooser(method):
    """Mark a call(record, args, kwargs) that forwards to its local target."""
    _choosers[id(method.__code__)] = method.__code__
    return method


def forwarded(frame, executed):
    """The written caller, public function and actual body. Only cross a proven forwarding chain."""
    outer = frame
    record = target = None
    if outer and _choosers.get(id(outer.f_code)) is outer.f_code:
        local = outer.f_locals
        record = local['record']
        target = local.get('target')
        outer = outer.f_back
    if outer and outer.f_code is Record.forward.__code__:
        owner = outer.f_locals['self']
        if record is not None and record is not owner:
            return frame, None, None
        record, outer = owner, outer.f_back
    entry = outer and record_at(outer.f_code)
    if entry is not None and (record is None or record is entry):
        public = entry.live()
        if public is not None and public.__code__ is outer.f_code:
            actual = body(public if target is None or target is entry.original else target)
            if actual is not None and code(actual) is executed:
                return outer.f_back, public, actual
    return frame, None, None


def caller(frame, executed):
    """A view crosses the renderer. Only plain helpers return directly to Python."""
    direct = True
    while frame and frame.f_globals.get('__package__') == 'meltygui.core.rendering':
        frame, direct = frame.f_back, False
    frame, public, actual = forwarded(frame, executed)
    return frame, public, actual, direct


def layout(code):
    """A code object's parameters: (positional only, positional, keyword only, *name, **name)."""
    names, count, only = code.co_varnames, code.co_argcount, code.co_kwonlyargcount
    rest = iter(names[count + only:])
    return (names[:code.co_posonlyargcount], names[code.co_posonlyargcount:count], names[count:count + only],
            next(rest) if code.co_flags & VARARGS else None, next(rest) if code.co_flags & VARKEYWORDS else None)


_OMITTED = object()


def _slots():
    return locals()


@lru_cache(maxsize=256)
def _binder(shape, defaults, kwdefaults):
    """Keep just the parameter layout. No reference to the target, its defaults or its closure."""
    before, positional, only, star, stars = shape
    names = before + positional + only + tuple(name for name in (star, stars) if name)
    body = _slots.__code__
    flags = body.co_flags | (VARARGS if star else 0) | (VARKEYWORDS if stars else 0)
    template = body.replace(co_varnames=names, co_nlocals=len(names), co_flags=flags,
                            co_argcount=len(before) + len(positional), co_posonlyargcount=len(before),
                            co_kwonlyargcount=len(only))
    binder = types.FunctionType(template, {}, argdefs=(_OMITTED,) * defaults)
    binder.__kwdefaults__ = dict.fromkeys(kwdefaults, _OMITTED)
    return binder


def bind(function, args, kwargs, *, view=False):
    """Let Python place supplied origin labels in parameter slots, leaving defaults absent."""
    shape = layout(code(function))
    before, positional, only, _, rest = shape
    if view:
        # The renderer can fill any parameter and consume additional view options.
        defaults, kwdefaults = len(before) + len(positional), only
        if rest is None:
            kwargs = {key: value for key, value in kwargs.items() if key in positional + only}
    else:
        defaults = len(function.__defaults__ or ())
        kwdefaults = tuple(key for key in function.__kwdefaults__ or () if type(key) is str and key in only)
    bound = _binder(shape, defaults, kwdefaults)(*args, **kwargs)
    return {name: label for name, label in bound.items() if label is not _OMITTED}


def source(code, written, scoped):
    """The dispatcher for `code`, as source: the same parameters, the call handed to the asker
    while it is on, else passed to the original as it came (`written`: every call packed and
    handed to `Record.forward`). The free variables are named (after the return, so they cost
    nothing) because a function takes only code with as many as it has cells."""
    if written:
        cells = ', '.join(f'cell{i}' for i in range(len(code.co_freevars)))
        return (f'def factory({cells}):\n'
                '    def dispatcher(*args, **kwargs):\n'
                f'        return {RECORD!r}.forward(args, kwargs)\n'
                f'        {cells}\n'
                '    return dispatcher\n')
    before, positional, only, star, stars = layout(code)
    parameters = list(before) + ['/'] * bool(before) + list(positional)
    parameters += ['*' + star] if star else ['*'] * bool(only)
    parameters += list(only) + (['**' + stars] if stars else [])
    passed = list(before + positional) + (['*' + star] if star else [])
    onward = ', '.join(passed + [f'{name}={name}' for name in only] + (['**' + stars] if stars else []))
    if only:
        keywords = '{' + ', '.join([f'{name!r}: {name}' for name in only] + (['**' + stars] if stars else [])) + '}'
    else:
        keywords = stars or '{}'
    held = '; '.join(code.co_freevars)
    return (f'def factory({", ".join(code.co_freevars)}):\n'
            f'    def dispatcher({", ".join(parameters)}):\n'
            + (f'        if {SCOPE!r}.get() is not {OFF!r}:\n' if scoped else f'        if {ASKER!r}.on:\n') +
            f'            return {ASKER!r}.call({RECORD!r}, ({"".join(name + ", " for name in passed)}), {keywords})\n'
            f'        return {ORIGINAL!r}({onward})\n'
            + (f'        {held}\n' if held else '') +
            '    return dispatcher\n')


def nameable(code):
    """Whether a dispatcher can be written with the parameters of `code`, each name as it is: not
    the `.0` of a generator expression, no keyword, and none the compiler refuses or respells."""
    before, positional, only, star, stars = layout(code)
    names = before + positional + only + tuple(name for name in (star, stars) if name) + code.co_freevars
    return all(name.isidentifier() and not keyword.iskeyword(name) and name != '__debug__'
               and unicodedata.normalize('NFKC', name) == name for name in names)


def dispatcher(code, record):
    """The code that takes the place of `code` in `record.function`. Parameters that cannot be
    written out make it `written` from here on: that form names none of them."""
    if not record.written and not nameable(code):
        record.written = True
    scope = getattr(record.asker, 'scope', None)
    key = (len(code.co_freevars),) if record.written else (layout(code), code.co_freevars, scope is not None)
    template = TEMPLATES.get(key)
    if template is None:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', SyntaxWarning)      # (the stand-ins are strings that are called)
            factory = compile(source(code, record.written, scope is not None), '<dispatcher>', 'exec')
        made = next(const for const in factory.co_consts if isinstance(const, types.CodeType))
        template = TEMPLATES[key] = next(const for const in made.co_consts if isinstance(const, types.CodeType))
    filled = {ASKER: record.asker, RECORD: record, ORIGINAL: record.original}
    if scope is not None:
        filled[SCOPE], filled[OFF] = scope
    consts = tuple(filled.get(const, const) if const.__class__ is str else const for const in template.co_consts)
    return template.replace(co_consts=consts + (record,), co_name=code.co_name, co_qualname=code.co_qualname,
                            co_filename=f'<dispatcher of {code.co_qualname}>')


def instrument(function, asker, written=False):
    """Swap `function`'s code for a dispatcher that asks `asker`, once: the record it has.
    `written`: the asker is handed each call as the caller wrote it, from here on."""
    if not isinstance(function, types.FunctionType):
        raise TypeError(f'{getattr(function, "__qualname__", function)!r} has no Python code to swap: '
                        'only a function written in Python can be named')
    record = recorded(function)
    if record is not None:
        if record.asker is not asker:
            raise ValueError(f'{function.__qualname__} is already asked for by another asker')
        if written and not record.written:
            record.written = True
            function.__code__ = dispatcher(record.original.__code__, record)
            expose(function, record)
        return record
    code = function.__code__
    original = types.FunctionType(code, function.__globals__, function.__name__, function.__defaults__, function.__closure__)
    original.__kwdefaults__ = function.__kwdefaults__
    original.__qualname__, original.__module__, original.__doc__ = function.__qualname__, function.__module__, function.__doc__
    record = Record(function, original, asker, written)
    function.__code__ = dispatcher(code, record)
    expose(function, record)
    return record


def expose(function, record):
    """A dispatcher that packs its call has no parameters to show: inspection is sent to the
    original, with the defaults the function has now."""
    if record.written:
        record.defaults(function)
        if not hasattr(function, '__wrapped__'):
            record.original.__annotations__ = function.__annotations__
            function.__wrapped__ = record.original


def restore(function):
    """Give `function` its own code back."""
    record = recorded(function)
    if record is not None:
        function.__code__ = record.original.__code__
        if getattr(function, '__wrapped__', None) is record.original:
            del function.__wrapped__


def default(function, name, inside, value):
    """Make `value` the default of the parameter `name`, or the item under the keys `inside` of it."""
    body, keyword = code(function), function.__kwdefaults__
    if keyword and name in keyword:
        top, at = keyword, name
    else:
        top, names = list(function.__defaults__ or ()), body.co_varnames[:body.co_argcount]
        at = names.index(name) - len(names) + len(top) if name in names else -1
        if at < 0:
            return
    try:
        held, key = top, at
        for step in inside:
            held, key = held[key], step
        held[key] = value
    except (LookupError, TypeError):
        return                      # the live default is not what the text says: left as it is
    if top is not keyword:
        function.__defaults__ = tuple(top)


def sync(function):
    """A hot edit changed the signature. Inspection and other dispatchers use the original directly."""
    record = recorded(function)
    if record is not None:
        record.defaults(function)
        record.original.__annotations__ = function.__annotations__
        expose(function, record)


def code(function):
    """The code `function` runs as its own: the kept original's when it is instrumented."""
    record = recorded(function)
    return function.__code__ if record is None else record.original.__code__


def recode(function, replacement):
    """Give `function` other code, as a source edit does: the kept original takes it when the
    function is instrumented, and its dispatcher is made again for the new parameters."""
    record = recorded(function)
    if record is None:
        function.__code__ = replacement
    else:
        record.original.__code__ = replacement
        function.__code__ = dispatcher(replacement, record)
        expose(function, record)

