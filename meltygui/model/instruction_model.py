"""Movement of origin labels at one physical CPython instruction."""
import sys

if sys.version_info[:2] == (3, 13):
    from meltygui.model._stack13 import EFFECTS, LOADS, PACK, SHUFFLE, STORES, UNPACK, WRITES
else:
    from meltygui.model._stack12 import EFFECTS, LOADS, PACK, SHUFFLE, STORES, UNPACK, WRITES

    # 3.11 shares these straight-line moves. Only 3.12 and 3.13 record execution.
    if sys.version_info[:2] != (3, 12):
        EFFECTS = {}


def local_access(inst):
    """Names written and then read at one physical instruction offset."""
    if inst.opname in STORES:
        split = STORES[inst.opname]
        return inst.argval[:split], inst.argval[split:]
    if inst.opname in LOADS:
        return (), (inst.argval,)
    if inst.opname in WRITES:
        return (inst.argval,), ()
    return (), ()


def shuffle(stack, inst):
    """Move references, preserving missing inputs below the recorded stack."""
    depth = inst.arg
    if depth > len(stack):
        stack[:0] = [None] * (depth - len(stack))
    first, middle, last = SHUFFLE[inst.opname]
    row = stack[-depth:]
    stack[-depth:] = [row[first], *row[middle], row[last]]


def unpack(inst):
    """Component selectors in push order. The first assignment pops the last selector."""
    shift = UNPACK[inst.opname]
    if not shift:
        return range(inst.arg - 1, -1, -1)
    after, before = divmod(inst.arg, 1 << shift)
    return (*range(-1, -after - 1, -1), slice(before, -after or None), *range(before - 1, -1, -1))
