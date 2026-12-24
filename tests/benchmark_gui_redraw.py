"""Worst-case @gui redraw: every view invalidated every frame, against raw drawing.

Hosted frames include native layout observation and idle host input, as a real
window does. Variants are frame-interleaved; each frame asserts body counts and
checksums, and the first and last frames assert exact pixels against raw drawing.
Uses the installed extension. Run on a reserved agent desktop with isolated XDG
config/state/cache directories:

    .venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,4:8,2:512 --output /tmp/redraw.json

--extended includes the 512-child comparison with fresh and reused integers, CPU-only
trees, scrolling lists, graph commits and shared packet replay. The 10,000-row cases
use up to 6 warmups and 40 samples.

A tree is depth:fanout; 5:4 is 341 views, 4:8 is 585, 2:512 is one parent with
512 children. --mounts N times fresh mounts; --hot adds unchanged frames and a
root-only redraw (gui_parent). --tables adds each of those under a `style(inside=...)` block
(`TABLES`): run it apart from the plain timing, since a table that names things by type instruments
every view of the process. Heights must stay whole pixels (512 divided by fanout per level),
otherwise raw and retained snapping differ. CPU submission time only; GPU
completion is outside the timer. See docs/DEVELOPMENT.md#measure-the-workload.
"""
import argparse
import cProfile
import json
import pstats
import random
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns


def tables():
    """What `--tables` draws the tree under, by name: a style for a block around the root call.
    block: the empty table, which is what any style costs (the views record with the style engine).
    rows200: 200 rows by name, type and path that name nothing here: every view call is looked up.
    matched: a path every view is an entry of, so each call is given a row that holds only a table.
    matched_look: a row for every view with a colour rule that draws it as written.
    matched_block: a row for every view whose table is a rule: a block is still written around each call."""
    from benchmark_gui_overhead import Node

    from meltygui.core.styling.relative_style import style
    look = style(background=lambda parent, delta: parent + delta)
    kinds = [type(f'Kind{at}', (), {}) for at in range(50)]
    nothing = {**{f'none {at}': look for at in range(100)}, **{kind: look for kind in kinds},
               **{(kinds[at], f'none {at}', Node): look for at in range(50)}}
    return {'block': style(inside={}), 'rows200': style(inside=nothing),
            'matched': style(inside={(Node, Node, kinds[0]): look}), 'matched_look': style(inside={Node: look}),
            'matched_block': style(inside={Node: style(inside=lambda parent: parent)})}


def under(scene, block):
    """Have `scene` draw its root inside `block`."""
    view = scene.view

    def root(*values, **arguments):
        with block:
            return view(*values, **arguments)
    root.__gui_definition__ = view.__gui_definition__      # (Scene invalidates its views by this)
    scene.view = root


def summary(values):
    return {'mean_ms': mean(values) / 1000, 'median_ms': median(values) / 1000,
            'p95_ms': sorted(values)[int(.95 * (len(values) - 1))] / 1000, 'samples_us': values}


def measure(tree_spec, args, graphics, surface):
    from benchmark_gui_overhead import Scene, tree
    from profile_gui_overhead import mount
    depth, fanout = map(int, tree_spec.split(':'))
    # gui_parent: only the root re-executes; its descendants are declared again
    # but stay cached (for 2:N, one parent over N unchanged children).
    variants = ['raw', 'gui_redraw'] + (['gui_parent', 'gui_hot'] if args.hot else [])
    blocks = tables() if args.tables else {}
    variants += [f'{label}+{name}' for name in blocks for label in variants[1:]]
    if args.extended and tree_spec == '2:512':
        variants += ['gui_redraw_reused', 'gui_redraw_fresh']
    scenes, samples, mounts = {}, {}, []
    reference = expected = None
    try:
        # First mount of a fresh tree, including its first frame and GPU completion.
        for index in range(args.mounts):
            scene = Scene(tree(depth, fanout, False), 'gui_redraw', 0, True)
            scene.host.cache.calibration.directory = args.output.parent / (args.output.stem + '-calibration') / f'mount{index}'
            scene.host.solve_native(surface)
            start = perf_counter_ns()
            mount(scene, graphics, False)
            mounts.append((perf_counter_ns() - start) / 1e6)
            scene.close()
        for label in variants:
            kind, _, table = label.partition('+')
            if kind in ('gui_redraw_reused', 'gui_redraw_fresh'):
                from gui_redraw_workloads import integer_scene
                scene = integer_scene(reuse=kind == 'gui_redraw_reused')
            else:
                scene = Scene(tree(depth, fanout, False), 'gui_hot' if kind == 'gui_parent' else kind, 0, True)
            scenes[label] = scene
            if table:
                under(scene, blocks[table])
            if scene.host:
                scene.host.cache.calibration.directory = args.output.parent / (args.output.stem + '-calibration') / label
                scene.host.solve_native(surface)
            mount(scene, graphics, False)
            if table:
                # The app's first style gives every view a recorder that takes one, in the frame after.
                mount(scene, graphics, False)
            pixels = graphics.pixels()
            if reference is None:
                reference, expected = pixels, (scene.count, scene.checksum)
            assert pixels == reference, ('mount pixels', label)
            samples[label] = []
        for _ in range(2 if blocks else 0):
            # A style pushed outside any view is every surface's (relative_style.py: LOOSE): the scenes
            # mounted before it run once more, with recorders that take a style. So under --tables the
            # plain variants are those of an app that has a style, with no table in force for them.
            for scene in scenes.values():
                graphics.begin()
                if scene.host:
                    scene.host.solve_native(surface)
                    scene.host.cache.process_host_input()
                scene.frame()
                graphics.submit()
                graphics.finish()
        views = expected[0]
        rng, order = random.Random(args.seed), list(variants)
        profiler = cProfile.Profile() if args.profile else None
        for frame in range(args.warm + args.frames):
            rng.shuffle(order)
            for label in order:
                scene = scenes[label]
                graphics.begin()
                kind = label.partition('+')[0]
                profiled = profiler is not None and label == args.profile and frame >= args.warm
                if profiled:
                    profiler.enable()
                start = perf_counter_ns()
                if scene.host:
                    scene.host.solve_native(surface)
                    scene.host.cache.process_host_input()
                    if kind == 'gui_parent':
                        scene.host.cache.invalidate_id(next(iter(scene.host.cache.root_ids)))
                scene.frame()
                graphics.submit()
                elapsed = (perf_counter_ns() - start) / 1000
                if profiled:
                    profiler.disable()
                graphics.finish()
                if kind == 'gui_hot':
                    assert scene.count == 0, label
                elif kind == 'gui_parent':
                    assert scene.count == 1, label
                else:
                    assert (scene.count, scene.checksum) == expected, label
                if frame >= args.warm:
                    samples[label].append(elapsed)
                if frame == args.warm + args.frames - 1:
                    assert graphics.pixels() == reference, ('final pixels', label)
        row = {'tree': tree_spec, 'views': views}
        if mounts:
            row['mount_ms'] = mounts
            print(f'{tree_spec:7} {"mount":11} views={views:5} median={median(mounts):7.3f} ms '
                  f'per view={median(mounts) * 1000 / views:6.2f} us', flush=True)
        for label, values in samples.items():
            row[label] = summary(values)
            row[label]['us_per_view'] = row[label]['mean_ms'] * 1000 / views
            print(f'{tree_spec:7} {label:24} views={views:5} mean={row[label]["mean_ms"]:7.3f} ms '
                  f'median={row[label]["median_ms"]:7.3f} p95={row[label]["p95_ms"]:7.3f} '
                  f'per view={row[label]["us_per_view"]:6.2f} us', flush=True)
        if profiler is not None:
            rows = [(own * 1e6 / args.frames, cumulative * 1e6 / args.frames, calls / args.frames,
                     f'{Path(filename).name}:{line}:{name}')
                    for (filename, line, name), (_, calls, own, cumulative, _) in pstats.Stats(profiler).stats.items()]
            row['profile'] = [{'self_us': own, 'cumulative_us': cumulative, 'calls': calls, 'function': where}
                              for own, cumulative, calls, where in sorted(rows, reverse=True)[:40]]
            for entry in row['profile'][:25]:
                print(f'  {entry["self_us"]:9.1f} self us {entry["cumulative_us"]:10.1f} cumulative '
                      f'{entry["calls"]:8.1f} calls  {entry["function"]}')
        return row
    finally:
        for scene in scenes.values():
            scene.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--trees', default='5:4', help='comma-separated depth:fanout trees')
    parser.add_argument('--frames', type=int, default=300)
    parser.add_argument('--warm', type=int, default=30)
    parser.add_argument('--seed', type=int, default=1027)
    parser.add_argument('--hot', action='store_true', help='also time unchanged frames and a parent-only redraw')
    parser.add_argument('--extended', action='store_true', help='add 2:512, scalar inputs, CPU, lists and replay')
    parser.add_argument('--mounts', type=int, default=0, help='fresh trees to mount and time before the frame loop')
    parser.add_argument('--tables', action='store_true', help='also time each @gui variant under a style(inside=...) block')
    parser.add_argument('--profile', nargs='?', const='gui_redraw', default=None,
                        help='cProfile one variant (gui_redraw, or a name as printed); timings become inflated')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert args.frames > 0 and args.warm >= 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    from benchmark_bare_gui import FixedSurface
    from benchmark_gui_overhead import Graphics

    from meltygui.core.runtime.toggles import Toggles
    previous = Toggles.Rust.auto_cache
    Toggles.Rust.auto_cache = True
    graphics, surface = Graphics(), FixedSurface()
    try:
        trees = args.trees.split(',')
        if args.extended and '2:512' not in trees:
            trees.append('2:512')
        rows = [measure(spec, args, graphics, surface) for spec in trees]
        report = {'renderer': graphics.renderer_name, 'frames': args.frames, 'warm': args.warm,
                  'seed': args.seed, 'results': rows}
        if args.extended:
            from gui_redraw_workloads import workloads
            report['extended'] = {}
            for name, values in workloads(args.warm, args.frames):
                stats = report['extended'][name] = {'frames': len(values), **summary(values)}
                print(f'{name:36} n={len(values):4} mean={stats["mean_ms"]:7.3f} ms '
                      f'median={stats["median_ms"]:7.3f} p95={stats["p95_ms"]:7.3f}', flush=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
    finally:
        Toggles.Rust.auto_cache = previous
        graphics.close()


if __name__ == '__main__':
    main()
