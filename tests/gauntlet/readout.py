"""How the layout recorder and the seed finder do on the gauntlet, against what really happens.

    .venv/bin/python tests/gauntlet/readout.py recorder [name ...]
    .venv/bin/python tests/gauntlet/readout.py finder [name ...]

recorder   Every sized item (dummy, button, invisible_button, begin_child) gets a seed on its width and
           height. Each seed's predicted movement is compared with a resubmission where that size
           really is one pixel larger.
finder     layout_basis.prepare traces draw(). Every input it finds that can be changed from outside
           (a module constant, a STATE number, a field) is changed for real, and the tape's replay of
           that input is compared with the resubmission.

A value is right, unknown (the tape says it cannot tell) or wrong (it claims a value that is not what
happened). Wrong is the one that must stay at zero. Each takes a few seconds over every screen.
"""
import collections
import contextlib
import itertools
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gauntlet
from gauntlet import imgui

TOL = 2e-2          # pixels: records are single precision
SIZED = {'dummy': (0, 1), 'invisible_button': (1, 2), 'button': (1, 2), 'begin_child': (1, 2)}      # where width and height are


class Seeds:
    """Wraps the sized ImGui calls for a block: `tape` seeds each positive size, `bump` really changes one."""

    def __init__(self):
        self.tape = self.bump = None
        self.count = itertools.count()

    def wrap(self, name, fn):
        def call(*args, **kw):
            if self.tape is None and self.bump is None:
                return fn(*args, **kw)
            i, args = next(self.count), list(args)
            for axis, slot, word in zip('wh', SIZED[name], ('width', 'height')):
                where, at = (args, slot) if slot < len(args) else (kw, word) if word in kw else (None, None)
                if where is None or type(where[at]) not in (int, float) or where[at] <= 0:
                    continue        # zero and negative select other sizing modes
                key = f'{name}{i}.{axis}'
                if self.bump and key in self.bump:
                    where[at] += self.bump[key]
                if self.tape is not None:
                    where[at] = self.tape.seed(key, where[at])
            return fn(*args, **kw)
        return call

    @contextlib.contextmanager
    def installed(self):
        real = {name: getattr(imgui, name) for name in SIZED}
        for name, fn in real.items():
            setattr(imgui, name, self.wrap(name, fn))
        try:
            yield self
        finally:
            for name, fn in real.items():
                setattr(imgui, name, fn)


def recorded(host, draw, seeds=None, tape=False, bump=None):
    """One submission inside a Recorder. Its sized items are seeded when `tape`, one is really bumped when `bump`."""
    from meltygui_imgui.layout import Recorder

    def inside(draw):
        with Recorder() as recorder:
            if seeds:
                seeds.count = itertools.count()
                seeds.tape, seeds.bump = (recorder if tape else None), bump
            try:
                draw()
            finally:
                if seeds:
                    seeds.tape = seeds.bump = None
        return recorder
    return host.frame(draw, inside)


def compare(predicted, actual, base):
    """Counts of right, unknown and wrong values, and how many really moved."""
    out = collections.Counter()
    for p, a, b in zip(predicted, actual, base):
        for x, y, z in zip(p.values, a.values, b):
            moved = abs(y - z) > TOL
            out['moved'] += moved
            if x is None:
                out['unknown'] += 1
                out['moved unknown'] += moved
            else:
                out['wrong' if abs(x - (y - z)) > TOL else 'right'] += 1
    return out


def recorder(app, host):
    with Seeds().installed() as seeds:
        host.settled(app.draw)
        base = recorded(host, app.draw)
        kinds, values = [r.kind for r in base.records], [r.values for r in base.records]
        tape = recorded(host, app.draw, seeds, tape=True)
        if [r.kind for r in tape.records] != kinds:
            return {'seeding changed what was drawn': 1}
        out = collections.Counter(seeds=len(tape._seeds), screens=1)
        for key in tape._seeds:
            for _ in range(2):      # ImGui's scroll bars follow the frame before
                recorded(host, app.draw, seeds, bump={key: 1})
            actual = recorded(host, app.draw, seeds, bump={key: 1})
            host.settled(app.draw)
            if [r.kind for r in actual.records] != kinds:
                out['drawn items changed'] += 1
                continue
            out += compare(tape.forward(**{key: 1}), actual.records, values)
        out['unknown with no reason given'] = int(bool(out['unknown']) and not tape.losses)
        return out


def outside(app, name, value):
    """(get, set) for an input that lives where it can be changed for real, else None."""
    if type(value) not in (int, float):
        return None
    key = re.fullmatch(r"STATE\[['\"](\w+)['\"]\]", name)
    if key and type(app.STATE.get(key.group(1))) in (int, float):
        return (lambda: app.STATE[key.group(1)]), (lambda v: app.STATE.__setitem__(key.group(1), v))
    if name.isidentifier() and type(getattr(app, name, None)) in (int, float):
        return (lambda: getattr(app, name)), (lambda v: setattr(app, name, v))
    if '.' in name and '[' not in name:
        head, attr = name.rsplit('.', 1)
        try:
            owner = eval(head, vars(app))
            setattr(owner, attr, getattr(owner, attr))
        except Exception:
            return None
        if type(getattr(owner, attr)) in (int, float):
            return (lambda: getattr(owner, attr)), (lambda v: setattr(owner, attr, v))
    return None


def finder(app, host):
    from meltygui.core.styling import layout_basis
    try:
        plan = layout_basis.prepare(app.draw)
    except Exception as e:
        return {f'rejected at prepare: {type(e).__name__}': 1}
    host.settled(app.draw)
    base = recorded(host, app.draw)
    kinds, values = [r.kind for r in base.records], [r.values for r in base.records]
    try:
        probe = host.frame(app.draw, lambda draw: plan())
    except Exception as e:
        return {f'draw raised under tracing: {type(e).__name__} in {traceback.extract_tb(e.__traceback__)[-1].name}': 1}
    traced = probe.tape.records
    if [r.kind for r in traced][:len(kinds)] != kinds or any(
            abs(x - y) > TOL for a, b in zip(traced, values) for x, y in zip(a.values, b)):
        return {'tracing changed what was drawn': 1}
    out = collections.Counter({'traced cleanly': 1, 'inputs': len(probe.inputs)})
    wrong = 0
    for name, value in probe.inputs.items():
        source = outside(app, name, value)
        if source is None or source[0]() != value:
            out['inputs not reachable from outside'] += 1
            continue
        get, put = source
        step = 1 if type(value) is int or abs(value) >= 4 else (0.25 * abs(value) or 0.1)
        put(value + step)
        try:
            host.settled(app.draw)
            actual = recorded(host, app.draw)
        except Exception:
            out['inputs whose real change breaks the screen'] += 1
            continue
        finally:
            put(value)
            with contextlib.suppress(Exception):
                host.settled(app.draw)
        replay = probe.tape.at(**{name: value + step}).records
        known = any(v is not None for r in replay for v in r.values)
        if [r.kind for r in actual.records] != kinds:
            out['inputs that change the drawn items: ' + ('replay still claims values' if known else 'replay says unknown')] += 1
            continue
        got = collections.Counter()
        for a, r, b in zip(actual.records, replay, values):
            for x, y in zip(a.values, r.values):
                got['unknown' if y is None else 'right' if abs(x - y) <= TOL else 'wrong'] += 1
        wrong += bool(got['wrong'])
        out['inputs ' + ('wrong' if got['wrong'] else 'right' if not got['unknown'] else 'unknown')] += 1
    out['screens with a wrong replay'] = int(bool(wrong))
    return out


def main(mode, picked):
    measure = {'recorder': recorder, 'finder': finder}[mode]
    total = collections.Counter()
    for name in picked or gauntlet.names():
        app = gauntlet.load(name)
        with gauntlet.Host(app.SIZE) as host:
            try:
                found = measure(app, host)
            except Exception as e:
                found = {f'readout failed: {type(e).__name__}: {str(e)[:60]}': 1}
        print(f'{name[:34]:34}', ', '.join(f'{k} {v}' for k, v in found.items() if v))
        total.update(found)
    print('\nTOTAL')
    for key, count in total.most_common():
        print(f'  {count:8}  {key}')


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('recorder', 'finder'):
        sys.exit(__doc__)
    imgui.create_context()      # a screen may read the style while it is imported
    imgui.get_io().ini_file_name = None
    main(sys.argv[1], sys.argv[2:])
