"""Bind ordinary Python values and arithmetic to Source at the live call."""
import dis
import operator
import sys
from collections.abc import Callable
from functools import lru_cache
from io import StringIO
from itertools import takewhile
from json import dumps
from tokenize import COMMENT, ENDMARKER, NEWLINE, NL, TokenError, generate_tokens
from types import FunctionType, ModuleType
from typing import NamedTuple
from weakref import WeakValueDictionary

from meltygui import Expression, Source
from meltygui.core.rendering._gui_native import Identities, NativeState
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.runtime import dispatch
from meltygui.model import inspect_call_model as calls
from meltygui.model import inspect_literal_model as literals
from meltygui.model import inspect_state_model as runtime
from meltygui.model.live_dict_model import LiveDict
from meltygui.model.origin_model import (
    MATH,
    MISSING,
    Arg,
    Calc,
    Live,
    Map,
    Pack,
    Recording,
    Site,
    _attribute,
    _Opaque,
    _Partial,
    _same,
    recorded,
)
from meltygui.model.source_binding_model import (
    _SCALARS,
    _VALUES,
    Bindings,
    _arguments,
    _Attribute,
    _AttributeRef,
    _branch,
    _ClassRef,
    _Dependencies,
    _ItemRef,
    _literal_text,
    _Located,
    _Member,
    _ModuleRef,
    _path_key,
    _sites,
    _source_span,
    _Tuple,
    _unpack_line,
    literal,
)
from meltygui.model.source_expression_model import _Dual, _extreme, _Observed
from meltygui.model.source_file_model import File, opened
from meltygui.model.tree_model import keys_of

_document = lru_cache(maxsize=128)(opened)
_view_sites = WeakValueDictionary()
_MEASURED = object()  # One assignment with a known result, e.g. native text measurement.


class _Literal(NamedTuple):
    start: tuple
    end: tuple
    value: int | float | bool | str
    offset: int | None = None


class _Item(NamedTuple):
    name: str
    keys: tuple

    @property
    def label(self):
        labels = (dumps(key, ensure_ascii=False) if type(key) is str else repr(key) for key in self.keys)
        return self.name + ''.join(f'[{label}]' for label in labels)


class _Keys(NamedTuple):
    value: tuple
    site: tuple
    offset: int | None = None


class _Unpack(NamedTuple):
    base: object
    indices: tuple


def _packed(term):
    return type(term) is tuple or (isinstance(term, _Keys) and type(term.value) is tuple)


def _parts(term):
    if type(term) is tuple:
        return term
    # CPython folds a constant tuple into one instruction. Keep each
    # component distinct even when several use the same numeric constant.
    return tuple(_Literal((*term.site, i), (), value, term.offset) if type(value) in _SCALARS
                 else _Keys(value, (*term.site, i), term.offset) if type(value) is tuple else None
                 for i, value in enumerate(term.value))


@lru_cache(maxsize=128)
def _elements(text):
    """Character spans of tuple elements in an inline argument or unpacking."""
    offsets = [0]
    for line in text.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    tokens = [t for t in generate_tokens(StringIO(text).readline)
              if t.type not in (COMMENT, ENDMARKER, NEWLINE, NL)]
    depth, start, end, spans = 0, None, None, []
    while tokens and tokens[0].string == '(':
        for i, token in enumerate(tokens):
            depth += int(token.string == '(') - int(token.string == ')')
            if not depth:
                break
        if i != len(tokens) - 1:
            break
        tokens = tokens[1:-1]
        if not tokens:
            return []
    for token in tokens:
        word = token.string
        if word == ',' and depth == 0:
            if start is None:
                raise ValueError('Empty tuple component')
            spans.append((start, end))
            start = None
            continue
        if start is None:
            start = offsets[token.start[0] - 1] + token.start[1]
        end = offsets[token.end[0] - 1] + token.end[1]
        depth += int(word in ('(', '[', '{')) - int(word in (')', ']', '}'))
    if start is not None:
        if not spans:
            raise ValueError('Expected a tuple')
        spans.append((start, end))
    if depth or not tokens:
        raise ValueError('Incomplete tuple')
    return spans


def _component(field, value, indices):
    for index in indices:
        if type(index) is not int or not isinstance(field, _Tuple) or type(value) is not tuple:
            return None, None
        field, value = field.parts[index], value[index]
    return field, value


class _Argument(NamedTuple):
    name: str
    position: tuple
    key: str | int


class _Calculation(NamedTuple):
    run: Callable
    inputs: dict
    syntax: tuple
    limits: frozenset

    def __call__(self, **values):
        return self.run(values)


_BINARY = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv, '**': operator.pow}


def _combine(symbol, *operands):
    """One Expression per assignment. Repeated reads like gain * gain share a named input."""
    if any(not isinstance(o, (str, _Item, _Literal, _Calculation)) for o in operands):
        return None
    inputs = {}
    syntax = (symbol, *(o.syntax if isinstance(o, _Calculation) else o for o in operands))

    def read(term):
        if isinstance(term, _Calculation):
            inputs.update(term.inputs)
            return term.run
        if isinstance(term, _Item):
            key = term.label
        else:
            key = term if isinstance(term, str) else f'@{term.start[0]}:{term.start[1]}'
        inputs[key] = term
        return operator.itemgetter(key)

    limits = frozenset().union(*(o.limits for o in operands if isinstance(o, _Calculation)))
    if symbol in ('min', 'max'):
        parts = [read(o) for o in operands]
        choose = min if symbol == 'min' else max
        return _Calculation(lambda values: _extreme(choose, *(part(values) for part in parts)),
                            inputs, syntax, limits | {symbol})
    left = read(operands[0])
    if len(operands) == 1:
        return _Calculation(lambda values: -left(values), inputs, syntax, limits)
    right = read(operands[1])
    function = _BINARY[symbol]
    return _Calculation(lambda values: function(left(values), right(values)), inputs, syntax, limits)


def _mapping(stack, count, constant):
    size = count + 1 if constant else 2 * count
    if len(stack) < size:
        stack.clear()
        return None
    start = len(stack) - size
    parts = stack[start:]
    del stack[start:]
    if constant:
        if not isinstance(parts[-1], _Keys):
            return None
        keys, values = parts[-1].value, parts[:-1]
    else:
        keys = [k.value if isinstance(k, (_Keys, _Literal)) else MISSING for k in parts[::2]]
        values = parts[1::2]
    if all(map(Identities.is_key, keys)) and len(set(keys)) == count:
        return dict(zip(keys, values))


def _subscript(base, index):
    if isinstance(index, (_Keys, _Literal)) and Identities.is_key(index.value):
        if isinstance(base, str):
            return _Item(base, (index.value,))
        if isinstance(base, _Item):
            return _Item(base.name, (*base.keys, index.value))


@lru_cache(maxsize=128)
def _plan(code, here):
    """Keep names and instruction positions only. Equal code can live in different files."""
    return _scan(code, here, dis.get_instructions(code))


def _scan(code, here, instructions, version=None):
    params = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
    stores, stack, assigned = {}, [], set()
    # The last instruction is the live call. A completed helper could have
    # replaced any earlier class owner, even with an equal-valued one.
    steps = list(takewhile(lambda i: i.offset <= here, instructions))
    writes = ('STORE_ATTR', 'DELETE_ATTR', 'STORE_GLOBAL', 'DELETE_GLOBAL', 'STORE_SUBSCR', 'DELETE_SUBSCR')
    last_change = next((i.offset for i in reversed(steps[:-1])
                        if i.opname.startswith('CALL') or i.opname in writes), -1)

    def store(name):
        assigned.add(name)
        term = stack.pop() if stack else None
        if stores is not None:
            if name in stores or (name in params and not isinstance(term, _Literal)):
                stores[name] = None
            else:
                stores[name] = _MEASURED if term is None else term

    keywords = ()
    call = None
    for inst in steps:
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
        elif op == 'LOAD_ATTR' and stack and type(stack[-1]) is str:
            stack[-1] = f'{stack[-1]}.{arg}' if inst.offset > last_change else None
        elif op == 'LOAD_FAST_LOAD_FAST':
            stack.extend(arg)
        elif op == 'STORE_FAST_LOAD_FAST':
            store(arg[0])
            stack.append(arg[1])
        elif op == 'STORE_FAST_STORE_FAST':
            store(arg[0])
            store(arg[1])
        elif op == 'LOAD_CONST':
            if version:
                arg = code.co_consts[version.slots.get(inst.offset, inst.arg)]
            p = inst.positions
            if type(arg) in _SCALARS and (p.lineno == p.end_lineno or type(arg) is str) and p.col_offset is not None:
                stack.append(_Literal((p.lineno, p.col_offset), (p.end_lineno, p.end_col_offset), arg, inst.offset))
            elif type(arg) is tuple:
                stack.append(_Keys(arg, (p.lineno, p.col_offset), inst.offset))
            else:
                stack.append(None)
        elif op in ('STORE_FAST', 'STORE_DEREF', 'STORE_NAME'):
            store(arg)
        elif op == 'BUILD_TUPLE':
            if len(stack) >= arg:
                start = len(stack) - arg
                stack[start:] = [tuple(stack[start:])]
            else:
                stack.clear()
        elif op == 'UNPACK_SEQUENCE' and stack:
            term = stack.pop()
            if isinstance(term, _Unpack):
                base, indices = term
            else:
                base, indices = term, ()
            stack.extend(_Unpack(base, (*indices, i)) for i in reversed(range(arg)))
        elif op in ('BUILD_MAP', 'BUILD_CONST_KEY_MAP'):
            stack.append(_mapping(stack, arg, op == 'BUILD_CONST_KEY_MAP'))
        elif op == 'BINARY_SUBSCR' and len(stack) >= 2:
            index, base = stack.pop(), stack.pop()
            stack.append(_subscript(base, index))
        elif op in ('STORE_SUBSCR', 'DELETE_SUBSCR'):
            if stores is not None:
                for key, term in stores.items():
                    if isinstance(term, dict):
                        stores[key] = None
            stack.clear()
        elif op == 'BINARY_OP' and len(stack) >= 2:
            b, a = stack.pop(), stack.pop()
            symbol = inst.argrepr
            if symbol in _BINARY:
                stack.append(_combine(symbol, a, b))
            else:
                stack.append(None)
        elif op == 'UNARY_NEGATIVE' and stack:
            stack.append(_combine('-', stack.pop()))
        elif op == 'KW_NAMES':
            keywords = code.co_consts[inst.arg]
        elif op in ('CALL', 'CALL_KW'):
            if op == 'CALL_KW' and stack:
                names = stack.pop()
                keywords = names.value if isinstance(names, _Keys) else ()
            if len(stack) > arg:
                split = len(stack) - len(keywords)
                start = len(stack) - arg
                call = stack[start - 1], stack[start:split], dict(zip(keywords, stack[split:])), inst.positions
                del stack[start - 1:]
            else:
                stack.clear()
            if call and call[0] in ('min', 'max') and not keywords and arg >= 2:
                stack.append(_combine(call[0], *call[1]))
            else:
                stack.append(None)  # Never replay a call to discover its result.
            keywords = ()
        elif op not in ('PRECALL', 'PUSH_NULL', 'UNARY_POSITIVE', 'EXTENDED_ARG', 'NOP'):
            stack.clear()
    # Crossing a branch loses local definitions. An untouched parameter
    # still belongs to its caller, including after the first pane closes.
    return (stores if stores is not None else dict.fromkeys(assigned)), call, last_change >= 0


# Match a Source expression to the operations Python actually executed. Only
# literal operands of that expression can supply editable offsets.
@lru_cache(maxsize=256)
def _operands(syntax, text):
    tokens = [t for t in generate_tokens(StringIO(text).readline)
              if t.type not in (COMMENT, ENDMARKER, NEWLINE, NL)]
    offsets = [0]
    for line in text.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    spans = {}

    def match(term, parts):
        if not parts:
            return False
        if isinstance(term, _Item):
            if parts[0].string != term.name:
                return False
            at = 1
            for key in term.keys:
                stop = next((i for i in range(at + 1, len(parts)) if parts[i].string == ']'), None)
                if stop is None or parts[at].string != '[':
                    return False
                found = ''.join(t.string for t in parts[at+1:stop])
                if type(key) is tuple:
                    value = Source(f'key = ({found})')['key']
                    if not Identities.is_key(value) or value != key:
                        return False
                elif found not in (repr(key), dumps(key, ensure_ascii=False)):
                    return False
                at = stop + 1
            return at == len(parts)
        if isinstance(term, str):
            return ''.join(token.string for token in parts) == term
        if isinstance(term, _Literal):
            if len(parts) != 1 and not (len(parts) == 2 and parts[0].string in ('-', '+')):
                return False
            first, last = parts[0].start, parts[-1].end
            low = offsets[first[0] - 1] + first[1]
            high = offsets[last[0] - 1] + last[1]
            value = _literal_text(text[low:high])
            spans[term] = (low, high, value)
            return True
        if term[0] in ('min', 'max') and parts[0].string == term[0]:
            if len(parts) < 4 or parts[1].string != '(' or parts[-1].string != ')':
                return False
            args, depth, start = [], 0, 2
            for i, token in enumerate(parts[2:-1], 2):
                if token.string == ',' and not depth:
                    args.append(parts[start:i])
                    start = i + 1
                depth += int(token.string in ('(', '[')) - int(token.string in (')', ']'))
            if start < len(parts) - 1:
                args.append(parts[start:-1])
            return len(args) == len(term) - 1 and all(match(arg, tokens) for arg, tokens in zip(term[1:], args))
        # Look for the outermost operation, respecting parentheses, signs
        # and right-associative powers. Never evaluate text from the file.
        depth, split, rank, unary = 0, None, 10, True
        for i, part in enumerate(parts):
            word = part.string
            if word in ('(', '['):
                depth += 1
            elif word in (')', ']'):
                depth -= 1
            elif not depth and word in ('+', '-', '*', '/', '**') and (not unary or i == 0):
                level = 3 if unary else 4 if word == '**' else 2 if word in ('*', '/') else 1
                if level < rank or (level == rank and level < 3):
                    rank, split = level, i
            unary = word in ('(', '[', '+', '-', '*', '/', '**')
        if split is None:
            return parts[0].string == '(' and parts[-1].string == ')' and match(term, parts[1:-1])
        return (parts[split].string == term[0] and len(term) == (3 if split else 2)
                and (not split or match(term[1], parts[:split])) and match(term[-1], parts[split+1:]))

    if not match(syntax, tokens):
        raise ValueError('The calculation changed')
    return spans


def _function(frame):
    """Resolve a module function only when the running code still belongs to it."""
    code = frame.f_code
    body = dispatch.body(frame.f_globals.get(code.co_name))
    if body is not None and dispatch.code(body) is code and not code.co_freevars:
        return body


class _Scope:
    def __init__(self, frame, views=None, function=None):
        self.views = views
        self.view = views.get(frame) if views else None
        self.frame = frame
        self.code = frame.f_code
        self.locals = frame.f_locals
        self.function = self.view.func if self.view else function or _function(frame)
        version = literals.layout(self.code)
        here = frame.f_lasti
        if version is None:
            plan = _plan(self.code, here)
        else:
            plan = version.plans.get(here)
            if plan is None:
                plan = version.plans[here] = _scan(self.code, here, version.instructions, version)
        self.stores, self.call, self.may_have_written = plan
        self.allow_settings = True
        self.fields = {}
        self.inputs = None
        self.caller = None
        self.items = {}
        self.document = None
        self.origin = None

    def arguments(self):
        self.inputs = {}
        caller = _caller(self.frame.f_back, self.code, self.views)
        if caller is None:
            return
        self.function = caller.callee
        name, positional, keywords, position = caller.call
        # The argument was read before any of the callee's work.
        caller.allow_settings = self.allow_settings and not self.may_have_written
        self.caller = caller
        code = self.code
        site = position.lineno, position.col_offset
        for index, (key, term) in enumerate(zip(code.co_varnames[:code.co_argcount], positional)):
            self.inputs[key] = term, _Argument(name, site, index)
        if keywords:
            end = code.co_argcount + code.co_kwonlyargcount
            for key in code.co_varnames[code.co_posonlyargcount:end]:
                if key in keywords:
                    self.inputs[key] = keywords[key], _Argument(name, site, key)
            if code.co_flags & 8 or self.view is not None:
                for key, term in keywords.items():
                    self.inputs.setdefault(key, (term, _Argument(name, site, key)))

    def default(self, name, value):
        if type(value) not in _VALUES:
            return None
        try:
            _, path = self.source()
            source = self.literal(_Literal((), (), value), (*path[:-1], 'parameters', name))
            return self.parameter(name, source, False)
        except (LookupError, TypeError, ValueError):
            return None

    def parameter(self, name, source, option):
        if self.function is None or source is None:
            return source
        entries = self.view.parameters if self.view else self.items
        key = option, name
        if key not in entries:
            entries[key] = runtime.parameter(self.function, name, source, option, self.view)
        return entries[key]

    def decoration(self, name, value, decorators=('gui', 'os_window')):
        """Follow a literal passed to the decorator, separately from the signature."""
        if type(value) not in _VALUES:
            return None
        try:
            doc, path = self.source()
            first = self.code.co_firstlineno - 1
            last = doc.tree.down(path[:-1]).span[0] - 1
            if first > last:
                return None
            for start, end in doc.statements(first, last):
                at = doc.native.start(start)
                text = doc.native.slice(at, doc.native.start(end + 1))
                if not text.lstrip().startswith('@'):
                    continue
                prefix = 'def _():\n    '
                skip = text.index('@') + 1
                body = prefix + text[skip:]
                for _, _, _, callee, arguments, _ in Source._layout(body, partial=True)[2]:
                    if callee.rsplit('.', 1)[-1] not in decorators:
                        continue
                    for key, low, high in arguments:
                        if key == name:
                            raw = body.encode()
                            location = at + skip + len(raw[:low].decode()) - len(prefix), raw[low:high].decode()
                            term = _Keys(value, (start, low)) if type(value) is tuple else _Literal((start, low), (), value)
                            source = self.bind(term, written=location)[0]
                            return source if 'style' in decorators else self.parameter(name, source, True)
        except (LookupError, TypeError, ValueError, TokenError, IndentationError):
            return None
        return None

    def source(self):
        if self.origin is not None:
            return self.document, self.origin
        code = self.code
        if code.co_filename.startswith('<'):
            raise LookupError('No source file')
        doc = self.document = _document(code.co_filename)
        root = doc.tree
        _sites(doc).refresh()
        if code.co_name == '<module>':
            self.origin = ()
        else:
            definition = root.tree.under(keys_of(code.co_qualname))
            if definition.kind != 'def':
                raise LookupError('Missing definition')
            if any('#' in key for key in definition.path):
                first = code.co_firstlineno
                body = next((line for _, _, line in code.co_lines() if line and line > first), first)
                if not first <= definition.span[0] + 1 <= body:
                    raise LookupError('Ambiguous definition')
            self.origin = (*definition.path, 'locals')
        return doc, self.origin

    def argument(self, doc, path, owner):
        positions = calls.named(literals.original(self.code), owner.name)
        target = positions[owner.position]
        if target is not None:
            body = doc.tree.down(path)
            call = body[target]
            if (f'{target}#1' in body or getattr(call, 'kind', None) != 'call'
                    or call.text.partition('(')[0].strip() != owner.name):
                raise ValueError('The assigned call changed')
            _, low, high = call.tree.spot(call, owner.key)
            return low, doc.native.slice(low, high)

        line = doc.tree.down(path[:-1]).span[0] if path else None
        current = _arguments(doc, doc.head, line, owner.name)
        if len(positions) != len(current):
            raise ValueError('The call sites changed')
        args = current[list(positions).index(owner.position)]
        if len(positions) > 1:
            # Equal gains can belong to different channels. Check the other
            # arguments that distinguish these calls before trusting the order.
            _, positional, keywords, _ = self.call
            for key, other in (*enumerate(positional), *keywords.items()):
                if key == owner.key:
                    continue
                text = args[key][1]
                if isinstance(other, (_Item, str)):
                    _operands(other, text)
                elif isinstance(other, _Literal) and not _same(_literal_text(text), other.value):
                    raise ValueError('The call argument changed')
        return args[owner.key]

    def verify_call(self):
        """Check named operands again when an inspected call moves in Source."""
        if self.call:
            name, args, kwargs, pos = self.call
            if type(name) is str and name.isidentifier():
                for key, term in (*enumerate(args), *kwargs.items()):
                    if isinstance(term, (str, _Item, _Literal)):
                        self.expression(_Argument(name, (pos.lineno, pos.col_offset), key), term)

    def expression(self, owner, term):
        """Locate the current RHS or call argument through Source, even after preceding edits."""
        doc, path = self.source()
        tree = doc.tree.tree
        if isinstance(owner, _Argument):
            offset, text = self.argument(doc, path, owner)
        else:
            branch = doc.tree.down(path)
            if branch is None or f'{owner}#1' in branch:
                raise LookupError('Ambiguous assignment')
            _, offset, high = tree.spot(branch, owner)
            text = doc.native.slice(offset, high)
        return self.match(term, offset, text)

    @staticmethod
    def match(term, offset, text):
        syntax = term.syntax if isinstance(term, _Calculation) else term
        return offset, _operands(syntax, text)

    def literal(self, term, path=None, location=None):
        doc, _ = self.source()
        sites = _sites(doc)
        value = term.value
        window = _window.get()
        key = literals.original(self.code), sites, sites.external, path, term
        field = _view_sites.get(key) if window is not None else None
        if field is None:
            if path is not None:
                field = Source(doc, path)
                written = field.value
            else:
                offset, spans = location
                low, high, written = spans[term]
                field = sites.bind(offset + low, offset + high, written)
            if not _same(written, value):
                raise ValueError('The literal changed')
            if window is not None:
                _view_sites[key] = field
        if window is not None:
            _ = field.value
        if term.offset is not None:
            if self.function is None and self.inputs is None:
                self.arguments()
            start = term.site if isinstance(term, _Keys) else term.start
            literals.attach(field, self.function, self.code, term.offset, start[2:])
        return field

    def pack(self, term, owner, path=None, written=None):
        """Bind a component through the tree when possible, or its verified argument span."""
        doc, scope = self.source()
        if path is None and written is None:
            if isinstance(owner, _Argument):
                written = self.argument(doc, scope, owner)
            else:
                branch = doc.tree.down(scope)
                if branch is None or f'{owner}#1' in branch:
                    raise LookupError('Ambiguous tuple assignment')
                path = (*scope, owner)

        parts = _parts(term)
        if path is not None:
            branch = doc.tree
            for key in path:
                branch = _branch(branch, key)
            if getattr(branch, 'kind', None) != 'tuple' or len(branch) != len(parts):
                raise ValueError('The tuple changed shape')
            if isinstance(term, _Keys):
                return self.literal(term, path), term.value
        if written is not None:
            start, text = written
            spans = _elements(text)
            if len(spans) != len(parts):
                raise ValueError('The tuple changed shape')

        bindings, originals = [], []
        for index, part in enumerate(parts):
            if path is not None:
                member = (*path, index)
                _, low, high = branch.tree.spot(branch, index)
                source = low, doc.native.slice(low, high)
            else:
                member = None
                low, high = spans[index]
                source = start + low, text[low:high]
            if _packed(part):
                field, value = self.pack(part, None, member, None if member else source)
            elif isinstance(part, _Literal) and member is not None:
                field, value = self.literal(part, member), part.value
            else:
                field, value = self.bind(part, written=source)
            if field is None:
                return None, None
            bindings.append(field)
            originals.append(value)
        return _Tuple(bindings), tuple(originals)

    def unpack(self, name, term):
        doc, path = self.source()
        first = doc.tree.down(path[:-1]).span[0] if path else None
        line = _unpack_line(doc, doc.version, first, name)
        text, = doc.native.texts(line, 1)
        targets, _, rhs = text.partition('=')
        target = targets.strip()
        for index in term.indices:
            low, high = _elements(target)[index]
            target = target[low:high]
        if target != name:
            return None, None
        offset = doc.native.start(line) + len(text) - len(rhs.lstrip())
        written = offset, rhs.strip()
        if _packed(term.base):
            field, value = self.pack(term.base, None, written=written)
        else:
            field, value = self.bind(term.base, written=written)
        return _component(field, value, term.indices)

    def item(self, item):
        """Follow a subscript through aliases and parameters to a literal or live dictionary."""
        name, keys = item
        root = self.locals.get(name, self.frame.f_globals.get(name))
        owner, route = root, []
        for i, key in enumerate(keys):
            if type(owner) is tuple and i == len(keys) - 1:
                # Rebuild a tuple component, but follow a tuple containing the writable owner.
                if not i:
                    return _component(self.named(name), owner, keys)
                parent = _Item(name, keys[:i])
                field, value = self.item(parent)
                if field is not None:
                    self.fields[parent.label] = field
                return _component(field, value, keys[i:])
            if type(owner) in (dict, LiveDict):
                value = owner.get(key)
            elif type(owner) in (list, tuple) and type(key) is int and -len(owner) <= key < len(owner):
                key %= len(owner)
                keys = (*keys[:i], key, *keys[i + 1:])
                value = owner[key]
            else:
                return None, None
            if i < len(keys) - 1:
                route.append((owner, key, value))
                owner = value
        if type(value) not in _VALUES:
            return None, None
        # A tuple key or an intervening tuple has no per-key dictionary branch in Source.
        live = type(self.stores.get(name)) is dict and (
            any(type(k) is tuple for k in keys) or any(type(parent) is tuple for parent, _, _ in route))
        if name in self.stores and not live:
            term = self.stores[name]
            if isinstance(term, (str, _Item)):
                self.expression(name, term)
                base, prefix = (term, ()) if isinstance(term, str) else term
                return self.item(_Item(base, prefix + keys))
            for key in keys:
                if type(term) is not dict:
                    return None, None
                term = term.get(key)
            doc, path = self.source()
            body = doc.tree.down(path)
            if f'{name}#1' in body:
                return None, None
            branch = body[name]
            for key in keys:
                if getattr(branch, 'kind', None) != 'dict':
                    return None, None
                branch = branch[key]
            if _packed(term):
                return self.pack(term, None, (*path, name, *keys))
            if isinstance(term, str) and branch == term:
                return self.bind(term)
            if not isinstance(term, _Literal):
                return None, None
            return self.literal(term, (*path, name, *keys)), term.value

        if self.inputs is None:
            self.arguments()
        if name in self.inputs:
            arg, site = self.inputs[name]
            if isinstance(arg, _Item) or (type(arg) is str and arg.isidentifier()):
                self.caller.expression(site, arg)
                base, prefix = (arg, ()) if isinstance(arg, str) else arg
                return self.caller.item(_Item(base, prefix + keys))
        identity = _path_key(owner, keys[-1], value, route)
        if identity not in self.items:
            self.items[identity] = _ItemRef(root, keys, owner).bind_path(self.items, tuple(route))
        return self.items[identity], value

    def setting(self, path):
        """Resolve a dotted read to its view slot, module, instance or defining class."""
        name, *keys = path.split('.')
        if self.view and name == 'draw_state' and len(keys) == 1:
            key = keys[0]
            value = self.view.state._peek(key)
            field = self.received(key, value)[0] if key in self.view.args else self.view.slot(key, value)
            self.fields[path] = field
            return field, value
        if not self.allow_settings or name in self.stores:
            return None, None
        root = self.locals.get(name, self.frame.f_globals.get(name))
        if type(root) is NativeState and self.view and len(keys) == 1:
            source = runtime.link(self.view.host, root)
            if source is not None:
                field = self.fields[path] = source._fields[keys[0]]
                return field, field.value
        while type(root) is ModuleType and len(keys) > 1:
            root = vars(root).get(keys.pop(0))
        key = keys[-1]
        if type(root) is ModuleType:
            field = _ModuleRef.bind(self.items, vars(root), key)
        else:
            route = ()
            if type(root) is not type and len(keys) == 1:
                lookup = _Attribute(key)
                obj, root = root, lookup.owner(root)
                route = ((obj, lookup, root),)
            owner = _ClassRef.resolve(root, keys)
            identity = _path_key(owner, key, None, route)
            if identity not in self.items:
                if type(owner) is type:
                    ref = _ClassRef(root, tuple(keys), owner, self.frame.f_globals)
                else:
                    ref = _AttributeRef(owner, key, _attribute(owner, key))
                self.items[identity] = ref.bind_path(self.items, route)
            field = self.items[identity]
        self.fields[path] = field
        return field, field.value

    def named(self, name):
        if name in self.fields:
            return self.fields[name]
        value = self.locals.get(name)
        if type(value) not in _VALUES:
            return None
        self.fields[name] = None
        try:
            if name in self.stores:
                term = self.stores[name]
                if isinstance(term, _Unpack):
                    field, original = self.unpack(name, term)
                elif isinstance(term, _Literal):
                    doc, path = self.source()
                    if f'{name}#1' in doc.tree.down(path):
                        return None
                    field, original = self.literal(term, (*path, name)), term.value
                else:
                    field, original = self.bind(term, name)
            else:
                field, original = self.received(name, value)
            if field is not None and _same(original, value):
                self.fields[name] = field
        except (LookupError, TypeError, ValueError, TokenError, IndentationError):
            pass  # Missing, still loading or no longer the calculation Python ran.
        return self.fields[name]

    def received(self, name, value):
        """Resolve the active layer first. A matching value cannot identify its owner."""
        view = self.view
        if view is not None and name in view.resolved:
            return view.resolved[name], value
        if self.inputs is None:
            self.arguments()
        field = None
        if name in self.code.co_freevars and self.function is not None:
            return runtime.captured(self.function, name, value, self.items), value
        if name in self.inputs:
            try:
                field, original = self.caller.bind(*self.inputs[name])
                if view is None:
                    return field, original
                if original is not value and not _same(original, value):
                    field = None
            except (LookupError, TypeError, ValueError, TokenError, IndentationError):
                if view is None:
                    raise
        elif view is None:
            params = self.code.co_varnames[:self.code.co_argcount + self.code.co_kwonlyargcount]
            if self.caller is not None and name in params:
                field = self.default(name, value)
        elif view.kinds.get(name) == 'default':
            field = self.default(name, value)
        elif view.kinds.get(name) in ('option', 'layout') and name not in view.overrides:
            field = self.decoration(name, value)
        if view is not None and name in view.args:
            field = view.resolve(name, value, field)
        return field, value

    def bind(self, term, owner=None, written=None):
        """Match the running calculation to its original operands. The editor sees the live ones."""
        if _packed(term):
            return self.pack(term, owner, written=written)
        if not isinstance(term, (str, _Item, _Literal, _Calculation)):
            return None, None
        if written is not None:
            location = self.match(term, *written)
        else:
            location = self.expression(owner, term) if owner is not None else None
        if isinstance(term, str):
            if '.' in term:
                return self.setting(term)
            if term not in self.locals and term in self.frame.f_globals:
                namespace = self.frame.f_globals
                value = namespace[term]
                if type(value) in _VALUES:
                    if term not in self.fields:
                        self.fields[term] = _ModuleRef.bind(self.items, namespace, term)
                    return self.fields[term], value
            return self.named(term), self.locals.get(term)
        if isinstance(term, _Item):
            field, value = self.item(term)
            if field is not None and type(self.locals.get(term.name)) is not tuple:
                self.fields[term.label] = field
            return field, value
        if isinstance(term, _Literal):
            return self.literal(term, location=location), term.value
        if isinstance(term, _Calculation):
            for name in term.limits:
                fn = self.locals.get(name, self.frame.f_globals.get(name, self.frame.f_builtins.get(name)))
                if fn is not (min if name == 'min' else max):
                    return None, None
            inputs, values = {}, {}
            for key, item in term.inputs.items():
                if isinstance(item, _Literal):
                    inputs[key], values[key] = self.literal(item, location=location), item.value
                else:
                    inputs[key], values[key] = self.bind(item)
                if inputs[key] is None and type(values[key]) in (int, float) and self.stores.get(key) is _MEASURED:
                    inputs[key] = _Observed(values[key])
                if inputs[key] is None or type(values[key]) not in (int, float):
                    return None, None
            return Expression(term, **inputs), term.run(values)
        return None, None


def _caller(frame, code, views=None):
    """The live Python call that is running `code`, as a scope."""
    # A retained view runs inside the renderer. Its arguments live at the
    # enclosing Python call to the decorated view.
    frame, public, actual, _ = dispatch.caller(frame, code)
    if frame is None:
        return None
    caller = _Scope(frame, views)
    if not caller.call or not isinstance(caller.call[0], str):
        return None
    name = caller.call[0]
    function = caller.locals.get(name, frame.f_globals.get(name))
    if type(function) is not FunctionType or public is not None and public is not function:
        return None
    caller.callee = actual or dispatch.body(function)
    if dispatch.code(caller.callee) is not code:
        return None
    return caller


def _callers(frame, code, sites=None):
    """Code objects of the live calls leading into `code`, innermost first. Inspect records these."""
    found = []
    caller = _caller(frame, code)
    while caller is not None:
        found.append(caller.code)
        if sites is not None:
            sites.append((caller.code, caller.frame.f_lasti, caller.function))
        caller = _caller(caller.frame.f_back, caller.code)
    return found


_SLOPES = {function.__name__: (function, slope) for function, slope in MATH.items()}


class _Origins:
    """Bind the recorded operands and preserve observations without writable owners."""

    def __init__(self, views, factories=None):
        self.views = views
        self.factories = factories or {}
        self.fields, self.rows, self.items = {}, {}, {}
        self.scopes, self.revisions = {}, {}
        self.extra = {}
        self.outputs = []
        self.styles = []
        self.results = {}
        self.members = {}
        self.located = {}

    @staticmethod
    def key(origin):
        if type(origin) is Site:
            owner = origin.trace.function if origin.trace else None
            return id(origin.code), id(owner), origin.start, origin.end, origin.indices
        if isinstance(origin, Live) and origin.owner is not None:
            return _path_key(origin.owner, origin.keys[-1], origin.original, origin.parents), origin.indices
        return id(origin)

    def bind(self, origin):
        if origin is None:
            return None
        key = self.key(origin)
        if key not in self.fields:
            self.fields[key] = None
            try:
                self.fields[key] = self.field(origin)
            except (LookupError, TypeError, ValueError, TokenError, IndentationError):
                pass  # Missing, still loading or no longer the calculation Python ran.
        return self.fields[key]

    def connect(self, segment, arguments):
        """Bind a completed call afresh at each use, sharing the original owners."""
        call = _Origins(self.views, self.factories)
        call.revisions, call.items = self.revisions, self.items
        for param, field in zip(segment.inputs, arguments, strict=True):
            call.fields[self.key(param)] = field
            if isinstance(param, Pack) and isinstance(field, _Tuple):
                for part, channel in zip(param.parts, field.parts, strict=True):
                    call.fields[self.key(part)] = channel
        call.segment = segment
        return call

    @property
    def result(self):
        return self.returned(self.segment.result)

    def returned(self, origin):
        if isinstance(origin, Pack):
            return _Tuple(self.operand(part) if part is not None and part.value is not None else None
                          for part in origin.parts)
        return self.operand(origin)

    def history(self, result=None, returned=None):
        """Only calls which contributed to this result, including identity helpers."""
        from os.path import basename
        pending, used = [self.segment.result if result is None else result], {}
        while pending:
            origin = pending.pop()
            if origin is None or origin in used:
                continue
            used[origin] = None
            if isinstance(origin, Pack):
                pending.extend(origin.parts)
            elif isinstance(origin, (Calc, _Partial)):
                pending.extend(origin.operands)
        calls = self.segment.calls if returned is None else (call for item in used for call in returned.get(item, ()))
        for code, entry, output in calls:
            if output not in used or output is None:
                continue
            inputs = {}
            for key, origin in (*entry.items(), ('return', output)):
                field = self.bind(origin)
                if isinstance(origin, Pack) and returned is None:
                    field = _Observed(origin.value)
                if field is not None:
                    inputs[key] = field
            if inputs:
                yield code.co_name, f'{basename(code.co_filename)}:{code.co_firstlineno}', inputs

    def publish(self, result, dependencies, name, field, calls):
        while name in result._fields:
            name = 'styled ' + name
        result._fields[name] = field
        self.results[name] = calls
        for _, _, inputs in calls:
            for part in inputs.values():
                dependencies.follow(part, name)
        dependencies.direct.add(field)
        dependencies.follow(field, name)

    def operand(self, origin, label=None):
        """Keep measured numbers in the graph even if their owners cannot take edits."""
        field = self.bind(origin)
        if field is None and origin is not None and type(origin.value) in _SCALARS:
            field = self.fields[self.key(origin)] = _Observed(origin.value)
        if field is not None and self.extra.get(field) in (None, '@'):
            self.extra[field] = label or origin.name or self.label(origin)
        return field

    def field(self, origin):
        kind = type(origin)
        if kind is Site:
            return self.site(origin)
        if kind is Calc:
            return self.expression(origin)
        if kind is _Partial:
            for part in origin.operands:
                self.operand(part)
            return None
        if kind is Pack:
            parts = [self.bind(part) for part in origin.parts]
            if None in parts:
                for part in origin.parts:
                    self.operand(part)
                return None
            return _Tuple(parts) if parts else None
        if isinstance(origin, Live):
            if type(origin.value) is _Located:
                source = origin.value
                if id(source) not in self.located:
                    entry = source.bind()
                    self.located[id(source)] = entry
                    if entry is not None:
                        sites = entry.parts[0].sites
                        self.revisions[sites] = sites.external
                        self.extra[entry] = source.name
                return self.located[id(source)]
            if origin.indices and origin.root is not None and type(origin.root.value) is _Located:
                field = self.bind(origin.root)
                return field.parts[origin.indices[0]] if field is not None else None
        if kind is Arg:
            return self.received(origin)
        if kind is Live and origin.owner is not None:
            return self.item(origin)
        return None

    def site(self, origin):
        code = origin.code
        if code.co_filename.startswith('<'):
            raise LookupError('No source file')
        doc = _document(code.co_filename)
        if isinstance(doc, File):
            doc.ready()
            if not doc.loaded:
                raise LookupError('Source is still loading')
        sites = _sites(doc)
        sites.refresh()
        self.revisions[sites] = sites.external
        # The running code keeps its instruction positions while our own splices move the text.
        version = literals.layout(code)
        if version and any(revision != sites.external for _, revision in version.held):
            raise ValueError('The source changed since the live edit')
        key = literals.original(code), sites, sites.external, origin.start, origin.end, origin.indices
        field = _view_sites.get(key)
        if field is None:
            start, end = origin.start, origin.end
            if start == end and code.co_name == '<lambda>':
                start, end = literals.lambda_span(code, doc)
            if origin.indices:
                field = self.element(doc, sites, origin, start, end)
            else:
                field = literal(code, start, end, origin.value)
            _view_sites[key] = field
        _ = field.value
        if origin.trace is not None:
            trace = origin.trace
            view = self.views.get(trace.frame)
            function = view.func if view else trace.function or (trace.frame and _function(trace.frame))
            literals.attach(field, function, code, origin.offset, origin.indices)
            if function is not None and '<locals>' in code.co_qualname:
                literals.enclosing(function, self.factories, self.views.values())
        return field

    @staticmethod
    def element(doc, sites, origin, start, end):
        """One element of a tuple that CPython folded into a single constant."""
        start, end = _source_span(doc, start, end)
        text = doc.native.slice(start, end)
        for index in origin.indices:
            a, b = _elements(text)[index]
            start, text = start + a, text[a:b]
        value = _literal_text(text)
        if not _same(value, origin.value):
            raise ValueError('The literal changed')
        return sites.bind(start, start + len(text), value)

    def received(self, origin):
        trace = origin.trace
        if origin.indices:
            field = self.bind(origin.root)
            return _component(field, origin.root.value, origin.indices)[0]
        if trace.frame is None:
            if trace.function and origin.key in trace.code.co_freevars:
                return runtime.captured(trace.function, origin.key, origin.value, self.items)
            return None
        scope = self.scopes.get(trace)
        if scope is None:
            scope = self.scopes[trace] = _Scope(trace.frame, self.views, trace.function)
        name, value = origin.key, origin.value
        # Returned helpers have lost f_back. The recorder saw which arguments they received.
        try:
            if origin.omitted:
                return scope.default(name, value)
            field, original = scope.received(name, value)
            if field is not None and _same(original, value):
                return field
        except (LookupError, TypeError, ValueError):
            pass
        return None

    def item(self, origin):
        owner, key = origin.owner, origin.keys[-1]
        if type(owner) is NativeState:
            for frame, view in reversed(self.views.items()):
                if view.state is owner:
                    value = owner._peek(key)
                    if key in view.args:
                        field, _ = _Scope(frame, self.views).received(key, value)
                    else:
                        field = view.slot(key, value)
                    self.rows[f'draw_state.{key}'] = field
                    return _component(field, value, origin.indices)[0]
            if self.views:
                source = runtime.link(next(reversed(self.views.values())).host, owner)
                if source is not None:
                    field = self.rows[f'{origin.root.name}.{key}'] = source._fields[key]
                    return _component(field, field.value, origin.indices)[0]
            return None
        identity = _path_key(owner, key, origin.original, origin.parents)
        entry = self.items.get(identity)
        if entry is None:
            if type(owner) is dict and origin.namespace is not None:
                entry = _ModuleRef.bind(self.items, owner, key)
            else:
                if type(owner) is type:
                    ref = _ClassRef(origin.root.value, origin.keys, owner, origin.namespace)
                elif type(owner) in (dict, list, LiveDict):
                    ref = _ItemRef(origin.root.value, origin.keys, owner)
                else:
                    ref = _AttributeRef(owner, key, origin.original)
                if origin.original is not None and ref.original is not origin.original:
                    return None
                entry = ref.bind_path(self.items, origin.parents)
            self.items[identity] = entry
            if type(owner) is type or origin.root.name or origin.name:
                self.rows[self.item_label(origin)] = entry
                if origin.root.name:
                    self.members[id(entry)] = origin.root, origin.keys
        for index in origin.indices:
            if not isinstance(entry, _Tuple):
                return None
            entry = entry.parts[index]
        return entry

    @staticmethod
    def item_label(origin):
        if type(origin.owner) is type:
            name = origin.owner.__qualname__.rpartition('<locals>.')[2]
            return f'{name}.{origin.keys[-1]}'
        if type(origin.owner) not in (type, dict, list, LiveDict) and origin.root.name:
            return f'{origin.root.name}.{origin.keys[-1]}'
        if type(origin.owner) not in (dict, list, LiveDict) or not origin.root.name:
            return str(origin.keys[-1])
        return _Item(origin.root.name, origin.keys).label

    def drawn(self, origin, name):
        self.outputs.append((origin, name))
        if origin is None:
            return
        field = self.operand(origin, origin.name or name)
        if field is None and isinstance(origin, Pack):
            for i, part in enumerate(origin.parts):
                self.drawn(part, f'{name}[{i}]')

    def dependencies(self, trace):
        """Trace one drawing back to its inputs, or report the reads of a whole view."""
        deps = _Dependencies()
        for origin, name in self.outputs:
            if origin is not None and name != 'receiver':
                field = self.fields.get(self.key(origin))
                if field is not None:
                    deps.direct.add(field)
        deps.direct.update(field for field in self.located.values() if field is not None)
        if trace.reads is not None:
            self.outputs.extend((item, 'view') for item in trace.reads.values())
        elif not self.outputs:
            return _Dependencies(complete=False)
        while trace is not None:
            self.outputs.extend((guard, 'visibility') for guard in trace.controls())
            trace = trace.caller
        pending = list(reversed(self.outputs))
        seen = set()
        while pending:
            origin, output = pending.pop()
            if origin is None or (origin, output) in seen:
                continue
            seen.add((origin, output))
            field = self.fields.get(self.key(origin))
            if field is not None:
                deps.follow(field, output)
            pending.extend((link, output) for link in origin.links)
            if isinstance(origin, _Opaque):
                pending.extend((part, None) for part in origin.possible)
            elif isinstance(origin, (Calc, _Partial)):
                pending.extend((part, output) for part in origin.operands)
            elif isinstance(origin, Pack):
                pending.extend((part, output) for part in origin.parts)
            elif isinstance(origin, Map):
                pending.extend((part, output) for part in origin.parts.values())
            elif isinstance(origin, Live):
                if origin.access is not None:
                    deps.add(origin.access, output)
                if origin.owner is not None:
                    key = origin.keys[-1]
                    deps.add((id(origin.owner), key), output)
                    if type(origin.owner) is NativeState and field is None:
                        for view in self.views.values():
                            if view.state is origin.owner:
                                slot = view.resolved.get(key, view.local.get(key))
                                if slot is not None:
                                    deps.follow(slot, output)
                                break
                if origin.root is not None:
                    pending.append((origin.root, output))
        return deps

    def label(self, origin):
        if type(origin) is Site:
            return f'@{origin.start[0]}:{origin.start[1]}' + ''.join(f'[{i}]' for i in origin.indices)
        if isinstance(origin, Live) and origin.owner is not None and (type(origin.owner) is type or origin.root.name):
            return self.item_label(origin) + ''.join(f'[{i}]' for i in origin.indices)
        if origin.name:
            return origin.name
        if isinstance(origin, Calc):
            return {'*': 'product', '/': 'quotient', '+': 'sum', '-': 'difference', '**': 'power'}.get(
                origin.symbol, origin.symbol)
        return '@'

    def expression(self, origin):
        inputs = {}

        def build(node, label, top=False):
            if type(node) is Calc and (top or node.name is None):
                symbol = node.symbol
                parts = [build(*pair) for pair in zip(node.operands, node.labels)]
                if symbol in ('min', 'max'):
                    choose = min if symbol == 'min' else max
                    return lambda values: _extreme(choose, *(part(values) for part in parts))
                if symbol in _BINARY:
                    function, (a, b) = _BINARY[symbol], parts
                    return lambda values: function(a(values), b(values))
                a, = parts
                if symbol == 'neg':
                    return lambda values: -a(values)
                function, slope = _SLOPES[symbol]

                def unary(values):
                    x = a(values)
                    if isinstance(x, _Dual):
                        return x._combine(0, function(x.value), slope(x.value), 0)
                    return function(x)
                return unary
            field = self.operand(node, label)
            key = name = label or self.label(node)
            index = 1
            while key in inputs and inputs[key] is not field:
                key = f'{name}#{index}'
                index += 1
            inputs[key] = field
            return operator.itemgetter(key)

        run = build(origin, None, True)
        return Expression(lambda **values: run(values), **inputs) if inputs else None


def _recorded(trace, returned=MISSING):
    """Combine recorded locals, drawing arguments and conditions with the enclosing views' inputs.
    Usage metadata describes dependencies separately from the available fields.
    """
    views = runtime.active(trace.frame)
    origins = _Origins(views, trace.recording.factories)
    fields, placed = {}, set()
    locals_by_frame = {}

    def add(frame, name, field):
        owner = frame.f_code.co_name if frame is not None else 'input'
        if frame is not None and field is not None:
            locals_by_frame.setdefault(frame, {})[name] = field
        if field is None or (owner != 'input' and (owner, name) in placed):
            return
        placed.add((owner, name))
        if name in fields:
            qualified = name = f'{owner}.{name}'
            index = 1
            while name in fields:
                name = f'{qualified}#{index}'
                index += 1
        fields[name] = field

    scope = trace
    while scope is not None:
        if scope.frame in views and scope.code is trace.recording.view:
            for origin in scope.entry.values():
                if origin is not None and type(origin.value) in _VALUES:
                    origins.bind(origin)
        for choices in scope.conditions.values():
            for choice in choices:
                field = origins.bind(choice)
                if field is not None:
                    origins.extra.setdefault(field, origins.label(choice))
        scope = scope.caller

    scope = trace
    while scope is not None:
        code, values = scope.code, scope.frame.f_locals
        # In declaration order. The live mapping lists names as they were first read.
        for name in (*code.co_varnames, *code.co_cellvars, *code.co_freevars):
            value = values.get(name)
            if type(value) not in _VALUES and type(value) is not _Located:
                continue
            origin = scope.origin(name)
            if origin is None or not _same(origin.value, value):
                continue
            if scope is trace:
                add(scope.frame, name, origins.bind(origin))
            else:
                add(scope.frame, name, origins.fields.get(origins.key(origin)))
        if scope is trace:
            if returned is not MISSING:
                origins.drawn(trace.result, 'return')
                field = origins.bind(trace.result)
                add(None, 'return', field if field is not None else _Observed(returned))
            elif trace.call and trace.recording.site == (trace.code, trace.call[0]):
                origins.outputs.append((trace.call[1], 'receiver'))
                parameters = trace.recording.parameters
                for i, arg in enumerate(trace.call[2]):
                    origins.drawn(arg, parameters[i] if i < len(parameters) else f'arg{i + 1}')
                for name, arg in trace.call[3].items():
                    origins.drawn(arg, name)
            names = [field.entry.keys[-1] if isinstance(field, _Member) and isinstance(field.entry, _ClassRef) else None
                     for field in origins.rows.values()]
            for (label, field), key in zip(origins.rows.items(), names, strict=True):
                if trace.recording.site and key and key not in fields and names.count(key) == 1:
                    label = key
                add(scope.frame, label, field)
        scope = scope.caller
    revisions = origins.revisions
    # A parameter that no recorded call supplied went through its own scope and callers.
    for scope in origins.scopes.values():
        while scope:
            if scope.document is not None:
                sites = _sites(scope.document)
                revisions[sites] = sites.external
            if scope.frame is not trace.frame:
                for name, field in scope.fields.items():
                    add(scope.frame, name, field)
            scope = scope.caller
    shown = set(fields.values())
    for field, label in origins.extra.items():
        if field not in shown:
            add(None, 'component' if label == '@' else label, field)
            shown.add(field)

    def received(frame):
        current = recorded(frame)
        if current is not None:
            return lambda name: origins.bind(current.entry.get(name))
        return None

    if views and trace.frame not in views:
        # The emitting helper may take an opaque object or an unused input.
        for name, origin in trace.entry.items():
            if name in fields or origin is None:
                continue
            field = origins.bind(origin)
            if field is not None:
                add(trace.frame, name, field)
            elif name in trace.frame.f_locals:
                observed = origins.fields[origins.key(origin)] = _Observed(trace.frame.f_locals[name])
                add(trace.frame, name, observed)
    result = runtime.finish(fields, views, lambda frame: _Scope(frame, views), received)
    arguments = [(item, key) for item, key in origins.outputs if key != 'receiver']
    dependencies = origins.dependencies(trace)
    for view in views.values():
        for name, field in view.options.items():
            dependencies.follow(field, name)
    if trace.recording.styles or trace.recording.paint:
        from meltygui.model.inspect_style_model import bind_styles
        bind_styles(result, trace, origins, dependencies)
    runtime.annotate(result, dependencies)
    object.__setattr__(result, '_revisions', revisions)
    if trace.recording.drawing is not None or returned is not MISSING:
        from meltygui.model.inspect_stack_model import stack
        stack(result, trace, origins, arguments, locals_by_frame)
    return result


def derivatives(function=None, /, *args, **kwargs) -> Bindings:
    """Expose this scope, or observe one call to an unchanged Python function.

    derivatives() reads the caller. derivatives(total, order) executes total(order)
    once and includes fields['return']. Use fields.assign('return', 90., through='discount')
    to change a single input. Without instruction monitoring the return is read-only.
    """
    if function is not None:
        value, fields = Recording().capture(function, args, (), kwargs=kwargs, bind=_recorded)
        return fields if fields is not None else Bindings({'return': _Observed(value)})
    if args or kwargs:
        raise TypeError('Pass a function before its arguments')
    window = _window.get()
    if window is not None:
        window.cache.with_callers()
    return _derivatives(sys._getframe(1))


def _derivatives(frame):
    """Bind the calculation at a live call, including an ImGui binding call."""
    trace = recorded(frame)
    if trace is not None:
        return _recorded(trace)
    views = runtime.active(frame)
    scopes = {}
    scope = _Scope(frame, views)
    for name in scope.locals:
        scope.named(name)
    fields, revisions = {}, {}
    while scope:
        scopes[scope.frame] = scope
        if scope.document is not None:
            sites = _sites(scope.document)
            revisions[sites] = sites.external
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
    for field in tuple(fields.values()):
        if isinstance(field, Expression):
            for name, operand in field.inputs.items():
                if name.startswith('@') or isinstance(operand, _Observed):
                    key = name
                    index = 1
                    while key in fields and fields[key] is not operand:
                        key = f'{name}#{index}'
                        index += 1
                    fields[key] = operand
    result = runtime.finish(fields, views, lambda f: scopes.get(f) or _Scope(f, views))
    object.__setattr__(result, '_revisions', revisions)
    return result
