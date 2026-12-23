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

import style_controls
import style_gallery as gallery
import style_scenes as scene
from style_controls import Effects, Lens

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
MATERIALS = ("Glass", "Frost", "Prism", "Blur", "Shadow")
PRESET_ROWS = (tuple(name for name in PRESETS if name not in MATERIALS), MATERIALS)
TABS = (*VIEWS, "Gallery")
SECTIONS = ("Style", "View", "Effects", "Shaders")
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


def upgrade(presets, scenes, library):
    """Add missing declarations to earlier editable copies, leaving tuned fields in place."""
    text = presets.text
    if "class Glass(Look):" not in text:
        template = Source(defaults)
        template.file.ready(reading=True)
        new = Source(template.text, "presets.py")
        lens = Lens(enabled=True, **gallery.parameters(library.glass))
        shadow = gallery.parameters(library.shadow)
        fx = Effects(shadow=shadow["strength"], shift=shadow["offset"][0], drop=shadow["offset"][1],
                     blur=shadow["blur"], shadow_tint=shadow["tint"], reach=shadow["reach"])
        radius = gallery.parameters(library.blur)["radius"]
        new.tree["Shadow"]["effects"] = Code(literal(fx))
        new.tree["Blur"]["effects"] = Code(literal(Effects(backdrop_blur=radius)))
        # The old gallery had one mix for the whole desk. Keep that mix on its main preset.
        if "glass" in Desk.stack:
            if "shadow" not in Desk.stack:
                fx.shadow = 0.
            if "blur" in Desk.stack:
                fx.backdrop_blur = radius
                fx.blur_last = Desk.stack.index("blur") > Desk.stack.index("glass")
        elif "blur" in Desk.stack and "shadow" in Desk.stack:
            fx.backdrop_blur = radius
            new.tree["Blur"]["effects"] = Code(literal(fx))
            fx.backdrop_blur = 0.
        if fx.blur_last:
            new.tree["Blur"]["glass"] = Code(literal(lens))
            new.tree["Blur"]["effects"] = Code(literal(fx))
            fx.backdrop_blur, fx.blur_last = 0., False
        new.tree["Glass"]["glass"] = Code(literal(lens))
        new.tree["Glass"]["effects"] = Code(literal(fx))

        first = new.text.rindex("@save", 0, new.text.index("class Glass("))
        extra = new.text[first:new.text.index("styles = {")]
        text = text.replace("from style_controls import (", "from style_controls import (\n    Lens,", 1)
        text = text.replace("\n    effects = Effects(", "\n    glass = Lens()\n    effects = Effects(")
        added = "".join(f"    {name}: style({name}),\n" for name in MATERIALS)
        text = text.replace("styles = {\n", extra + "styles = {\n" + added, 1)
    if "    ColorMode," not in text:
        text = text.replace("from style_controls import (", "from style_controls import (\n    ColorMode,", 1)
    if "preset.overlay.style()" in text:
        text = text.replace("preset.overlay.style()", "preset.overlay.style(preset)")
    if text != presets.text:
        if "class Glass(Look):" not in text:
            raise ValueError("Could not locate the styles table in style_presets.py")
        compile(text, presets.path, "exec")
        presets.text = text

    text = scenes.text
    if "fx = effects(knobs.effects)" in text:
        text = text.replace("fx = effects(knobs.effects)", "fx = effects(knobs.effects, knobs.glass)")
        text = text.replace("def effects(values):", "def effects(values, glass):")
        old = '''    stages = []
    if values.shadow:
        stages.append(effect("""
            float d = shape(p - vec2(0.0, fall));
            float a = 1.0 - smoothstep(-blur, blur, d);
            return vec4(0., 0., 0., strength * a);
        """, strength=values.shadow, fall=values.drop,
            blur=max(0.01, values.blur),
            reach=abs(values.drop) + abs(values.blur)))
'''
        if old in text:
            text = text.replace(old, "    stages = values.stack(glass)\n")
        else:
            text = text.replace("    stages = []", "    stages = values.stack(glass)", 1)
    # Earlier editable scenes supplied the fill directly.
    text = text.replace("        background=background,\n        font_size=size,",
                        "        background=fill.adjust(background, rules.level),\n        font_size=size,", 1)
    if "font_color=" not in text:
        text = text.replace("        font_size=size,", "        font_size=size,\n        font_color=text.ink(),", 1)
    if text != scenes.text:
        scenes.text = text


class Studio:
    def __init__(self):
        LAB.mkdir(parents=True, exist_ok=True)
        self.scenes = editable(scene)
        self.shaders = editable(effects)
        self.samples = editable(gallery)
        self.presets = editable(defaults)
        self.module = ModuleType("studio_presets")
        self.module.__file__ = self.presets.path
        sys.modules[self.module.__name__] = self.module
        self.problem = ""
        try:
            style_controls.shaders = gallery.library(self.shaders, run)
        except Exception as error:
            self.problem = str(error)
        try:
            upgrade(self.presets, self.scenes, style_controls.shaders)
            run(scene, self.scenes)
            run(gallery, self.samples)
        except Exception as error:  # noqa: BLE001 - leave invalid Python editable
            self.problem = str(error)
        try:
            run(self.module, self.presets)
        except Exception as error:  # noqa: BLE001 - leave invalid Python editable
            self.problem = str(error)
            run(self.module, Source(defaults))
        if Desk.section == "Gallery":
            Desk.section = "Style"
            inside = [name for name in Desk.stack if name in ("glass", "blur")]
            Desk.preset = inside[-1].title() if inside else "Shadow"
            Desk.layer, Desk.applied = "Base", bool(Desk.stack) and not Desk.bypass
            Desk.view = "Gallery" if Desk.gallery_view == "Sample" else Desk.gallery_view
        self.select()
        # Start tracking preset fields before the editor requests its first reading.
        self.scope.lines()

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

    def update(self):
        try:
            for key, saved in (("Base", self.look), ("Overlay", self.look.overlay)):
                text = self.controls[key].text
                if text.color_mode is style_controls.ColorMode.Inherit and text.font_color != saved.text.font_color:
                    text.color_mode = style_controls.ColorMode.Offset
            self.change()
            self.problem = ""
        except (KeyError, TypeError, ValueError) as error:
            self.problem = str(error)

    def reset(self):
        look = getattr(defaults, Desk.preset)
        self.controls = deepcopy({"Base": look.base(), "Overlay": look.overlay})
        self.change()
        Desk.applied = True

    def apply(self):
        if Desk.section == "View" and Desk.view == "Gallery":
            run(gallery, self.samples)
        elif Desk.section == "Shaders":
            style_controls.shaders = gallery.library(self.shaders, run)
        elif Desk.section == "Style":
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
def presets(input_value: str):
    previous = input_value
    for i, names in enumerate(PRESET_ROWS):
        changed, value = draw_tabs(input_value, options=names, key=i, height=32)
        if changed:
            input_value = value
    return input_value != previous, input_value


@gui
def preview(input_value: int, width=0., height=0.):
    sample = Desk.view == "Gallery"
    controls = studio.controls.values()
    if sample or any(layer.enabled and (layer.glass.enabled or layer.effects.backdrop_blur)
                     for layer in controls):
        gallery.backdrop(sample, left=0, top=0)
        imgui.set_cursor_pos((0, 0))
    view = VIEWS.get(Desk.view)
    data = {"Tree": Desk.data, "Entry Points": entry}.get(Desk.view, Desk.albums)
    if sample:
        data = Desk.preset

        def view(name):
            gallery.sample(name, melty_window=True, content_offset=(0, 0),
                           initial=dict(left=width * 0.12, top=height * 0.29,
                                        width=width * 0.76, height=height * 0.38))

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
            with panes.cell("Controls"), rows(("Presets", "Layer", "Fields"), fixed=(76, 40, None),
                                              key="controls", padding=0) as controls:
                with controls.cell("Presets"):
                    selected, Desk.preset = presets(Desk.preset)
                    if selected:
                        Desk.layer, Desk.applied = "Base", True
                        studio.select()
                with controls.cell("Layer"):
                    adjusted, Desk.layer = toolbar(Desk.layer, Desk.applied)
                with controls.cell("Fields"):
                    layer = studio.controls[Desk.layer]
                    edited, _ = draw_any(layer, expand=2, key=(Desk.preset, Desk.layer))
            with panes.cell("Preview"), rows(("Tabs", "View"), fixed=(40, None), key="preview", padding=0) as views:
                with views.cell("Tabs"):
                    switched, Desk.view = draw_tabs(Desk.view, options=TABS, height=32, name="views")
                with views.cell("View"):
                    if selected or adjusted or edited or switched:
                        revision += 1
                        draw_state.revision = revision
                    hit = False
                    if edited:
                        studio.update()
                    if Desk.view == "Gallery":
                        with rows(("Effects", "Sample"), fixed=(172, None), key="gallery", padding=0) as samples:
                            with samples.cell("Effects"):
                                hit, choice = gallery.samples(Desk.effect, layer=layer, revision=revision,
                                                              key=(Desk.preset, Desk.layer))
                                if hit:
                                    Desk.effect = choice
                                    Desk.applied = True
                                    studio.update()
                                    cache.invalidate(layer)
                                    revision += 1
                                    draw_state.revision = revision
                            with samples.cell("Sample"):
                                preview(revision)
                    else:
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
                    in_gallery = Desk.section == "View" and Desk.view == "Gallery"
                    document = studio.presets if preset else studio.scenes
                    start = editor.pane is None and not editor.view_rows
                    shaders = Desk.section == "Shaders"
                    if shaders:
                        document = studio.shaders
                    elif in_gallery:
                        document = studio.samples
                    typing, _ = draw_editor(document, state=editor, widgets=False,
                                            key=document.path)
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
                    elif editor.pane and (start or action or (selected and preset) or (shaders and hit)
                                          or (switched and Desk.section == "View")):
                        if shaders:
                            span = getattr(document.tree.get(Desk.effect), "span", None)
                            if span:
                                editor.pane.jump(span[0] + 1, flash=False)
                        elif preset:
                            span = studio.scope.lines()
                            if span:
                                editor.pane.jump((span[0] + span[1]) // 2, flash=False)
                        else:
                            target = VIEWS.get(Desk.view) if Desk.section == "View" else scene.effects
                            editor.pane.jump(inspect.unwrap(target or gallery.sample).__code__.co_firstlineno)
                    if studio.problem:
                        show_error(studio.problem, cache, "source")
            split[:] = panes.sizes()
