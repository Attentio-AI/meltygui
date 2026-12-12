"""Dispatchers: a function's code swapped in place for one that asks what to run.

    record = instrument(chip, asker)        # any Python function: no decorator, no change where it is defined

`chip` stays the object it was, with its defaults and its closure, so every reference to it, taken
before or after, runs the dispatcher. That one has the function's own signature and does one thing:

    if asker.on:  return asker.call(record, args, kwargs)       # the asker runs what it likes, around what it likes
    else:         return record.original(...)                   # the code the function had

For an asker with `unbound`, a replacement receives exactly the positional and keyword
arguments written by the caller. The original still binds defaults when it actually runs.

`record.original` is a function with that code, the same globals and the same closure cells. This
file knows functions and nothing of who asks: an asker is any object with `on` and `call`.

- A function written in C has no code to swap: `instrument` raises TypeError.
- A source edit swaps code too (core/definition_hotswap.py). It reads and writes a function's code
  through `code` and `recode` here, so an edit of an instrumented function reaches the kept original
  and the dispatcher is made again for the new signature.

A dispatcher that preserves the call as written packs arguments even outside a styled scope.
View dispatchers bind the wrapper signature directly.

Levers: `source` writes the dispatcher (what it tests and what it hands the asker); `TEMPLATES`
keeps one compiled per signature; a signature that cannot be written out (a parameter of a
generator expression) gets the `*args, **kwargs` form.
"""
import types
import warnings
import weakref

VARARGS, VARKEYWORDS = 0x04, 0x08       # code flags: the function takes *args, **kwargs
# What stands in the dispatcher's source for the three objects it holds as constants.
ASKER, RECORD, ORIGINAL = '\0dispatch asker', '\0dispatch record', '\0dispatch original'
# (parameter layout, free variables) -> the dispatcher's code before its constants are filled in.
TEMPLATES = {}


class Record:
    """One instrumented function: `function` is the live object, `original` runs the code it had,
    `asker` is asked for each call while it is on.
    The function's code holds this record, so the record holds the function weakly (`live`, called
    to read it: what an asker does for each call): an instrumented function is no cycle, and goes
    with its last name as any other does."""
    __slots__ = ('live', 'original', 'asker')

    def __init__(self, function, original, asker):
        self.live, self.original, self.asker = weakref.ref(function), original, asker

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
    consts = function.__code__.co_consts
    return consts[-1] if consts and consts[-1].__class__ is Record else None


def layout(code):
    """A code object's parameters: (positional only, positional, keyword only, *name, **name)."""
    names, count, only = code.co_varnames, code.co_argcount, code.co_kwonlyargcount
    rest = iter(names[count + only:])
    return (names[:code.co_posonlyargcount], names[code.co_posonlyargcount:count], names[count:count + only],
            next(rest) if code.co_flags & VARARGS else None, next(rest) if code.co_flags & VARKEYWORDS else None)


def source(code, unbound):
    """The dispatcher for `code`, as source: the same parameters, the call handed to the asker
    while it is on, else passed to the original as it came. The free variables are named (after
    the return, so they cost nothing) because a function takes only code with as many as it has cells."""
    if unbound:
        cells = ', '.join(f'cell{i}' for i in range(len(code.co_freevars)))
        return (f'def factory({cells}):\n'
                '    def dispatcher(*args, **kwargs):\n'
                f'        return {RECORD!r}.forward(args, kwargs)\n'
                f'        {cells}\n'
                '    return dispatcher\n')
    before, positional, only, star, stars = layout(code)
    names = before + positional + only + tuple(name for name in (star, stars) if name)
    if not all(name.isidentifier() for name in names + code.co_freevars):
        before, positional, only, star, stars = (), (), (), 'args', 'kwargs'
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
            f'        if {ASKER!r}.on:\n'
            f'            return {ASKER!r}.call({RECORD!r}, ({"".join(name + ", " for name in passed)}), {keywords})\n'
            f'        return {ORIGINAL!r}({onward})\n'
            + (f'        {held}\n' if held else '') +
            '    return dispatcher\n')


def dispatcher(code, record):
    """The code that takes the place of `code` in `record.function`."""
    unbound = getattr(record.asker, 'unbound', False)
    key = (len(code.co_freevars),) if unbound else (layout(code), code.co_freevars)
    template = TEMPLATES.get(key)
    if template is None:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', SyntaxWarning)      # (the stand-ins are strings that are called)
            factory = compile(source(code, unbound), '<dispatcher>', 'exec')
        made = next(const for const in factory.co_consts if isinstance(const, types.CodeType))
        template = TEMPLATES[key] = next(const for const in made.co_consts if isinstance(const, types.CodeType))
    filled = {ASKER: record.asker, RECORD: record, ORIGINAL: record.original}
    consts = tuple(filled.get(const, const) if const.__class__ is str else const for const in template.co_consts)
    return template.replace(co_consts=consts + (record,), co_name=code.co_name, co_qualname=code.co_qualname,
                            co_filename=f'<dispatcher of {code.co_qualname}>')


def instrument(function, asker):
    """Swap `function`'s code for a dispatcher that asks `asker`, once: the record it has."""
    if not isinstance(function, types.FunctionType):
        raise TypeError(f'{getattr(function, "__qualname__", function)!r} has no Python code to swap: '
                        'only a function written in Python can be named')
    record = recorded(function)
    if record is not None:
        if record.asker is not asker:
            raise ValueError(f'{function.__qualname__} is already asked for by another asker')
        return record
    code = function.__code__
    original = types.FunctionType(code, function.__globals__, function.__name__, function.__defaults__, function.__closure__)
    original.__kwdefaults__ = function.__kwdefaults__
    original.__qualname__, original.__module__, original.__doc__ = function.__qualname__, function.__module__, function.__doc__
    record = Record(function, original, asker)
    function.__code__ = dispatcher(code, record)
    if getattr(asker, 'unbound', False) and not hasattr(function, '__wrapped__'):
        original.__annotations__ = function.__annotations__
        function.__wrapped__ = original
    return record


def restore(function):
    """Give `function` its own code back."""
    record = recorded(function)
    if record is not None:
        function.__code__ = record.original.__code__
        if getattr(function, '__wrapped__', None) is record.original:
            del function.__wrapped__


def sync(function):
    """A hot edit changed the signature. Inspection and other dispatchers use the original directly."""
    record = recorded(function)
    if record is not None:
        record.defaults(function)
        record.original.__annotations__ = function.__annotations__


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

