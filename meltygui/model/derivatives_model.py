"""Prepare ordinary scalar arithmetic once, then bind each live call to Source."""
import dis
import operator
import sys
from collections.abc import Callable
from functools import lru_cache
from types import FunctionType
from typing import NamedTuple
from weakref import WeakValueDictionary

from meltygui import Expression, Source
from meltygui.core.rendering.gui_prototype import ABSENT, FILLED, _window
from meltygui.core.runtime import dispatch
from meltygui.model.source_file_model import opened
from meltygui.model.tree_model import keys_of

_document = lru_cache(maxsize=128)(opened)
# While draw_any holds a binding, follow Source's edits to its span across frames.
_view_sites = WeakValueDictionary()


class _Literal(NamedTuple):
    start: tuple
    end: tuple
    value: int | float


def _default(document, code, name):
    """Use the live definition's parameter branch, including Source's repeated-name suffix."""
    root = document.tree
    definition = root.tree.under(keys_of(code.co_qualname))
    span = definition.span
    first = code.co_firstlineno  # Includes decorators.
    body = next((line for _, _, line in code.co_lines() if line and line > first), first)
    if span and first <= span[0] + 1 <= body:
        return Source(document, (*definition.path, 'parameters', name))


def _site(code, site, value):
    path = code.co_filename
    if path.startswith('<'):
        return None
    window = _window.get()
    key = code, path, site, value
    try:
        field = _view_sites.get(key) if window is not None else None
        if field is None:
            document = _document(path)
            if isinstance(site, _Literal):
                field = Source(document, site.start, site.end, value)
            else:
                field = _default(document, code, site)
                written = field.value if field is not None else None
                if type(written) is not type(value) or written != value:
                    return None
            if window is not None:
                _view_sites[key] = field
        if window is not None:
            _ = field.value  # Subscribe the view and reject edits over the literal.
        return field
    except (LookupError, TypeError, ValueError):
        return None  # Still loading, no longer current or not a numeric literal.


class _Calculation(NamedTuple):
    run: Callable
    inputs: dict

    def __call__(self, **values):
        return self.run(values)


_BINARY = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv}


def _combine(function, *operands):
    """One Expression per assignment. Repeated reads like gain * gain share a named input."""
    if None in operands:
        return None
    inputs = {}

    def read(term):
        if isinstance(term, _Calculation):
            inputs.update(term.inputs)
            return term.run
        key = term if isinstance(term, str) else f'@{term.start[0]}:{term.start[1]}'
        inputs[key] = term
        return operator.itemgetter(key)

    left = read(operands[0])
    if len(operands) == 1:
        return _Calculation(lambda values: function(left(values)), inputs)
    right = read(operands[1])
    return _Calculation(lambda values: function(left(values), right(values)), inputs)


@lru_cache(maxsize=128)
def _plan(code, here):
    """Keep names and instruction positions only. Equal code can live in different files."""
    params = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
    stores = {}
    stack = []
    keywords = ()
    call = None
    for inst in dis.get_instructions(code):
        if inst.offset > here:
            break
        op, arg = inst.opname, inst.argval
        if inst.is_jump_target or inst.opcode in dis.hasjrel or inst.opcode in dis.hasjabs:
            # A branch obscures earlier assignments, but we can still tell
            # which arguments the active call supplied after the jump.
            stores = None
            stack.clear()
            keywords = ()
        call = None
        if op in ('LOAD_FAST', 'LOAD_FAST_CHECK', 'LOAD_DEREF', 'LOAD_GLOBAL', 'LOAD_NAME'):
            stack.append(arg)
        elif op == 'LOAD_CONST':
            p = inst.positions
            if type(arg) in (float, int) and p.lineno == p.end_lineno and p.col_offset is not None:
                stack.append(_Literal((p.lineno, p.col_offset), (p.end_lineno, p.end_col_offset), arg))
            else:
                stack.append(None)
        elif op in ('STORE_FAST', 'STORE_DEREF', 'STORE_NAME'):
            term = stack.pop() if stack else None
            if stores is not None:
                stores[arg] = None if arg in stores or arg in params else term
        elif op == 'BINARY_OP' and len(stack) >= 2:
            b, a = stack.pop(), stack.pop()
            symbol = inst.argrepr
            if symbol in _BINARY:
                stack.append(_combine(_BINARY[symbol], a, b))
            elif symbol == '**' and isinstance(b, _Literal) and abs(b.value) <= 64:
                stack.append(_combine(lambda x, power=b.value: x ** power, a))
            else:
                stack.append(None)
        elif op == 'UNARY_NEGATIVE' and stack:
            stack.append(_combine(operator.neg, stack.pop()))
        elif op == 'KW_NAMES':
            keywords = code.co_consts[inst.arg]
        elif op == 'CALL':
            if len(stack) > arg:
                split = len(stack) - len(keywords)
                start = len(stack) - arg
                call = stack[start - 1], stack[start:split], dict(zip(keywords, stack[split:]))
                del stack[start - 1:]
            else:
                stack.clear()
            stack.append(None)  # Never replay a call to discover its result.
            keywords = ()
        elif op not in ('PRECALL', 'PUSH_NULL', 'UNARY_POSITIVE', 'EXTENDED_ARG', 'NOP'):
            stack.clear()
    return (stores if stores is not None else dict.fromkeys(params)), call


class _Scope:
    def __init__(self, frame):
        self.frame = frame
        self.code = frame.f_code
        self.locals = frame.f_locals
        self.stores, self.call = _plan(self.code, frame.f_lasti)
        self.fields = {}
        self.inputs = None
        self.caller = None

    def arguments(self):
        self.inputs = {}
        # A retained view runs inside the renderer. Its arguments live at the
        # enclosing Python call to the decorated view.
        frame = self.frame.f_back
        while frame and frame.f_globals.get('__package__') == 'meltygui.core.rendering':
            frame = frame.f_back
        if frame is None:
            return
        caller = _Scope(frame)
        if not caller.call:
            return
        name, positional, keywords = caller.call
        if not isinstance(name, str):
            return
        function = caller.locals.get(name, caller.frame.f_globals.get(name))
        if type(function) is not FunctionType:
            return
        definition = getattr(function, '__gui_definition__', None)
        if dispatch.code(definition[0] if definition else function) is not self.code:
            return
        self.caller = caller
        code = self.code
        self.inputs.update(zip(code.co_varnames[:code.co_argcount], positional))
        if keywords:
            end = code.co_argcount + code.co_kwonlyargcount
            for key in code.co_varnames[code.co_posonlyargcount:end]:
                if key in keywords:
                    self.inputs[key] = keywords[key]

    def omitted(self, name):
        """A window can receive a value or keep its own override without a Python call site."""
        code = self.code
        if name not in code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]:
            return False
        window = _window.get()
        if window is None:
            return self.caller is not None
        cache = window.cache
        for node in reversed(cache.stack):
            if dispatch.code(cache.records[node][2]) is code:
                _, _, overrides = cache.states[node].save_state()
                if name in overrides:
                    return False
                first, arguments = cache.invocations[node]
                break
        else:
            # Immediate views have no retained invocation. Their wrapper is still active.
            frame = self.frame.f_back
            if frame is None or frame.f_globals.get('__name__') != 'meltygui.core.rendering.gui_prototype':
                return self.caller is not None
            call = frame.f_locals
            if 'input_value' not in call or 'kwargs' not in call:
                return False
            first, arguments = call['input_value'], call['kwargs']
        return (name not in FILLED and name not in arguments
                and (name != code.co_varnames[0] or first is ABSENT))

    def named(self, name):
        if name in self.fields:
            return self.fields[name]
        value = self.locals.get(name)
        if type(value) not in (int, float):
            return None
        self.fields[name] = None
        if name in self.stores:
            field, original = self.bind(self.stores[name])
        else:
            if self.inputs is None:
                self.arguments()
            if name in self.inputs:
                field, original = self.caller.bind(self.inputs[name])
            elif self.omitted(name):
                field, original = _site(self.code, name, value), value
            else:
                return None
        if original == value:
            self.fields[name] = field
        return self.fields[name]

    def bind(self, term):
        """Match the running calculation to its original operands. The editor sees the live ones."""
        if isinstance(term, str):
            return self.named(term), self.locals.get(term)
        if isinstance(term, _Literal):
            return _site(self.code, term, term.value), term.value
        if isinstance(term, _Calculation):
            inputs, values = {}, {}
            for key, item in term.inputs.items():
                inputs[key], values[key] = self.bind(item)
                if inputs[key] is None:
                    return None, None
            return Expression(term, **inputs), term.run(values)
        return None, None


def derivatives():
    """Expose the current straight-line calculations and the caller inputs they use."""
    window = _window.get()
    if window is not None:
        window.cache.with_callers()
    scope = _Scope(sys._getframe(1))
    for name in scope.locals:
        scope.named(name)
    fields = {}
    while scope:
        for name, field in scope.fields.items():
            if field is None:
                continue
            if name in fields:
                qualified = name = f'{scope.code.co_name}.{name}'
                index = 1
                while name in fields:
                    name = f'{qualified}#{index}'
                    index += 1
            fields[name] = field
        scope = scope.caller
    return Source(fields)
