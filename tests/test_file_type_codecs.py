"""The source write gate (code/fileref.py `is_editable_source`, the
mcp_hotswap gate): which files code edits and hotswap may write, on a
desktop and inside an iOS app.

Run from repo root with the project venv:
    .venv/bin/pytest tests/test_file_type_codecs.py
"""
from meltygui.code.fileref import is_editable_source


def test_editable_gate_outside_project(tmp_path):
    (tmp_path / "test_folder").mkdir()
    assert not is_editable_source(tmp_path / "test_folder" / "notes.txt")


def test_ios_signed_bundle_is_read_only_even_with_writable_modes(tmp_path, monkeypatch):
    from meltygui.code import fileref
    bundle = tmp_path / "Melty.app" / "app"
    bundle.mkdir(parents=True)
    source = bundle / "editor.py"
    source.write_text("value = 1\n")
    workspace = tmp_path / "Documents" / "editor.py"
    workspace.parent.mkdir()
    workspace.write_text("value = 1\n")
    monkeypatch.setattr(fileref.sys, "platform", "ios")
    monkeypatch.setattr(fileref, "_EDITABLE_ROOTS", [bundle, workspace.parent])
    monkeypatch.setattr(fileref, "_EDITABLE_SOURCE_CACHE", {})
    assert not is_editable_source(source)
    assert is_editable_source(workspace)
