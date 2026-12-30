"""Compare recorded edits with the owner and the next execution of a pure fixture.

Use --check to fail on any discrepancy. Change --seed after freezing the
recorder to try new compositions. All writes target disposable files.
"""
import argparse
import sys
from collections import Counter
from itertools import combinations, count
from pathlib import Path
from random import Random
from runpy import run_path
from tempfile import TemporaryDirectory
from time import perf_counter

from meltygui import Source, derivatives
from meltygui.model.source_file_model import flush


# The original 60 cases in docs/INSPECT_PROVENANCE.md all select the second entry.
MAPPING = (
    "gain = levels['b']",
    "gain = levels.get('b')",
    "gain = relay(levels['b'])",
    "gain = relay(x=levels['b'])",
    "gain = relay(*[levels['b']])",
    "pair = (levels['a'], levels['b']); gain = pair[1]",
    "pair = [levels['a'], levels['b']]; gain = pair[1]",
    "pair = {'take':levels['b']}; gain = pair['take']",
    "pair = list(levels.values()); gain = pair[1]",
    "_, gain = levels.values()",
    "_, gain = next(reversed(levels.items()))",
    "_, gain = sorted(levels.items(), reverse=True)[0]",
    "rows = iter(levels.items()); next(rows); key, gain = next(rows)",
    "rows = enumerate(levels.items()); next(rows)\n    for _, (key, gain) in rows: break",
    "gain = [v for v in levels.values()][1]",
    "gain = next(v for k,v in levels.items() if k == 'b')",
    "row = list(zip(levels, levels.values()))[1]; key, gain = row",
    "pair = sorted(levels.items(), reverse=True); _, gain = pair[0]",
)
SEQUENCE = (
    'for _, gain in reversed(list(zip("ab", levels))):',
    'for _, gain in reversed(list(enumerate(levels))):',
)
MODES = ('shared', 'equal', 'different')
LAYERS = ('list', 'tuple', 'reverse', 'slice', 'zip', 'enumerate', 'shared', 'forward', 'snapshot')


def program(body, helper='relay'):
    prefix = f'def {helper}(x): return x\n\n' if helper in body else ''
    indent = '        ' if body.endswith(':') else '    '
    return f'{prefix}def total(levels):\n    {body}\n{indent}return gain * 4\n'


def compose(owner, layers, tag):
    """Choose a slot first. Translate its address through each layer to write the consumer."""
    lines = []
    stream, index, length, tail = 'levels', owner, 4, ''
    helper = f'forward_{tag}'
    for i, layer in enumerate(layers):
        name = f'rows_{tag}_{i}'
        if layer == 'shared':
            lines += [f'items = iter({stream})', 'alias = items', f'{name} = list(zip(items, alias))']
            tail = f'[{index % 2}]' + tail
            index //= 2
            length //= 2
        elif layer == 'snapshot':
            lines += [f'copy = list({stream})', f'{name} = copy[:]', f'copy[{index}] = copy[{index ^ 1}]']
        elif layer in ('zip', 'enumerate'):
            args = f'"abcd", {stream}' if layer == 'zip' else f'{stream}, 17'
            lines.append(f'{name} = list({layer}({args}))')
            tail = '[1]' + tail
        elif layer in ('reverse', 'slice'):
            expr = f'list(reversed({stream}))' if layer == 'reverse' else f'{stream}[::-1]'
            lines.append(f'{name} = {expr}')
            index = length - 1 - index
        else:
            fn = helper if layer == 'forward' else layer
            lines.append(f'{name} = {fn}({stream})')
        stream = name
    lines.append(f'gain = {stream}[{index}]{tail}')
    return program('\n    '.join(lines), helper)


def trial(path, source, owner, size, mode):
    path.write_text(source)
    total = run_path(str(path))['total']
    _ = Source(path).tree
    keys = 'ab' if owner == 'b' else range(size)
    if mode == 'shared':
        values = [5.] * size
    elif mode == 'equal':
        values = [float('5') for _ in keys]
    else:
        values = [5. if k == owner else 3. - i for i, k in enumerate(keys)]
    levels = dict(zip(keys, values)) if owner == 'b' else values
    before = levels.copy()
    fields = derivatives(total, levels)
    if fields['return'] != 20.:
        return 'wrong start', f'expected 20, got {fields["return"]}'
    for goal in (24., 20.):
        previous = levels[owner]
        error = None
        try:
            fields.assign('return', goal, through='gain')
        except (KeyError, ValueError) as exc:
            error = f'{type(exc).__name__} {exc}'
        flush()
        if path.read_text() != source:
            return 'changed file', 'edited source instead of a live input'
        if len(levels) != size or any(levels[k] is not before[k] for k in keys if k != owner):
            return 'wrong owner', f'expected only slot {owner!r} to change, got {levels}'
        if error:
            if levels[owner] != previous:
                return 'partial write', f'{error} after changing slot {owner!r} to {levels[owner]}'
            return 'missing', error
        # Only this test re-evaluates the pure fixture. The actual owner is checked independently.
        reported, fresh = fields['return'], total(levels)
        if reported != goal or levels[owner] != goal / 4 or fresh != goal:
            reason = 'false success' if reported == goal else 'miss'
            return reason, f'wanted {goal}, reported {reported}, fresh {fresh}, inputs {levels}'
    return 'ok', ''


def minimize(run, reason, tag, owner, mode, layers):
    """Keep the intended owner and the shortest subsequence of layers causing this error."""
    for n in range(len(layers) + 1):
        for subset in combinations(layers, n):
            source = compose(owner, subset, tag)
            symptom, detail = run(source, owner, 4, mode)
            if symptom == reason:
                return detail, source
    return 'failed only on the first run', compose(owner, layers, tag)


def explain(total, levels):
    """Show the actual origin handed off at each instruction in one real call."""
    from meltygui.model.origin_model import Live, Pack, Recording, _Opaque, _Stream

    class Report(Recording):
        def instruction(self, trace, offset):
            super().instruction(trace, offset)
            inst = trace.table[offset][1]
            if inst.opname in ('CACHE', 'RESUME', 'PUSH_NULL', 'PRECALL'):
                return
            item = trace.result if trace.done else trace.stack[-1] if trace.stack else None
            if inst.opname == 'STORE_FAST':
                item = trace.names.get(inst.argval)
            print(f'{trace.code.co_name:12} {offset:3} {inst.opname:24} {inst.argrepr:12} {describe(item)}')

    def describe(item):
        if isinstance(item, Live) and item.owner is not None:
            return f'{item.root.name or "input"}' + ''.join(f'[{k!r}]' for k in item.keys)
        if isinstance(item, Pack):
            return '[' + ', '.join(map(describe, item.parts)) + ']'
        if isinstance(item, _Stream):
            return 'cursor'
        if isinstance(item, _Opaque):
            return 'waiting for evidence'
        if item is not None:
            return item.name or type(item).__name__
        return ''

    def result(trace, value):
        print('gain supplied by', describe(trace.names.get('gain')) or 'unresolved')

    Report().capture(total, (levels,), (), bind=result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--cases', type=int, default=48, help='generated functions, with three input shapes each')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--explain', type=int, choices=range(len(MAPPING + SEQUENCE)),
                        help='Trace the selected original spelling, numbered from zero')
    args = parser.parse_args()
    if not hasattr(sys, 'monitoring'):
        parser.error('Use Python 3.12 or 3.13')
    if args.cases < 0:
        parser.error('Expected a nonnegative number of cases')
    start, random, serial = perf_counter(), Random(args.seed), count()
    counts = {'original': Counter(), 'generated': Counter()}
    with TemporaryDirectory() as folder:
        def run(source, owner, size, mode):
            return trial(Path(folder) / f'case{next(serial)}.py', source, owner, size, mode)

        if args.explain is not None:
            body = (MAPPING + SEQUENCE)[args.explain]
            path = Path(folder) / 'trace.py'
            path.write_text(program(body))
            explain(run_path(str(path))['total'], {'a': 5., 'b': 5.} if body in MAPPING else [5.] * 2)
            return

        for body in MAPPING + SEQUENCE:
            owner = 'b' if body in MAPPING else 1
            for mode in MODES:
                reason, detail = run(program(body), owner, 2, mode)
                counts['original'][reason] += 1
                if reason != 'ok':
                    print(reason, mode, body, detail)

        examples = {}
        for tag in range(args.cases):
            owner = random.randrange(4)
            layers = random.sample(LAYERS, random.randint(2, 4))
            for mode in MODES:
                reason, detail = run(compose(owner, layers, tag), owner, 4, mode)
                counts['generated'][reason] += 1
                if reason != 'ok':
                    examples.setdefault(reason, (tag, owner, mode, layers))

        for reason, (tag, owner, mode, layers) in examples.items():
            detail, source = minimize(run, reason, tag, owner, mode, layers)
            print(f'\n{reason} on {mode} inputs, slot {owner}, seed {args.seed}, case {tag}: {detail}\n{source}')

    for group, results in counts.items():
        print(group, results.total(), dict(results))
    print(f'{perf_counter() - start:.3f} seconds excluding imports')
    if args.check and any(results['ok'] != results.total() for results in counts.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
