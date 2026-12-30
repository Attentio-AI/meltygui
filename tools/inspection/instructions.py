"""Audit or regenerate one interpreter's stack rules. See docs/INSPECT_INSTRUCTIONS.md."""
import argparse
import dis
import sys
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path

RELEASES = {
    (3, 12): ('3.12.3', 'b0b7ba76aa16ec8c049b49dd60bcaf82e391d63317d4b5a4120b147f4e4f0e39'),
    (3, 13): ('3.13.12', 'e4725db1b4f86a2e14baa1d16470c250cb1c2017b9756980dd0a39fb9548e0cd'),
}

# Compute stack counts for generic operations and for handlers such as MAKE_FUNCTION.
OPAQUE = """
    RESUME NOP EXTENDED_ARG MAKE_CELL COPY_FREE_VARS JUMP_FORWARD JUMP_BACKWARD
    JUMP_BACKWARD_NO_INTERRUPT PUSH_NULL POP_TOP END_FOR GET_LEN UNARY_INVERT
    STORE_SLICE DELETE_SUBSCR STORE_ATTR DELETE_ATTR STORE_GLOBAL BUILD_SET SET_ADD SET_UPDATE
    CALL_INTRINSIC_1 CALL_INTRINSIC_2 BEFORE_WITH LOAD_BUILD_CLASS MAKE_FUNCTION SET_FUNCTION_ATTRIBUTE
""".split()
LOCALS = 'LOAD_FAST LOAD_FAST_CHECK LOAD_DEREF LOAD_NAME STORE_FAST STORE_DEREF STORE_NAME'.split()
MOVES = LOCALS + 'BUILD_LIST BUILD_TUPLE UNPACK_SEQUENCE UNPACK_EX COPY SWAP'.split()


def definitions(source, requested=()):
    # CPython's generator imports its sibling modules by their short names.
    sys.path.insert(0, str(source / 'Tools/cases_generator'))
    files = [str(source / 'Python/bytecodes.c')]
    if sys.version_info[:2] == (3, 12):
        from generate_cases import Analyzer

        analyzer = Analyzer(files, '', '')
        analyzer.parse()
        analyzer.analyze()
        if analyzer.errors:
            raise ValueError('Invalid instruction definitions')
        for name, op in analyzer.instrs.items():
            if name in OPAQUE or name in MOVES or name in requested:
                yield name, op.input_effects, op.output_effects
        for name, op in analyzer.macro_instrs.items():
            yield name, op.stack[:op.initial_sp], op.stack[:op.final_sp]
    else:
        from analyzer import Uop, analyze_files

        for name, op in analyze_files(files).instructions.items():
            if name in OPAQUE or name in MOVES or op.is_super() or name in requested:
                # Specialization checks only peek at their operands.
                parts = [p.stack for p in op.parts if isinstance(p, Uop) and not p.name.startswith('_SPECIALIZE_')]
                if len(parts) != 1:
                    raise ValueError(f'Review the micro-operations of {name}')
                yield name, parts[0].inputs, parts[0].outputs


def count(items):
    # For a variable side, dis.stack_effect supplies the difference at decode time.
    for item in items:
        if item.size not in ('', '1') or getattr(item, 'cond', None) or getattr(item, 'condition', None):
            return None
    return len(items)


def movement(name, inputs, outputs, rules):
    """Classify reviewed shapes. A copy aliases its bottom input and unpacking assigns left first."""
    before = [item.name for item in inputs]
    after = [item.name for item in outputs]
    sizes = [item.size or '1' for item in inputs + outputs]
    if name in LOCALS and sizes == ['1'] and name.startswith('STORE_') == bool(inputs):
        rules['WRITES' if inputs else 'LOADS'].append(name)
    elif name.startswith('BUILD_') and before == ['values'] and sizes == ['oparg', '1']:
        rules['PACK'][name] = {'tup': 'tuple', 'list': 'list'}[after[0]]
    elif before == ['seq'] and sizes == ['1', 'oparg']:
        rules['UNPACK'][name] = 0
    elif before == ['seq'] and sizes == ['1', 'oparg & 0xFF', '1', 'oparg >> 8']:
        rules['UNPACK'][name] = 8
    elif name in ('COPY', 'SWAP') and before[:2] == ['bottom', 'unused']:
        # CPython names the new reference from COPY "top". SWAP names both ends directly.
        tail = 2 - len(inputs)
        if sizes[1] != f'oparg-{len(inputs) - 1}' or len(after) != 3:
            raise ValueError(f'Review the span of {name}')
        slots = {'bottom': 0, 'unused': slice(1, tail or None), 'top': -1 if 'top' in before else 0}
        rules['SHUFFLE'][name] = tuple(slots[key] for key in after)
    else:
        # Fused operations put the first value to store on top of the input stack.
        order = ['STORE_FAST'] * len(inputs) + ['LOAD_FAST'] * len(outputs)
        if '_'.join(order) != name or before[::-1] + after != ['value1', 'value2']:
            raise ValueError(f'Review transfer {name}: {before} -> {after}')
        rules['STORES'][name] = len(inputs)


def suggest(source, name):
    """Explain which slots the definition preserves. A new output needs producer evidence."""
    for op, inputs, outputs in definitions(source, {name}):
        if op != name:
            continue
        print(f'{name}:', [item.name for item in inputs], '->', [item.name for item in outputs])
        if name in MOVES or (name not in OPAQUE and name.endswith('_FAST') and len(inputs) + len(outputs) == 2):
            rules = dict(LOADS=[], WRITES=[], STORES={}, PACK={}, UNPACK={}, SHUFFLE={})
            movement(name, inputs, outputs, rules)
            print('Transfer:', {group: data for group, data in rules.items() if data})
            return
        kept = retained(inputs, outputs)
        print(f'Retain {kept} leading groups, consume {count(inputs[kept:])} slots.')
        for item in outputs[kept:]:
            print(f'Need evidence for {item.name} from the producer before permitting writes.')
        return
    raise SystemExit(f'{name} is absent from these definitions.')


def retained(inputs, outputs):
    for i, (left, right) in enumerate(zip(inputs, outputs)):
        if left.name != right.name or left.size != right.size:
            return i
    return min(len(inputs), len(outputs))


def effects(source):
    needed = set(OPAQUE + MOVES).intersection(dis.opmap)
    rules = dict(LOADS=[], WRITES=[], STORES={}, PACK={}, UNPACK={}, SHUFFLE={})
    result = {}
    for name, inputs, outputs in definitions(source):
        needed.discard(name)
        if name not in OPAQUE:
            movement(name, inputs, outputs, rules)
            continue
        # Shared prefixes (such as the object below GET_LEN) stay in place.
        kept = retained(inputs, outputs)
        pops, pushes = count(inputs[kept:]), count(outputs[kept:])
        if pops is pushes is None:
            raise ValueError(f'Cannot infer both variable counts for {name}')
        if None not in (pops, pushes):
            op = dis.opmap[name]
            arg = 0 if op in getattr(dis, 'hasarg', range(dis.HAVE_ARGUMENT, 256)) else None
            if dis.stack_effect(op, arg) != pushes - pops:
                raise ValueError(f'Inconsistent stack effect for {name}')
        result[name] = pops, pushes
    if needed:
        raise ValueError(f'Missing instruction definitions: {sorted(needed)}')
    return rules, result


def labels(a, b, c, d):
    """An independent oracle with a duplicate, nested assignments and a variable middle."""
    w = z = a
    x, (y, other) = b, (c, d)
    pair = ((saved := x), y)
    row = [x, c, d, y, z]
    root, *inside, previous, last = row
    first, second, third = (z, other, y)
    return w, z, x, y, other, saved, pair, row, root, inside, previous, last, first, second, third


def check_labels():
    from meltygui.model.origin_model import Live, Pack, Recording, _List

    def project(node):
        if isinstance(node, Pack):
            container = list if isinstance(node, _List) else tuple
            return container(map(project, node.parts))
        return node

    # Distinct slots must survive even when all four hold the same object.
    for values in ((object(),) * 4, tuple(object() for _ in range(4))):
        inputs = tuple(map(Live, values))
        _, segment = Recording().capture(labels, values, inputs)
        if segment is None or project(segment.result) != labels(*inputs):
            raise ValueError("Recorded component origins disagree with Python's argument order")


def audit(table):
    from meltygui.model.origin_model import _OPS

    check_labels()

    ordinary = {name for name, op in dis.opmap.items() if op < 256 and not name.startswith('INSTRUMENTED_')}
    handlers = ordinary & _OPS.keys()
    generic = ordinary - handlers
    unknown = generic - table.keys()
    print(f'{len(handlers)} handled, {len(generic & table.keys())} generic, {len(unknown)} clear the stack')
    print('Unclassified:', ' '.join(sorted(unknown)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--suggest', metavar='OPCODE', help='Inspect a transfer candidate without changing the table')
    parser.add_argument('--audit', action='store_true', help='Report coverage in the installed recorder')
    args = parser.parse_args()
    if sys.version_info[:2] not in RELEASES:
        parser.error('Run with the CPython 3.12 or 3.13 interpreter matching your sources')
    revision, digest = RELEASES[sys.version_info[:2]]
    if sha256((args.source / 'Python/bytecodes.c').read_bytes()).hexdigest() != digest:
        parser.error(f'Use CPython {revision} sources with this interpreter')
    if args.suggest:
        return suggest(args.source, args.suggest)
    rules, table = effects(args.source)
    target = Path(__file__).resolve().parents[2] / 'meltygui/model' / f'_stack{sys.version_info.minor}.py'
    rows = ''.join(f'    {name!r}: {pair},\n' for name, pair in sorted(table.items()))
    text = f'# Generated by tools/inspection/instructions.py from CPython {revision}.\n'
    for group, values in rules.items():
        if group == 'PACK':
            literal = '{' + ', '.join(f'{k!r}: {v}' for k, v in values.items()) + '}'
        else:
            literal = repr(tuple(values) if isinstance(values, list) else values)
        text += f'{group} = {literal}\n'
    text += f'EFFECTS = {{\n{rows}}}\n'
    if args.write:
        target.write_text(text)
    elif not target.exists() or target.read_text() != text:
        old = target.read_text() if target.exists() else ''
        print(''.join(unified_diff(old.splitlines(True), text.splitlines(True), target.name, revision)))
        raise SystemExit(f'Stale {target.name}. Review the change and regenerate with --write.')
    print(f'{target.name}: {sum(map(len, rules.values()))} transfers, {len(table)} stack effects')
    if args.audit:
        audit(table)


if __name__ == '__main__':
    main()
