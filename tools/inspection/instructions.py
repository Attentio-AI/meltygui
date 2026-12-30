"""Audit or regenerate one interpreter's stack rules. See docs/INSPECT_INSTRUCTIONS.md."""
import argparse
import dis
import sys
from hashlib import sha256
from pathlib import Path

RELEASES = {
    (3, 12): ('3.12.3', 'b0b7ba76aa16ec8c049b49dd60bcaf82e391d63317d4b5a4120b147f4e4f0e39'),
    (3, 13): ('3.13.12', 'e4725db1b4f86a2e14baa1d16470c250cb1c2017b9756980dd0a39fb9548e0cd'),
}

# Only these operations may use the generic handler for an unknown result.
OPAQUE = """
    RESUME NOP EXTENDED_ARG MAKE_CELL COPY_FREE_VARS JUMP_FORWARD JUMP_BACKWARD
    JUMP_BACKWARD_NO_INTERRUPT PUSH_NULL POP_TOP END_FOR GET_LEN UNARY_INVERT
    BINARY_SLICE STORE_SLICE DELETE_SUBSCR STORE_ATTR DELETE_ATTR STORE_GLOBAL LIST_APPEND
    SET_ADD LIST_EXTEND SET_UPDATE CALL_INTRINSIC_1 CALL_INTRINSIC_2 BEFORE_WITH
    LOAD_BUILD_CLASS BUILD_LIST BUILD_SET BUILD_SLICE UNPACK_EX MAKE_FUNCTION
    SET_FUNCTION_ATTRIBUTE
""".split()


def definitions(source):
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
            if name in OPAQUE:
                yield name, op.input_effects, op.output_effects
        for name, op in analyzer.macro_instrs.items():
            yield name, op.stack[:op.initial_sp], op.stack[:op.final_sp]
    else:
        from analyzer import Uop, analyze_files

        for name, op in analyze_files(files).instructions.items():
            if name in OPAQUE or op.is_super():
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


def effects(source):
    needed = set(OPAQUE).intersection(dis.opmap)
    pairs, result = {}, {}
    for name, inputs, outputs in definitions(source):
        if name not in needed:
            # CPython orders the two local indices in execution order.
            order = ['STORE_FAST'] * len(inputs) + ['LOAD_FAST'] * len(outputs)
            if len(order) != 2 or '_'.join(order) != name:
                raise ValueError(f'Review fused instruction {name}')
            pairs[name] = len(inputs)
            continue
        # Shared prefixes (such as the object below GET_LEN) stay in place.
        kept = 0
        for left, right in zip(inputs, outputs):
            if left.name != right.name or left.size != right.size:
                break
            kept += 1
        pops, pushes = count(inputs[kept:]), count(outputs[kept:])
        if pops is pushes is None:
            raise ValueError(f'Cannot infer both variable counts for {name}')
        if None not in (pops, pushes):
            op = dis.opmap[name]
            arg = 0 if op in getattr(dis, 'hasarg', range(dis.HAVE_ARGUMENT, 256)) else None
            if dis.stack_effect(op, arg) != pushes - pops:
                raise ValueError(f'Inconsistent stack effect for {name}')
        result[name] = pops, pushes
    if missing := needed - result.keys():
        raise ValueError(f'Missing instruction definitions: {sorted(missing)}')
    return pairs, result


def audit(table):
    from meltygui.model.origin_model import _OPS

    ordinary = {name for name, op in dis.opmap.items() if op < 256 and not name.startswith('INSTRUMENTED_')}
    unknown = ordinary - _OPS.keys() - table.keys()
    print(f'{len(ordinary & _OPS.keys())} handled, {len(table)} generated, {len(unknown)} clear the stack')
    print('Unclassified:', ' '.join(sorted(unknown)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--audit', action='store_true', help='Report coverage in the installed recorder')
    args = parser.parse_args()
    revision, digest = RELEASES[sys.version_info[:2]]
    if sha256((args.source / 'Python/bytecodes.c').read_bytes()).hexdigest() != digest:
        parser.error(f'Use CPython {revision} sources with this interpreter')
    pairs, table = effects(args.source)
    target = Path(__file__).resolve().parents[2] / 'meltygui/model' / f'_stack{sys.version_info.minor}.py'
    rows = ''.join(f'    {name!r}: {pair},\n' for name, pair in sorted(table.items()))
    text = f'# Generated by tools/inspection/instructions.py from CPython {revision}.\nSTORES = {pairs!r}\nEFFECTS = {{\n{rows}}}\n'
    if args.write:
        target.write_text(text)
    elif not target.exists() or target.read_text() != text:
        raise SystemExit(f'Stale {target.name}. Review the change and regenerate with --write.')
    print(f'{target.name}: {len(table)} stack rules')
    if args.audit:
        audit(table)


if __name__ == '__main__':
    main()
