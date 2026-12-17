"""Run .venv/bin/python examples/style_studio.py in either Essential worktree."""
import inspect
import json
import os
import shutil
import tomllib
from contextlib import nullcontext
from enum import Enum
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT.name == "meltygui-style-layer-flow-essential"
ENGINE = "Layer Flow" if FLOW else "R2B"
PROFILE = "review" if os.getenv("STYLE_REVIEW") else "local"
if __name__ == "__main__":
    LAB = ROOT / ".essential" / "style-studio" / PROFILE
    for key, folder in (("HOME", "home"), ("XDG_STATE_HOME", "state"), ("XDG_CACHE_HOME", "cache"),
                        ("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"), ("TMPDIR", "tmp")):
        path = LAB / folder
        path.mkdir(parents=True, exist_ok=True)
        os.environ[key] = str(path)
    os.environ["MELTY_STYLE"] = "layers"
else:
    # All previews host the user's real Entry Points, with its normal home and XDG paths.
    role = os.environ.pop("STYLE_COMPARE_PEER", "r2b")
    LAB = ROOT / ".essential" / "style-compare" / PROFILE / role
    LAB.mkdir(parents=True, exist_ok=True)
os.environ["ENTRY_POINTS_FLOAT"] = "0"

import style_scenes as scene

import meltygui
from meltygui import Source, columns, gui, imgui, os_window, rows, save, style
from meltygui.code.hotswap import _recompile_module
from meltygui.core.rendering import _gui_native
from meltygui.rust import draw_any, draw_button, draw_editor
from meltygui.state.editor_state import EditorState
from meltygui.view.common.error_view import show_error


def verify():
    paths = (meltygui.__file__, imgui.core.__file__, _gui_native.__file__)
    print(ENGINE, style.__module__, *paths, sep="\n", flush=True)
    expected = "layers" if FLOW else "relative_style"
    if (not all(Path(p).resolve().is_relative_to(ROOT) for p in paths)
            or not Path(paths[1]).resolve().is_relative_to(ROOT / ".venv")
            or style.__module__ != "meltygui.core.styling." + expected):
        raise RuntimeError(f"Run this example with {ROOT}/.venv/bin/python")


def apply_edits(document):
    try:
        error = _recompile_module(scene, document.text, document.path)
    except Exception as exc:  # noqa: BLE001 - keep the editor open for invalid demo code
        error = exc
    return f"{type(error).__name__}   {error}" if error else ""


def samples():
    target = LAB / "scenes.py"
    if not target.exists():
        shutil.copyfile(scene.__file__, target)
        return Source(target), ""
    document = Source(target)
    document.file.ready()
    return document, apply_edits(document)


def launcher():
    # Entry Points saves some appearance settings into its own modules.
    # Give the guest private sources and tasks that only print a result.
    guest = LAB / "entry-points"
    guest.mkdir(exist_ok=True)
    for file in (ROOT.parent / "entry-points").glob("*.py"):
        if not file.name.startswith("test_") and not (guest / file.name).exists():
            shutil.copyfile(file, guest / file.name)
    settings = LAB / "state" / "entry-points" / "dock.json"
    if not settings.exists():
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"tab": "all", "tab_open": {"all": list(Desk.albums)[:2]},
                                        "favorites": list(Desk.albums)}))
    for name, album in Desk.albums.items():
        repo = Path.home() / "Desktop" / name
        repo.mkdir(parents=True, exist_ok=True)
        env = repo / ".venv"
        if not env.exists() and not env.is_symlink():
            env.symlink_to(ROOT / ".venv", target_is_directory=True)
        if (repo / "pyproject.toml").exists():
            continue
        (repo / ".git").mkdir(exist_ok=True)
        (repo / ".melty").write_text(json.dumps({"tint": album["Color"]}))
        (repo / "pyproject.toml").write_text(
            '[tool.melty.tasks.Credits]\ncmd = "python credits.py"\n'
            '[tool.melty.tasks."Track list"]\ncmd = "python track_list.py"\n')
        for task in ("main", "credits", "track_list"):
            (repo / f"{task}.py").write_text(
                f'if __name__ == "__main__":\n    print({str(album["Title"] + " / " + task)!r})\n')
    return str(guest / "main.py")


def dependencies():
    with (ROOT / "uv.lock").open("rb") as stream:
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


Mode = Enum("Mode", "Offset Relative Flat")
Scope = Enum("Scope", "All Fields Numbers Collections Buttons")
TABS = ("Tree", "Entry Points", "Cards", "Form")
ACCENT = (0.44, 0.89, 0.78) if FLOW else (0.55, 0.74, 1.0)


def controls(base):
    return {
        "Enabled": base,
        "Text": {"font_size": 0, "weight": 0, "font": "Inter" if base else "", "mode": Mode.Offset},
        "Fill": {"background": (0.035, 0.095, 0.14) if base else (0.0, 0.0, 0.0),
                 "alpha": 0.0, "mode": Mode.Offset},
        "Shape": {"radius": 5 if base else 0, "outline": 0.0, "mode": Mode.Offset,
                  "Corners": dict.fromkeys(("Top left", "Top right", "Bottom right", "Bottom left"), 0)},
        "Spacing": {"margin": 0, "mode": Mode.Offset,
                    "Sides": dict.fromkeys(("Left", "Top", "Right", "Bottom"), 0)},
        "Effects": {"Gloss": 0.025 if base else 0.0, "Rim": 0.0, "Tint": (0.16, 0.82, 1.15), "Width": 2.0,
                    "Shadow": 0.0, "Blur": 8.0, "Drop": 4.0},
        "Rules": {"inside": Scope.All, "Checkboxes": False, "hierarchy": False,
                  "Use stops": False, "level": 0.0, "Inner size": -1, "Inner color": (0.04, 0.03, 0.08)}
    }


@save(LAB / "studio.pkl")
class Desk:
    tab = 2
    picked = 0
    applied = True
    if __name__ == "__main__":
        layers: ClassVar[list] = [controls(True), controls(False)]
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


@gui
def tabs(input_value: int, labels: tuple):
    choice = input_value
    for i, text in enumerate(labels):
        if i:
            imgui.same_line(spacing=6)
        with style(background=(0.04, 0.22, 0.21)) if input_value == i else nullcontext():
            if draw_button(text, key=text, width=None, height=32)[0]:
                choice = i
    return choice != input_value, choice


@gui
def tools(input_value: type):
    picked, applied = input_value.picked, input_value.applied
    for i, title in enumerate(("Base", "Overlay")):
        if i:
            imgui.same_line(spacing=6)
        with style(background=(0.04, 0.22, 0.21)) if picked == i else nullcontext():
            if draw_button(title, key=title, width=None, height=32)[0]:
                picked = i
    imgui.same_line(spacing=12)
    if draw_button("Bypass" if applied else "Apply", name="toggle", width=80, height=32)[0]:
        applied = not applied
    imgui.same_line()
    reset = draw_button("Reset", width=None, height=32)[0]
    changed = (picked, applied) != (input_value.picked, input_value.applied)
    if reset:
        input_value.layers[picked] = controls(picked == 0)
    input_value.picked, input_value.applied = picked, applied
    return reset or changed, input_value


@gui
def code_bar(input_value: int, label=ENGINE):
    jump = None
    imgui.align_text_to_frame_padding()
    imgui.text_colored(label, *ACCENT)
    imgui.same_line(spacing=13)
    for i, name in enumerate(("View", "Style", "Effects")):
        if draw_button(name, width=None, height=30, key=name)[0]:
            jump = i
        if i != 2:
            imgui.same_line()
    imgui.same_line(spacing=12)
    with style(background=(0.04, 0.22, 0.21)):
        if draw_button("Run edits", width=None, height=30)[0]:
            jump = 3
    return jump is not None, jump if jump is not None else input_value


@gui
def preview(input_value: int, revision: int):
    views = (scene.tree, scene.entry_points, scene.cards, scene.form)
    values = (Desk.data, guest, Desk.albums, Desk.albums)
    scene.render(views[input_value], values[input_value], Desk.layers, Desk.applied)


if __name__ == "__main__":
    verify()
    if Desk.data is None:
        Desk.data = dependencies()
    code, initial_error = samples()
    guest = launcher()

    @os_window(name=f"Style studio   /   {ENGINE}", app_id="style-studio", width=1530, height=960,
               no_save=("problem",))
    def studio(split: list, revision: int, editor: EditorState, problem=initial_error, draw_state=None, cache=None):
        with columns(("Code", "Style", "Views"), sizes=split or (540, 390, None),
                     mins=(395, 310, 352), padding=6) as panes:
            with panes.cell("Style"), rows(("Tools", "Fields"), fixed=(42, None), key="style", padding=0) as middle:
                with middle.cell("Tools"):
                    adjusted, _ = tools(Desk)
                with middle.cell("Fields"), style(background=(0.065, 0.078, 0.095)):
                    edited, _ = draw_any(Desk.layers[Desk.picked], key=Desk.picked, expand=2)
            with panes.cell("Views"), rows(("Tabs", "Sample"), fixed=(42, None), key="views", padding=0) as right:
                with right.cell("Tabs"):
                    switched, Desk.tab = tabs(Desk.tab, TABS)
                with right.cell("Sample"):
                    if edited or adjusted:
                        revision += 1
                        draw_state.revision = revision
                        cache.wake_next(cache.current)
                    preview(Desk.tab, revision)
            with panes.cell("Code"), rows(("Jump", "Editor"), fixed=(42, None), key="code", padding=0) as left:
                with left.cell("Jump"):
                    clicked, section = code_bar(-1)
                with left.cell("Editor"):
                    typing, _ = draw_editor(code, state=editor, widgets=False)
                if clicked and section == 3:
                    problem = apply_edits(code)
                    draw_state.revision = revision + 1
                    cache.wake_next(cache.current)
                elif typing:
                    problem = ""
                elif (switched or clicked) and editor.pane is not None:
                    view = (scene.tree, scene.entry_points, scene.cards, scene.form)[Desk.tab]
                    target = (view, scene.layer, scene.effects)[section if clicked else 0]
                    editor.pane.jump(inspect.unwrap(target).__code__.co_firstlineno)
                draw_state.problem = problem
                if problem:
                    show_error(problem, cache, "source")
            split[:] = panes.sizes()
