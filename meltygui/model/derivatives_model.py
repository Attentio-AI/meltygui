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
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.runtime import dispatch
from meltygui.model.source_file_model import opened

_document = lru_cache(maxsize=128)(opened)
# While draw_any holds a binding, follow Source's edits to its span across frames.
_view_sites = WeakValueDictionary()


class _Literal(NamedTuple):
    start: tuple
    end: tuple
    value: int | float

    def bind(self, code):
        path = code.co_filename
        owner = _document(path) if path.startswith('/') else code
        if _window.get() is None:
            return Source(owner, self.start, self.end, self.value)
        key = code, path, self
        field = _view_sites.get(key)
        if field is None:
            field = _view_sites[key] = Source(owner, self.start, self.end, self.value)
        _ = field.value  # Subscribe the view and reject edits over the literal.
        return field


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
            # The frame cannot tell us which assignments ran after a branch.
            return dict.fromkeys(params), None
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
    return stores, call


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
            if name not in self.inputs:
                return None
            field, original = self.caller.bind(self.inputs[name])
        if original == value:
            self.fields[name] = field
        return self.fields[name]

    def bind(self, term):
        """Match the running calculation to its original operands. The editor sees the live ones."""
        if isinstance(term, str):
            return self.named(term), self.locals.get(term)
        if isinstance(term, _Literal):
            try:
                return term.bind(self.code), term.value
            except (ValueError, LookupError):
                return None, None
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
            if field is not None:
                fields.setdefault(name, field)
        scope = scope.caller
    return Source(fields)
