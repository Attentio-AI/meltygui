"""Recover a literal path in draw_value(model['key']) on first declaration.

This CPython experiment only understands direct reads from the parent's
first argument. Computed values and dynamic indexes stay unlinked.
"""
from dis import get_instructions
from functools import lru_cache
import sys


@lru_cache(128)
def reads(code):
    """Offset of a one-argument call -> literal subscripts and attributes."""
    ops = list(get_instructions(code))
    paths = {}
    for index, call in enumerate(ops):
        if call.opname != 'CALL' or call.arg != 1:
            continue
        pos = index - 1
        if ops[pos].opname == 'PRECALL':
            pos -= 1
        path = []
        while pos > 0:
            op = ops[pos]
            if op.opname == 'LOAD_ATTR':
                path.append(op.argval)
                pos -= 1
            elif op.opname == 'BINARY_SUBSCR' and ops[pos-1].opname == 'LOAD_CONST':
                path.append(ops[pos-1].argval)
                pos -= 2
            else:
                break
        if path and ops[pos].opname == 'LOAD_FAST' and ops[pos].arg == 0:
            after = ops[index+1].offset if index+1 < len(ops) else call.offset+2
            for offset in range(call.offset, after, 2):
                paths[offset] = tuple(reversed(path))
    return paths


def argument_path(parent):
    code = getattr(parent, '__code__', None)
    if code is None:
        return
    frame = sys._getframe(1)
    while frame and frame.f_code is not code:
        frame = frame.f_back
    if frame:
        return reads(code).get(frame.f_lasti)
