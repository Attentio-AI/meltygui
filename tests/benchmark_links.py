"""What the links of a surface add to a frame: `Links.present` timed by itself (reserved desktop).

    .venv/bin/python tests/benchmark_links.py --frames 300

The tree is the one of benchmark_gui_redraw.py (2:512: a parent and 512 children). `hot` frames
run no body, `redraw` frames run every one, so the index of what is shown is made again.
These views tell nothing of their parts: only under `link=True` is one joined, as a whole.
`rows` are two collections of one dict side by side: ribbons are drawn. Each `present` is given in
wall time and in the thread's own (`cpu`), which other work on the machine does not interrupt.
"""
import argparse
from statistics import median
from time import perf_counter_ns, thread_time_ns

OUTSIDE, OVER = (-100., -100.), (64., 300.5)


def timed(cache):
    """(wall ns, thread ns, ribbons) of each `cache.links.present` from here on."""
    spent, present = [], cache.links.present

    def wrapper(dl, origin):
        wall, own = perf_counter_ns(), thread_time_ns()
        present(dl, origin)
        own = thread_time_ns() - own
        spent.append((perf_counter_ns() - wall, own, cache.links.drawn))
    cache.links.present = wrapper
    return spent


def report(label, spent, frames, whole=()):
    wall, own = (sorted(row[at] / 1000 for row in spent[-frames:]) for at in (0, 1))
    assert len(wall) == frames
    frame = f'   frame median={median(whole) / 1e6:6.3f} worst={max(whole) / 1e6:6.3f} ms' if whole else ''
    print(f'{label:36} present median={median(wall):7.1f} worst={wall[-1]:7.1f} us   '
          f'cpu median={median(own):7.1f} worst={own[-1]:7.1f} us   ribbons={spent[-1][2]}{frame}', flush=True)


def trees(args, graphics):
    from benchmark_bare_gui import FixedSurface
    from benchmark_gui_overhead import Scene, tree
    from benchmark_gui_redraw import under
    from meltygui import style
    from profile_gui_overhead import mount
    surface = FixedSurface()
    for kind, whole_views in (('gui_hot', False), ('gui_redraw', False), ('gui_hot', True), ('gui_redraw', True)):
        scene = Scene(tree(2, args.children, False), kind, 0, True)
        if whole_views:
            under(scene, style(link=True))
        try:
            cache = scene.host.cache
            scene.host.solve_native(surface)
            mount(scene, graphics, False)
            spent = timed(cache)
            for name, pointer in (('outside', OUTSIDE), ('over a view', OVER)):
                whole = []
                for _ in range(args.warm + args.frames):
                    graphics.imgui.get_io().mouse_pos = pointer
                    graphics.begin()
                    start = perf_counter_ns()
                    scene.host.solve_native(surface)
                    cache.process_host_input()
                    scene.frame()
                    graphics.submit()
                    whole.append(perf_counter_ns() - start)
                    graphics.finish()
                assert (cache.links.hot is not None) == (whole_views and pointer is OVER)
                report(f'2:{args.children} {kind[4:]}{" link=True" * whole_views} {name}', spent, args.frames,
                       whole[args.warm:])
        finally:
            scene.close()


def rows(args):
    from editor_host import Host
    from meltygui import style
    from meltygui.view.common.dict_view import draw_collection
    value = {f'key{at}': at for at in range(args.children)}
    for look, pointer in (('same', OUTSIDE), ('same', (50., 8.)), ('always', OUTSIDE)):
        def app():
            with style(link=look):
                for at in range(2):
                    draw_collection(value, name=f'view{at}', left=at * 400., top=0., width=300., height=500.)
        host = Host(app)
        try:
            spent = timed(host.cache)
            for _ in range(args.warm + args.frames):
                host.frame(pointer)
                with host.cache.capture_frame():
                    host.cache.present((0., 0.))
            report(f'rows {look} {"outside" if pointer is OUTSIDE else "over a row"}', spent, args.frames)
        finally:
            host.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--children', type=int, default=512)
    parser.add_argument('--frames', type=int, default=300)
    parser.add_argument('--warm', type=int, default=25)
    args = parser.parse_args()
    from benchmark_gui_overhead import Graphics
    from meltygui.core.runtime.toggles import Toggles
    previous = Toggles.Rust.auto_cache
    Toggles.Rust.auto_cache = True
    graphics = Graphics()
    try:
        print(graphics.renderer_name)
        trees(args, graphics)
        rows(args)
    finally:
        Toggles.Rust.auto_cache = previous


if __name__ == '__main__':
    main()
