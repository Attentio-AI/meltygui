"""Live drags in the real two-column Style Studio, rendered offscreen.

    .venv/bin/python tests/benchmark_style_studio.py --output /tmp/studio.json

Drag the divider out and back, or scrub Glass.background's offset in the
inspector. Each move gets a frame. CPU stops at submission, finished includes
the wait for OpenGL. Neither includes a buffer swap or display pacing.
"""
import argparse
import importlib.util
import json
import os
import shutil
import sys
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from types import SimpleNamespace

from benchmark_gui_redraw import summary

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'data': ('Data', 'Glass'),
    'cards': ('Cards', 'Glass'),
    'form': ('Form', 'Glass'),
    'tree-plain': ('Tree', 'Plain'),
    'tree': ('Tree', 'Glass'),
    'edit': ('Tree', 'Glass'),
    'entry-points': ('Entry Points', 'Plain'),
    'entry-glass': ('Entry Points', 'Glass'),
}


@contextmanager
def egl_surface(size, device):
    """A device pbuffer for headless runs without a window server."""
    from OpenGL import EGL as gl
    from OpenGL.EGL.EXT.device_enumeration import EGLDeviceEXT, eglQueryDevicesEXT
    from OpenGL.EGL.EXT.platform_base import eglGetPlatformDisplayEXT
    from OpenGL.EGL.EXT.platform_device import EGL_PLATFORM_DEVICE_EXT

    devices, count = (EGLDeviceEXT * 16)(), gl.EGLint()
    eglQueryDevicesEXT(len(devices), devices, count)
    if not 0 <= device < count.value:
        raise ValueError(f'EGL device {device} unavailable ({count.value} devices)')
    display = eglGetPlatformDisplayEXT(EGL_PLATFORM_DEVICE_EXT, devices[device], None)
    gl.eglInitialize(display, None, None)
    with ExitStack() as stack:
        stack.callback(gl.eglTerminate, display)
        gl.eglBindAPI(gl.EGL_OPENGL_API)
        attrs = (gl.EGLint * 9)(gl.EGL_SURFACE_TYPE, gl.EGL_PBUFFER_BIT, gl.EGL_RENDERABLE_TYPE,
                                gl.EGL_OPENGL_BIT, gl.EGL_RED_SIZE, 8, gl.EGL_ALPHA_SIZE, 8, gl.EGL_NONE)
        configs = (gl.EGLConfig * 1)()
        gl.eglChooseConfig(display, attrs, configs, 1, count)
        if not count.value:
            raise RuntimeError('No OpenGL pbuffer configuration')
        dims = (gl.EGLint * 5)(gl.EGL_WIDTH, size[0], gl.EGL_HEIGHT, size[1], gl.EGL_NONE)
        buffer = gl.eglCreatePbufferSurface(display, configs[0], dims)
        stack.callback(gl.eglDestroySurface, display, buffer)
        context = gl.eglCreateContext(display, configs[0], gl.EGL_NO_CONTEXT, None)
        stack.callback(gl.eglDestroyContext, display, context)
        gl.eglMakeCurrent(display, buffer, buffer, context)
        stack.callback(gl.eglMakeCurrent, display, gl.EGL_NO_SURFACE, gl.EGL_NO_SURFACE, gl.EGL_NO_CONTEXT)
        yield


@contextmanager
def graphics(size, device):
    import meltygui_imgui as imgui
    from meltygui_imgui.integrations.opengl import ProgrammablePipelineRenderer
    from OpenGL import GL

    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import FontManager
    from meltygui.core.styling.style_core import ImGuiStyleManager

    with ExitStack() as stack:
        if device is None:
            import glfw

            from meltygui.core.windowing.glfw_utils import apply_opengl_context_hints
            if not glfw.init():
                raise RuntimeError('GLFW unavailable. Run on a desktop or use --egl-device.')
            stack.callback(glfw.terminate)
            glfw.window_hint(glfw.VISIBLE, False)
            apply_opengl_context_hints()
            window = glfw.create_window(*size, 'Style Studio benchmark', None, None)
            if not window:
                raise RuntimeError('Cannot create the hidden OpenGL window')
            stack.callback(glfw.destroy_window, window)
            glfw.make_context_current(window)
            assert all(n >= target for n, target in zip(glfw.get_framebuffer_size(window), size))
        else:
            stack.enter_context(egl_surface(size, device))
        GL.glViewport(0, 0, *size)
        stack.callback(imgui.destroy_context, imgui.create_context())
        io = imgui.get_io()
        io.ini_file_name = None
        io.display_size, io.delta_time = size, 1 / 120
        Melty.style_manager = ImGuiStyleManager()
        Melty.font_mgr = FontManager(io)
        Melty.font_mgr.prewarm()
        renderer = ProgrammablePipelineRenderer()
        stack.callback(renderer.shutdown)
        yield renderer


def load_studio(folder):
    # Studio can edit its own file. Keep both that file and the Tree sample's
    # relative path to uv.lock, without reading the user's saved classes.
    from meltygui import embedded_imports
    path = folder / 'examples' / 'style_studio.py'
    path.parent.mkdir()
    shutil.copyfile(ROOT / 'examples' / path.name, path)
    shutil.copyfile(ROOT / 'uv.lock', folder / 'uv.lock')
    spec = importlib.util.spec_from_file_location('style_studio', path)
    studio = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    with embedded_imports():
        spec.loader.exec_module(studio)
    return studio


class Studio:
    def __init__(self, module, renderer, size):
        from meltygui.core.rendering.gui_window_prototype import _GuiWindow
        self.module, self.renderer, self.size = module, renderer, size
        self.impl = SimpleNamespace()
        self.host = _GuiWindow()
        self.cache = self.host.cache
        self.bounds = tuple((0, n) for n in size)

    def close(self):
        self.host.close()

    def request_frame(self):
        pass

    def prototype_snapshot(self):
        return self.bounds, self.bounds, 'walls', 1, ((), ())

    def prototype_commit(self, pairs):
        assert pairs == self.bounds

    def applied_origin(self, axis):
        return 0

    def frame(self, pointer=(-100, -100), down=False):
        from OpenGL import GL

        from meltygui import imgui
        from meltygui.core.melty import Melty

        io, cache = imgui.get_io(), self.cache
        io.mouse_pos = self.impl.drag_mouse_pos = pointer
        io.mouse_down[0] = down
        Melty.root_fill = (*self.size, 0.)
        before = cache.executor.runs
        GL.glFinish()
        start = perf_counter_ns()
        Melty.event_handler.begin_frame()
        with cache.capture_frame():
            imgui.set_cursor_screen_pos((0, 0))
            self.host.solve_native(self)
            self.host.draw(self, self.module.style_studio, {})
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self.renderer.render(imgui.get_draw_data())
        submitted = perf_counter_ns()
        GL.glFinish()
        finished = perf_counter_ns()
        assert not cache.doubled, cache.doubled
        errors = cache.graph.windows()
        assert not errors, [cache.invocations[n][0] for n in errors]
        return {'cpu_us': (submitted - start) / 1000, 'finished_us': (finished - start) / 1000,
                'runs': cache.executor.runs - before, 'views': len(cache.records)}

    def settle(self):
        """Finish loading faces before timing. Reject a scene that never goes idle."""
        from meltygui.core.melty import Melty
        fonts = Melty.font_mgr
        for _ in range(16):
            if fonts._baking is not None and not fonts._baking.done.wait(4):
                raise RuntimeError('Font bake did not finish')
            if fonts.flush_pending():
                self.renderer.refresh_font_texture()
            sample = self.frame()
            fonts.dispatch()
            if not sample['runs'] and not fonts.waiting() and fonts._baking is None:
                return sample
        raise RuntimeError('Style Studio did not settle')

    def prepare(self, edit):
        cache = self.cache
        self.settle()
        inspector, = (n for n, row in cache.records.items() if row[2].__name__ == 'draw_collection'
                      and cache.invocations[n][0] is self.module.StylePresets)
        tree = cache.states[inspector].tree
        # Open the same preset branches a saved Studio session would restore.
        presets = ('Ours', 'Plain', 'Glass', 'Frost', 'Prism', 'Blur', 'Shadow')
        tree.flipped = [(name,) for name in presets]
        for name in (('Glass',) if edit else ('Ours', 'Glass')):
            tree.flipped.extend([(name, 'background'), (name, 'background', 'locals'),
                                 (name, 'background', 'parameters')])
        tree.rows = None
        cache.invalidate_id(inspector)
        self.settle()
        if edit:
            from meltygui.model.function_model import live
            rule = self.module.StylePresets.Glass.background

            def offset():
                return live(rule)['locals']['offset']

            start = offset()
            fields = [n for n, row in cache.records.items() if row[2].__name__ == 'draw_float'
                      and cache.graph.parent(n) == inspector and cache.invocations[n][0] == start]
            if len(fields) != 1:
                raise RuntimeError("Could not locate Glass.background's offset in the visible inspector")
            left, top, right, bottom = cache.graph.clip_rect(fields[0])
            assert right > left and bottom > top, 'Glass offset outside the viewport'
            return ((left + right) / 2, (top + bottom) / 2), offset
        layout, = (item for item in cache.geometry.layouts.values() if item.owner in cache.root_ids)
        edge = layout.edges[1]
        position = cache.geometry.axes[0].position
        return (round(position(edge)), self.size[1] // 2), lambda: position(edge)


def measure(scene, case, steps):
    from OpenGL import GL
    sample, look = CASES[case]
    studio = scene.module
    studio.Studio.view, studio.Studio.layers, studio.Studio.background = sample, [look], True
    edit = case == 'edit'
    (x, y), read = scene.prepare(edit)
    cache, app = scene.cache, None
    if sample == 'Entry Points':
        app, = (b.state.app for b in cache.bindings.values() if hasattr(b.state, 'app'))
        assert app.ready and app.namespace['st'].apps, app.error
        initial_extent = app.extent()
    if sample == 'Tree':
        assert 'meltygui' in studio.SampleData.tree, 'Tree did not load uv.lock'

    def preview():
        width, height = scene.size
        # Sample only the preview, even at the divider's furthest position.
        return GL.glReadPixels(width - width // 3, 0, width // 3, height, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)

    # Check rendered output in warmup. An edit reaches the preview on the
    # following frame, and a readback would perturb the return trip.
    start = read()
    # The numeric control advances one notch every four pixels.
    distance = 4 * steps if edit else min(4 * steps, scene.size[0] // 6)
    scene.frame((x, y))
    scene.frame((x, y), True)
    initial = preview()
    scene.frame((x + distance, y), True)
    scene.frame((x + distance, y), True)
    assert read() != start and preview() != initial, f'{case} preview never changed'
    scene.frame((x, y), True)
    scene.frame((x, y), True)
    assert read() == start
    samples = []
    previous = start
    for step in range(1, 2 * steps + 1):
        travel = min(step, 2 * steps - step)
        dx = round(distance * travel / steps)
        before = app.runs if app else 0
        row = scene.frame((x + dx, y), True)
        value = read()
        if edit:
            assert cache.geometry.gesture is None and value != previous, (case, step, value)
            previous = value
        else:
            assert cache.geometry.gesture and value == start + dx, (case, step, dx, value)
        if app:
            row['app_draws'] = app.runs - before
            assert row['app_draws'] == 1 and app.ready, app.error
        row.update(dx=dx, value=value)
        samples.append(row)
    release = scene.frame((x, y))
    idle = scene.settle()
    assert samples[-1]['value'] == read() == start and not cache.geometry.gesture, 'Drag did not reverse'
    if app:
        assert app.extent() == initial_extent
    cpu = summary([s['cpu_us'] for s in samples])
    finished = summary([s['finished_us'] for s in samples])
    del cpu['samples_us'], finished['samples_us']
    return {
        'case': case, 'sample': sample, 'look': look, 'interaction': 'offset' if edit else 'divider',
        'cpu': cpu, 'finished': finished, 'frames': len(samples), 'median_runs': median(s['runs'] for s in samples),
        'over_120hz_budget': sum(s['finished_us'] > 1e6 / 120 for s in samples),
        'over_80hz_budget': sum(s['finished_us'] > 1e6 / 80 for s in samples),
        'frames_in_70s': sum(1e6 / 80 < s['finished_us'] <= 1e6 / 70 for s in samples),
        'idle': idle, 'release': release, 'samples': samples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--steps', type=int, default=32, help='moves each way, one frame per move')
    parser.add_argument('--size', type=int, nargs=2, default=(807, 1863), metavar=('WIDTH', 'HEIGHT'))
    parser.add_argument('--cases', nargs='+', choices=CASES)
    parser.add_argument('--entry-points', type=Path, help='path to the Entry Points main.py')
    parser.add_argument('--egl-device', type=int, help='use an EGL device instead of a hidden GLFW window')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.steps < 1 or args.steps > args.size[0] // 6 or min(args.size) < 1:
        parser.error('Use a positive size and 1 to width/6 steps')
    if args.egl_device is not None:
        os.environ['PYOPENGL_PLATFORM'] = 'egl'
    from OpenGL import GL

    from meltygui.core.runtime.toggles import Toggles

    Toggles.developer_mode = Toggles.Rust.auto_cache = True
    with ExitStack() as stack:
        folder = Path(stack.enter_context(TemporaryDirectory(prefix='style-studio-')))
        studio = load_studio(folder)
        path = (args.entry_points or studio.entry_points_path).resolve()
        cases = args.cases or list(CASES)
        guests = [name for name in cases if CASES[name][0] == 'Entry Points']
        if guests and not path.is_file():
            if args.cases or args.entry_points:
                parser.error(f'Entry Points not found at {path}. Use --entry-points /path/to/main.py')
            print('Skipping Entry Points cases. Pass --entry-points /path/to/main.py to include them.')
            cases = [name for name in cases if name not in guests]
        elif guests:
            from gui_tiles_entry_points import offline_app
            studio.draw_entry_points = stack.enter_context(offline_app(path, studio=True))
        renderer = stack.enter_context(graphics(args.size, args.egl_device))
        results = []
        for case in cases:
            with closing(Studio(studio, renderer, args.size)) as scene:
                row = measure(scene, case, args.steps)
            results.append(row)
            print(f'{case:13} CPU {row["cpu"]["median_ms"]:6.2f} ms  '
                  f'finished {row["finished"]["median_ms"]:6.2f} ms  p95 {row["finished"]["p95_ms"]:6.2f}  '
                  f'over 8.33 ms {row["over_120hz_budget"]:3}/{row["frames"]}  '
                  f'over 12.5 ms {row["over_80hz_budget"]:3}/{row["frames"]}  '
                  f'70-79 FPS cost {row["frames_in_70s"]:3}/{row["frames"]}', flush=True)
        report = {'renderer': GL.glGetString(GL.GL_RENDERER).decode(), 'version': GL.glGetString(GL.GL_VERSION).decode(),
                  'backend': 'GLFW' if args.egl_device is None else 'EGL', 'size': args.size,
                  'steps': args.steps, 'background': True, 'results': results}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
