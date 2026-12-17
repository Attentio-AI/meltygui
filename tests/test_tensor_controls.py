"""The voxel renderer's label atlas owns its GL texture per text set and font."""
from types import SimpleNamespace

from meltygui.core.graphics import tensor_core
from meltygui.core.graphics.gl_state import GLState


def test_label_atlas_keeps_resources_until_text_or_supplied_font_changes(monkeypatch):
    baked, deleted = [], []

    def bake(texts, gl_state, font=None):
        baked.append((texts, font))
        return SimpleNamespace(texture_id=len(baked)), {}

    monkeypatch.setattr(tensor_core, 'bake_texts', bake)
    monkeypatch.setattr('meltygui.core.graphics.gl_state.current_context', lambda: 42)
    monkeypatch.setattr(tensor_core.gl, 'glDeleteTextures', lambda ids: deleted.extend(ids))
    state = GLState()
    first_font, second_font = object(), object()
    first = tensor_core._label_atlas(state, ('batch',), font=first_font)
    assert tensor_core._label_atlas(state, ('batch',), font=first_font) is first
    second = tensor_core._label_atlas(state, ('batch',), font=second_font)
    assert second is not first
    tensor_core._label_atlas(state, ('token',), font=second_font)
    assert baked == [(('batch',), first_font), (('batch',), second_font), (('token',), second_font)]
    state.release()
    GLState.flush_deletes()
    assert sorted(deleted) == [1, 2, 3]
