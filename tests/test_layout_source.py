"""The scanner reports byte positions within a definition, including nested calls."""
from meltygui.model.source_model import Source


def test_multiline_geometry_spans_and_unicode():
    code = """@gui(height=None)
def render(rows, size=expensive()):
    for row in rows:
        título = 'not a draw.dummy(x, y)'
        imgui.dummy(100,  # the width
                    height=max(1, row.height + 8))
"""
    body, statements, calls, reads, safe = Source._layout(code)
    encoded = code.encode()
    assert encoded[body:].lstrip().startswith(b"for row")
    assert [name for _, _, _, name, _, _ in calls] == ["imgui.dummy", "max"]
    _, _, _, _, args, scope = calls[0]
    assert [(name, encoded[a:b].decode()) for name, a, b in args] == [
        ("", "100"), ("height", "max(1, row.height + 8)")]
    assert scope == ["row"]
    assert statements and reads and safe


def test_generator_binds_its_item_before_the_measurement():
    code = "def total(rows):\n    return sum(extent(row) for row in rows)\n"
    _, _, calls, reads, _ = Source._layout(code)
    assert [scope for _, _, _, path, _, scope in calls if path == "extent"] == [["row"]]
    assert [scope for _, _, path, _, scope in reads if path == "row"] == [["row"]]
