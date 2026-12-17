"""Call signatures the editor's analysis matches calls against (code_checks):
specs read from a native function's doc line and from a live Python function.
"""
import pytest

import meltygui.code.code_checks as code_checks


def test_doc_signature_alias_name():
    # pyimgui aliases share the canonical signature's doc line
    # (set_cursor_position's doc reads "set_cursor_pos(local_pos)") - the
    # doc parser accepts the alias.
    import meltygui_imgui as imgui
    spec = code_checks._spec_from_doc("set_cursor_position",
                                      imgui.set_cursor_position.__doc__)
    assert spec is not None and spec.named == ["local_pos"], spec


@pytest.mark.parametrize("name", ["rand", "randn", "zeros", "ones", "empty"])
def test_native_variadic_doc_does_not_reject_size_keyword(name):
    # No Torch installation needed for the documented overload notation.
    doc = f"{name}(*size, *, out=None, dtype=None, device=None) -> Tensor"
    assert code_checks._spec_from_doc(name, doc) is None


def test_real_python_varargs_still_reject_unknown_keyword():
    import ast
    def sample(*size, dtype=None):
        pass
    spec = code_checks._live_spec(sample, "sample")
    call = ast.parse("sample(size=(10, 10, 10))").body[0].value
    assert code_checks._match_spec("sample", spec, call) == (
        "sample() got an unexpected keyword argument 'size'")
