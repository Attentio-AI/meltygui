"""Run .venv/bin/python examples/style_compare.py from R2B Essential."""
import inspect
import os
import shutil
import sys
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from typing import ClassVar


def use_desktop():
    """Reuse this engine’s packages without its comparison_home startup hook, including for scan.py."""
    hook = sys.modules.get("comparison_home")
    if hook is None:
        return
    home = Path(hook.login)
    base = Path(hook.root)
    for key, name in (("HOME", "home"), ("XDG_CACHE_HOME", "cache"), ("XDG_STATE_HOME", "state"),
                      ("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data")):
        if os.getenv(key) == str(base / name):
            del os.environ[key]
    os.environ.setdefault("HOME", str(home))
    original = Path(sys.prefix)
    env = original.parent / ".essential/style-compare/runtime"
    if env == original:
        raise RuntimeError("The comparison runtime still redirects HOME")
    if not (env / "bin/python").exists():
        import venv
        source = Path(hook.__file__).parent
        venv.EnvBuilder(symlinks=True, with_pip=False).create(env)
        dest = env / source.relative_to(original)
        for item in source.iterdir():
            if item.name not in {"comparison.pth", "comparison_home.py", "__pycache__"}:
                (dest / item.name).symlink_to(item, target_is_directory=item.is_dir())
    os.execv(env / "bin/python", [str(env / "bin/python"), "-B", *sys.argv])


ENGINES = {"R2B": "r2b", "Essential": "essential", "Layer Flow": "flow"}
WORKER = sys.argv[1] if len(sys.argv) == 3 and sys.argv[1].removesuffix("-live") in ENGINES.values() else ""
if __name__ == "__main__":
    use_desktop()
if WORKER:
    os.environ["STYLE_COMPARE_PEER"] = WORKER
    if WORKER.startswith("flow"):
        os.environ["MELTY_STYLE"] = "layers"

import style_scenes as scene
import style_studio as studio
from style_controls import migrate
from style_peer import RUNTIMES, remote, serve
from style_studio import Desk, tabs

import meltygui
from meltygui import (
    Source,
    columns,
    embedded_imports,
    gui,
    imgui,
    os_window,
    rows,
    save,
    style,
)
from meltygui.code.hotswap import _recompile_module
from meltygui.core.rendering import _gui_native
from meltygui.core.runtime import app_save
from meltygui.rust import draw_any, draw_button, draw_editor
from meltygui.state.editor_state import EditorState
from meltygui.view.common.error_view import show_error

ENTRY = str(Path.home() / "Desktop/entry-points/main.py")
with embedded_imports():
    import style_presets as defaults

PRESETS = tuple(cls.__name__ for cls in defaults.styles)
PANELS = ("Styles", "Python")
COLORS = {"R2B": (0.48, 0.75, 1.0), "Essential": (0.39, 0.88, 0.70), "Layer Flow": (0.84, 0.68, 1.0)}
VIEWS = (scene.tree, scene.entry_points, scene.cards, scene.form)


@save(studio.LAB / "presets.pkl")
class Compare:
    panel = 0
    selected = 3
    looks: ClassVar[dict] = {}  # Read the old pickled presets once.


class Settings:
    def __init__(self):
        self.module = ModuleType("compare_looks")
        self.module.__file__ = str(studio.LAB / "looks.py")
        sys.modules[self.module.__name__] = self.module
        self.python = None
        self.view = ""
        self.document = None
        self.jump = False

    @property
    def active(self):
        return getattr(self.module, PRESETS[Compare.selected])

    def start(self):
        path = Path(self.module.__file__)
        first = not path.exists()
        if first:
            shutil.copyfile(defaults.__file__, path)
        self.document = Source(path)
        self.document.file.ready(reading=True)
        try:
            self.load(self.document.text)
        except Exception as error:  # noqa: BLE001 - keep broken code editable
            self.load(Source(defaults).text)
            self.select()
            return str(error)
        if first and Compare.looks:
            for name, (base, overlay) in Compare.looks.items():
                look = getattr(self.module, name)
                migrate(look, base)
                migrate(look.overlay, overlay)
            Compare.looks.clear()
            app_save.write()
        self.select()
        return ""

    def load(self, text):
        # The editor owns the file. The other processes only preview the classes.
        with embedded_imports() if WORKER else nullcontext():
            error = _recompile_module(self.module, text, self.module.__file__)
        if error:
            raise error
        self.code = text

    def select(self):
        self.layers = self.active.layers()
        self.active.apply(*self.layers)

    def reset(self):
        original = getattr(defaults, self.active.__name__)
        self.layers = deepcopy(original.layers())
        self.active.apply(*self.layers)

    def publish(self):
        self.python = self.view, self.code

    def snapshot(self, previous):
        source = None if self.python is previous else self.python
        return Desk.tab, Desk.applied, Compare.selected, self.layers, source

    def receive(self, snapshot):
        Desk.tab, Desk.applied, Compare.selected, layers, source = snapshot
        if source is not None:
            view, look = source
            if self.view != view:
                problem = studio.apply_edits(Source(view, "scenes.py"))
                if problem:
                    raise RuntimeError(problem)
                self.view = view
            self.load(look)
        self.active.apply(*layers)


settings = Settings()


@gui
def sample(input_value: int):
    values = (Desk.data, ENTRY, Desk.albums, Desk.albums)
    view, value = VIEWS[Desk.tab], values[Desk.tab]
    if Desk.applied:
        settings.module.render(view, value, settings.active)
    else:
        view(value)


@gui
def header(input_value: str, live: bool):
    with style(font_size=lambda: 21):
        imgui.text_colored(input_value, *COLORS[input_value])
    if live:
        imgui.same_line(spacing=15)
        imgui.text_colored("Live Entry Points", 1.0, 0.76, 0.4)


@gui
def layer_bar(input_value: int, applied: bool):
    changed, Desk.picked = tabs(input_value, ("Base", "Overlay"), width=145, height=34, name="layer")
    imgui.same_line()
    if draw_button("Bypass" if applied else "Apply", name="bypass", width=78, height=32)[0]:
        Desk.applied = not Desk.applied
        changed = True
    imgui.same_line()
    if draw_button("Reset preset", width=None, height=32)[0]:
        settings.reset()
        Desk.applied = True
        changed = True
    return changed, input_value


@gui
def guide(input_value: int):
    hints = ("Drag radius or font_size to change all three.",
             "Try another margin on the same layout.",
             "Drag rim to change the edge light.",
             "Base flattens the color. Toggle enabled.",
             "Open corners to adjust each curve.")
    imgui.text_colored(hints[input_value], 0.68, 0.75, 0.82)


def change_look():
    with rows(("Presets", "Layer", "Hint", "Values"), fixed=(40, 40, 28, None), key="look", padding=0) as panel:
        with panel.cell("Presets"):
            selected, Compare.selected = tabs(Compare.selected, PRESETS, name="preset")
            if selected:
                settings.select()
                Desk.applied = True
                Desk.picked = 0
        with panel.cell("Layer"):
            adjusted, _ = layer_bar(Desk.picked, Desk.applied)
        with panel.cell("Hint"):
            guide(Compare.selected)
        with panel.cell("Values"), style(background=(0.065, 0.078, 0.095)):
            fields = settings.layers[Desk.picked]
            edited, _ = draw_any(fields, expand=2, key=(Compare.selected, Desk.picked))
            if edited:
                settings.active.apply(*settings.layers)
    return selected or adjusted or edited


def change_code(editor, switched, cache, section, draw_state):
    look = settings.active
    switched |= editor.pane is None and section == 1
    with rows(("Jump", "Edit"), fixed=(42, None), key="code", padding=0) as panel:
        with panel.cell("Jump"):
            clicked, jump = studio.code_bar(-1, label=look.__name__)
        if switched:
            section = 1
        if clicked and jump != 3:
            section = jump
        draw_state.section = section
        source = settings.document if section == 1 else document
        with panel.cell("Edit"):
            draw_editor(source, state=editor, widgets=False, key="presets" if section == 1 else "views")
        if clicked and jump == 3:
            try:
                if section == 1:
                    settings.load(source.text)
                else:
                    problem = studio.apply_edits(document)
                    if problem:
                        raise ValueError(problem)
                    settings.view = document.text
                settings.select()
                settings.problem = ""
            except Exception as error:  # noqa: BLE001 - let the user correct the example
                show_error(str(error), cache, "source")
                return False
            settings.publish()
            return True
        if clicked or switched:
            settings.jump = section == 1
            if not settings.jump:
                target = VIEWS[Desk.tab] if section == 0 else scene.effects
                editor.pane.jump(inspect.unwrap(target).__code__.co_firstlineno)
        if settings.jump:
            # Source wakes the pane when the class span is available.
            lines = Source(look).lines()
            if lines and editor.pane is not None:
                first, last = lines
                editor.pane.jump(last - (last - first) // 3, flash=False)
                settings.jump = False
    return False


if __name__ == "__main__":
    print("Entry Points", ENTRY, "home", Path.home(), "state", os.getenv("XDG_STATE_HOME", "default"), flush=True)
    if not Path(ENTRY).is_file():
        raise RuntimeError(f"Entry Points not found at {ENTRY}")
    if Desk.data is None:
        Desk.data = studio.dependencies()
    if WORKER:
        engine = WORKER.removesuffix("-live")
        root = RUNTIMES[engine]
        binding = root.parent / "meltygui-imgui" if engine == "essential" else root / ".venv"
        paths = meltygui.__file__, imgui.core.__file__, _gui_native.__file__
        print(engine, style.__module__, *paths, sep="\n", flush=True)
        for file, folder in zip(paths, (root, binding, root), strict=True):
            if not Path(file).resolve().is_relative_to(folder):
                raise RuntimeError(f"{engine} expected {folder}, got {file}")
        module = "layers" if engine == "flow" else "relative_style"
        if style.__module__ != f"meltygui.core.styling.{module}":
            raise RuntimeError(f"Unexpected style engine for {engine}")
        serve(int(sys.argv[2]), f"style-compare-{studio.PROFILE}-{WORKER}", settings.receive, sample)
    else:
        studio.verify()
        document, problem = studio.samples()
        document.file.ready()
        if not problem:
            settings.view = document.text
        settings.problem = settings.start() or problem
        settings.publish()

        @os_window(name="  /  ".join(ENGINES), app_id=f"style-compare-{studio.PROFILE}", width=1840, height=975)
        def compare(split: list, widths: list, editor: EditorState, revision: int, section=1, draw_state=None, cache=None):
            with columns(("Inspect", "Compare"), sizes=split or (415, None), mins=(380, 984), padding=6) as body:
                with body.cell("Inspect"), rows(("Mode", "Panel"), fixed=(44, None), key="inspector", padding=0) as side:
                    with side.cell("Mode"):
                        flip, Compare.panel = tabs(Compare.panel, PANELS, name="panel")
                        if flip and Compare.panel:
                            app_save.write()  # Show control edits in the Python pane.
                        if settings.problem:
                            show_error(settings.problem, cache, "startup")
                    with side.cell("Panel"):
                        changed = change_code(editor, flip, cache, section, draw_state) if Compare.panel else change_look()
                with body.cell("Compare"), rows(("Switch", "Pair"), fixed=(44, None), padding=0) as work:
                    with work.cell("Switch"):
                        switched, Desk.tab = tabs(Desk.tab, studio.TABS, name="view")
                        if switched and Compare.panel and draw_state.section == 0 and editor.pane is not None:
                            editor.pane.jump(inspect.unwrap(VIEWS[Desk.tab]).__code__.co_firstlineno)
                    if changed or switched or flip:
                        revision += 1
                        draw_state.revision = revision
                        cache.wake_next(cache.current)
                    sizes = widths if len(widths) == len(ENGINES) else None
                    with work.cell("Pair"), columns(ENGINES, sizes=sizes, mins=320, key="pair", padding=4) as pair:
                        for name, engine in ENGINES.items():
                            with pair.cell(name), rows(("Name", "UI"), fixed=(35, None), key=name, padding=0) as pane:
                                with pane.cell("Name"):
                                    header(name, Desk.tab == 1, key=name)
                                with pane.cell("UI"):
                                    if engine == "r2b" and Desk.tab != 1:
                                        sample(revision)
                                    else:
                                        # The launcher's stream threads live for the life of its process.
                                        role = engine + "-live" if Desk.tab == 1 else engine
                                        remote(revision, role=role, state=settings, key=role)
                        widths[:] = pair.sizes()
                split[:] = body.sizes()
