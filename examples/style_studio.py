"""Run .venv/bin/python examples/style_studio.py to edit a look beside one live preview."""
import inspect
import os
import shutil
import sys
import tomllib
from copy import deepcopy
from dataclasses import is_dataclass
from pathlib import Path
from types import ModuleType
from typing import ClassVar

import style_gallery as gallery
import style_scenes as scene

from meltygui import (
    Source,
    columns,
    embedded_imports,
    effects,
    gui,
    imgui,
    os_window,
    rows,
    save,
    style,
)
from meltygui.code.hotswap import _recompile_module
from meltygui.core.runtime import app_save
from meltygui.model.tree_model import Code
from meltygui.rust import draw_any, draw_button, draw_editor, draw_tabs
from meltygui.state.editor_state import EditorState
from meltygui.view.common.error_view import show_error

with embedded_imports():
    import style_presets as defaults

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".essential" / "style-studio"
PRESETS = tuple(cls.__name__ for cls in defaults.styles)
VIEWS = {"Tree": scene.tree, "Entry Points": scene.entry_points, "Cards": scene.cards, "Form": scene.form}
TABS = tuple(VIEWS)
SECTIONS = ("Style", "View", "Effects", "Gallery")
GALLERY_TABS = ("Sample", *TABS)
LAYERS = ("Base", "Overlay")


@save(LAB / "desk.pkl")
class Desk:
    view = "Cards"
    preset = "Layered"
    layer = "Base"
    section = "Style"
    effect = "glass"
    stack = ["shadow", "glass"]
    bypass = False
    gallery_view = "Sample"
    applied = True
    data = None
    albums: ClassVar[dict] = {
        "Tides": {"Title": "Low water", "Artist": "Linen", "Year": 2023, "Favorite": True,
                  "Color": (-0.06, 0.86, 0.72)},
        "Signals": {"Title": "Night radio", "Artist": "West End", "Year": 2025, "Favorite": False,
                    "Color": (1.22, 0.46, 0.13)},
        "Orbits": {"Title": "Blue hour", "Artist": "Heliotrope", "Year": 2024, "Favorite": True,
                   "Color": (0.62, 0.40, 1.06)},
        "Field notes": {"Title": "Soft focus", "Artist": "Nightjar", "Year": 2026, "Favorite": False,
                        "Color": (0.38, 0.71, 0.98)}
    }


def dependencies():
    lock = ROOT / "uv.lock"
    if not lock.exists():
        return {"Albums": Desk.albums}
    with lock.open("rb") as stream:
        packages = tomllib.load(stream)["package"]
    by_name = {p["name"]: p for p in packages}
    versions = {(p["name"], p["version"]): p for p in packages}

    def branch(pkg, path):
        data = {"version": pkg["version"]}
        children = pkg.get("dependencies", ())
        for ref in sorted(children, key=lambda item: -len(by_name[item["name"]].get("dependencies", ()))):
            child = ref["name"]
            if child in path:
                continue
            version = ref.get("version")
            target = versions[child, version] if version else by_name[child]
            label = f"{child} {version}" if version else child
            data[label] = branch(target, (*path, child))
        data["wheels"] = len(pkg.get("wheels", ()))
        if "sdist" in pkg:
            data["source"] = pkg["sdist"].copy()
        return data

    return {name: branch(by_name[name], (name,)) for name in ("meltygui", "torch", "pytest") if name in by_name}


def editable(module):
    path = LAB / Path(module.__file__).name
    if not path.exists():
        shutil.copyfile(module.__file__, path)
    document = Source(path)
    document.file.ready(reading=True)
    return document


def run(module, document):
    problem = _recompile_module(module, document.text, document.path)
    if problem:
        raise problem


def literal(value, indent=4):
    """Omit unchanged defaults when a control adds an argument to a constructor."""
    if not is_dataclass(value):
        return app_save.spelled(value)
    default = type(value)()
    args = [f"{key}={literal(item, indent + 4)}" for key, item in vars(value).items()
            if item != getattr(default, key)]
    name = type(value).__name__
    line = f"{name}({', '.join(args)})"
    if len(line) + indent <= 53:
        return line
    pad = "\n" + " " * indent
    return f"{name}({pad}    " + ("," + pad + "    ").join(args) + pad + ")"


class Studio:
    def __init__(self):
        LAB.mkdir(parents=True, exist_ok=True)
        self.scenes = editable(scene)
        self.gallery = gallery.Gallery(editable(effects))
        self.presets = editable(defaults)
        self.module = ModuleType("studio_presets")
        self.module.__file__ = self.presets.path
        sys.modules[self.module.__name__] = self.module
        self.problem = ""
        try:
            self.gallery.run(run)
        except Exception as error:
            self.problem = str(error)
        try:
            run(scene, self.scenes)
        except Exception as error:  # noqa: BLE001 - leave invalid Python editable
            self.problem = str(error)
        try:
            run(self.module, self.presets)
        except Exception as error:  # noqa: BLE001 - leave invalid Python editable
            self.problem = str(error)
            run(self.module, Source(defaults))
        self.select()

    def select(self):
        self.look = getattr(self.module, Desk.preset)
        self.scope = Source(self.look)
        self.controls = deepcopy({"Base": self.look.base(), "Overlay": self.look.overlay})
        self.look.prepare()

    def change(self):
        # Replace only the edited arguments. Source updates both the class and its editor.
        values = {**vars(self.controls["Base"]), "overlay": self.controls["Overlay"]}
        for name, value in values.items():
            previous = getattr(self.look, name)
            if previous != value:
                changes = []
                app_save.places(value, self.scope.tree, name, previous, [], changes)
                for branch, key, item in changes:
                    branch[key] = Code(literal(item))
        self.look.prepare()

    def reset(self):
        look = getattr(defaults, Desk.preset)
        self.controls = deepcopy({"Base": look.base(), "Overlay": look.overlay})
        self.change()
        Desk.applied = True

    def apply(self):
        if Desk.section == "Gallery":
            self.gallery.run(run)
            return
        if Desk.section == "Style":
            run(self.module, self.presets)
        else:
            run(scene, self.scenes)
        self.select()


@gui
def toolbar(input_value: str, applied: bool):
    changed, layer = draw_tabs(input_value, options=LAYERS, width=155, height=32)
    imgui.same_line()
    if draw_button("Bypass" if applied else "Apply", key="toggle", width=78, height=32)[0]:
        Desk.applied = not applied
        changed = True
    imgui.same_line()
    if draw_button("Reset preset", width=None, height=32)[0]:
        studio.reset()
        changed = True
    return changed, layer


@gui
def preview(input_value: int):
    view = VIEWS[Desk.view]
    data = {"Tree": Desk.data, "Entry Points": entry}.get(Desk.view, Desk.albums)
    if Desk.applied:
        studio.module.render(view, data, studio.look)
    else:
        view(data)


if __name__ == "__main__":
    os.environ["ENTRY_POINTS_FLOAT"] = "0"
    path = Path.home() / "Desktop/entry-points/main.py"
    entry = str(path) if path.is_file() else ""
    if Desk.data is None:
        Desk.data = dependencies()
    studio = Studio()

    @os_window(name="Style Studio", app_id="relative-style-studio", width=1580, height=950)
    def style_studio(split: list, editor: EditorState, revision: int, cache=None, draw_state=None):
        sizes = split or (544, 410, None)
        with columns(("Python", "Controls", "Preview"), sizes=sizes, mins=(375, 365, 325), padding=6) as panes:
            browsing = Desk.section == "Gallery"
            if browsing:
                adjusted = edited = selected = False
                with panes.cell("Controls"):
                    try:
                        edited, selected = gallery.controls(studio.gallery, Desk)
                        if edited:
                            studio.problem = ""
                            cache.wake_next(cache.current)
                    except (KeyError, TypeError, ValueError) as error:
                        studio.problem = str(error)
            else:
                with panes.cell("Controls"), rows(("Presets", "Layer", "Fields"), fixed=(40, 40, None),
                                                  key="controls", padding=0) as controls:
                    with controls.cell("Presets"):
                        selected, Desk.preset = draw_tabs(Desk.preset, options=PRESETS, height=32, name="preset")
                        if selected:
                            Desk.layer, Desk.applied = "Base", True
                            studio.select()
                    with controls.cell("Layer"):
                        adjusted, Desk.layer = toolbar(Desk.layer, Desk.applied)
                    with controls.cell("Fields"):
                        edited, _ = draw_any(studio.controls[Desk.layer], expand=2, key=(Desk.preset, Desk.layer))
                        if edited:
                            try:
                                studio.change()
                            except (KeyError, TypeError, ValueError) as error:
                                studio.problem = str(error)
            with panes.cell("Preview"), rows(("Tabs", "View"), fixed=(40, None), key="preview", padding=0) as views:
                with views.cell("Tabs"):
                    if browsing:
                        switched, Desk.gallery_view = draw_tabs(Desk.gallery_view, options=GALLERY_TABS,
                                                               height=32, name="gallery views")
                    else:
                        switched, Desk.view = draw_tabs(Desk.view, options=TABS, height=32, name="views")
                with views.cell("View"):
                    if browsing:
                        view = Desk.gallery_view
                        data = {"Tree": Desk.data, "Entry Points": entry}.get(view, Desk.albums)
                        gallery.preview(studio.gallery.active(Desk), view=VIEWS.get(view), data=data)
                    else:
                        if selected or adjusted or edited or switched:
                            revision += 1
                            draw_state.revision = revision
                        preview(revision)
            with panes.cell("Python"), rows(("Location", "Editor"), fixed=(40, None), key="code", padding=0) as code:
                with code.cell("Location"), columns(("Jump", "Run"), fixed=(None, 94),
                                                   key="navigation", padding=0) as bar:
                    with bar.cell("Jump"):
                        action, Desk.section = draw_tabs(Desk.section, options=SECTIONS, name="source", height=32)
                    with bar.cell("Run"), style(background=(0.04, 0.22, 0.21)):
                        apply = draw_button("Run edits", height=32)[0]
                with code.cell("Editor"):
                    preset = Desk.section == "Style"
                    document = studio.presets if preset else studio.scenes
                    start = editor.pane is None and not editor.view_rows
                    showing_gallery = Desk.section == "Gallery"
                    if showing_gallery:
                        document = studio.gallery.source
                    if action and browsing != showing_gallery:
                        cache.wake_next(cache.current)
                    typing, _ = draw_editor(document, state=editor, widgets=False,
                                            key="gallery" if showing_gallery else "looks" if preset else "scenes")
                    if typing:
                        studio.problem = ""
                    if apply:
                        try:
                            studio.apply()
                            studio.problem = ""
                            draw_state.revision = revision + 1
                            cache.wake_next(cache.current)
                        except Exception as error:  # noqa: BLE001 - leave invalid Python editable
                            studio.problem = str(error)
                    elif editor.pane and (start or action or (selected and (preset or showing_gallery))
                                          or (switched and Desk.section == "View")):
                        if showing_gallery:
                            span = getattr(document.tree.get(Desk.effect), "span", None)
                            if span:
                                editor.pane.jump(span[0] + 1, flash=False)
                        elif preset:
                            span = studio.scope.lines()
                            if span:
                                editor.pane.jump((span[0] + span[1]) // 2, flash=False)
                        else:
                            target = VIEWS[Desk.view] if Desk.section == "View" else scene.effects
                            editor.pane.jump(inspect.unwrap(target).__code__.co_firstlineno)
                    if studio.problem:
                        show_error(studio.problem, cache, "source")
            split[:] = panes.sizes()
