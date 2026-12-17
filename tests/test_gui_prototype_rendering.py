"""Real ImGui layout checks for the opt-in native prototype (no GPU required)."""
import pytest
import meltygui_imgui as imgui

pytest.importorskip('meltygui.core.rendering._gui_native')

from conftest import begin_frame, end_frame
from functools import partial
from native_gui_support import native_frame
from meltygui.core.rendering.gui_prototype import _new_native, _bind_native


def test_native_collection_bodies_run_once_per_frame(monkeypatch):
    from meltygui.core.melty import Melty
    from meltygui.core.styling.style_core import ImGuiStyleManager
    from meltygui.examples.rust_gui_demo import make_views, sample_data

    style = ImGuiStyleManager()
    monkeypatch.setattr(Melty, 'style_manager', style)
    monkeypatch.setitem(Melty.global_attrs, 'style_manager', style)
    runtime = _new_native()
    native_count = [0]
    native = make_views(partial(_bind_native, runtime), native_count)
    data = sample_data(3)
    for _ in range(4):
        native_count[0] = 0
        begin_frame()
        imgui.set_next_window_size(800, 600)
        imgui.begin('gui parity')
        with native_frame(runtime, width=320, mouse_pos=(-100, -100)):
            result = native['draw_collection'](data, width=320, name='Values', return_extras=True)
            assert result[0] is False and result[1] is data
            assert result[2].height > 100
        assert native_count[0] == 14
        imgui.end()
        end_frame()
    runtime.clear()


def test_native_exception_balances_imgui_group_and_id():
    runtime = _new_native()

    @partial(_bind_native, runtime)()
    def broken(input_value: object):
        raise ValueError('deliberate')

    @partial(_bind_native, runtime)()
    def following(input_value: object):
        imgui.dummy(50, 20)
        return False, input_value

    begin_frame()
    imgui.begin('gui exception cleanup')
    with native_frame(runtime):
        with pytest.raises(ValueError, match='deliberate'):
            broken(None)
        assert following(3) == (False, 3)
    imgui.end()
    end_frame()  # ImGui asserts here if the failed native wrapper leaked scopes.
