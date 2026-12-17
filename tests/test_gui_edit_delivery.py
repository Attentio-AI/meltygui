"""Edit delivery on the GL host. Check the captions and document after the pointer stops."""
import pytest
from editor_host import Host

from meltygui import gui
from meltygui.core.windowing import window_constants as keys
from meltygui.rust import draw_button, draw_editor
from meltygui.state.editor_state import EditorState


def test_reversing_a_scalar_during_an_unanswered_edit():
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui

    cache = RetainedGui(graphics=False)

    @cache.gui
    def toggle(input_value: bool, view_events=None):
        if "press" in view_events:
            return True, not input_value
        return False, input_value

    try:
        toggle(False)
        node = cache.graph.nodes()[0]
        for expected in (True, False, True):
            cache.send(node, "press")
            cache.flush()
            assert toggle(False) == (True, expected)
    finally:
        cache.close()


def test_a_command_is_never_the_next_menu_input():
    menu = {"Run": len}
    calls = []
    outputs = []

    @gui(height=30)
    def command(input_value: dict, event=None):
        calls.append(input_value)
        if event.left_mouse_down():
            return True, input_value["Run"]
        return False, input_value

    @gui
    def parent(input_value: dict):
        picked, leaf = command(input_value)
        if picked:
            outputs.append(leaf)

    host = Host(parent, input_value=menu)
    try:
        host.click(10, 10)
        host.click(10, 10)
        assert outputs == [len, len]
        assert all(value is menu for value in calls), calls
    finally:
        host.close()


@pytest.mark.parametrize("multiple", [False, True])
def test_the_group_rebuilds_captions_by_release(multiple):
    selection = ["A"] if multiple else "A"
    painted = {}

    @gui
    def group(input_value: object):
        picked = None
        for item in "AB":
            selected = item in input_value if multiple else item == input_value
            painted[item] = selected
            pressed, _ = draw_button(f"{selected} {item}", key=item, height=24)
            if pressed:
                picked = item
        if picked is None:
            return False, input_value
        if multiple:
            input_value[:] = [picked]
            return True, input_value
        return True, picked

    @gui
    def parent(input_value: tuple):
        nonlocal selection
        _, selection = group(selection)

    host = Host(parent, input_value=())
    try:
        original = selection
        host.cache.executor.end_frame()
        host.frame((10, 36), True)
        assert not host.cache.executor.end_frame()
        host.frame((10, 36), False)
        assert not host.cache.executor.end_frame()
        assert selection == (["B"] if multiple else "B")
        if multiple:
            assert selection is original
        assert painted == {"A": False, "B": True}
    finally:
        host.close()


@pytest.mark.parametrize("shape", ["direct", "cached", "nested"])
@pytest.mark.parametrize("policy", ["keep", "uppercase", "reject"])
def test_editor_burst(shape, policy):
    state = EditorState()
    model = "x"
    edits = []

    def body():
        nonlocal model
        changed, text = draw_editor(model, state=state, single_line=True, complete=False,
                                    width=260, height=28, name="field")
        if changed:
            edits.append(text)
            if policy == "keep":
                model = text
            elif policy == "uppercase":
                model = text.upper()

    @gui
    def panel(input_value: tuple):
        body()

    @gui
    def root(input_value: tuple):
        panel(())

    def app():
        if shape == "direct":
            body()
        elif shape == "cached":
            panel(())
        else:
            root(())

    host = Host(app)
    try:
        host.click(12, 10)
        host.frame(keys=[(keys.KEY_END, 0)])
        shown = []
        for char in "abcd":
            host.frame(keys=[(ord(char.upper()), 0)], text=char)
            shown.append(state.editor.doc.text)
        for _ in range(5):
            host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
        doc = state.editor.doc
        expected = {"keep": "xabcd", "uppercase": "XABCD", "reject": "x"}[policy]
        assert model == doc.text == expected
        assert len(edits) == 4
        if policy == "keep":
            assert shown == ["xa", "xab", "xabc", "xabcd"]
            assert doc.caret == doc.anchor == 5
        if policy == "reject":
            assert edits[-1] == "xabcd"
    finally:
        host.close()


def test_an_arrow_ends_rejected_typing():
    state = EditorState()
    host = Host(draw_editor, input_value="x", state=state, single_line=True, complete=False,
                width=260, height=28)
    host.adopt = False
    try:
        host.click(12, 10)
        host.frame(keys=[(keys.KEY_END, 0)])
        host.frame(keys=[(keys.KEY_A, 0)], text="a")
        host.frame(keys=[(keys.KEY_LEFT, 0)])
        for _ in range(5):
            host.frame()
        assert state.editor.doc.text == "x"
    finally:
        host.close()


def test_typing_over_a_selection_and_undo():
    from meltygui.state.core_undo import UndoManager
    UndoManager.stack.history.clear()
    UndoManager.stack.redo_stack.clear()
    state = EditorState()
    host = Host(draw_editor, input_value="left end", state=state, single_line=True, complete=False,
                width=260, height=28)
    try:
        host.click(12, 10)
        host.frame(keys=[(keys.KEY_END, 0)])
        for _ in range(3):
            host.frame(keys=[(keys.KEY_LEFT, keys.MOD_SHIFT)])
        doc = state.editor.doc
        assert doc.selection == (5, 8)
        host.frame(keys=[(keys.KEY_X, 0)], text="x")
        assert doc.text == "left x" and doc.caret == doc.anchor == 6
        UndoManager.undo()
        host.frame()
        assert doc.text == "left end"
        UndoManager.redo()
        host.frame()
        assert doc.text == "left x"
        host.frame()
        assert host.arguments["input_value"] == doc.text
    finally:
        host.close()


def test_a_continuous_edit_does_not_reenter_the_parent_sharing_its_model():
    model = {"count": 0}

    @gui
    def child(input_value: dict, event=None):
        moved = event.left_mouse_drag()
        if moved:
            input_value["count"] += 1
        return moved, input_value

    @gui
    def parent(input_value: dict):
        child(input_value)

    host = Host(parent, input_value=model)
    try:
        host.frame((10, 10), True)
        host.cache.executor.end_frame()
        for x in (35, 55, 75):
            host.frame((x, 10), True)
            assert not host.cache.executor.end_frame()
        host.frame((75, 10), False)
        assert model["count"] == 3
    finally:
        host.close()


def test_two_panes_share_one_document_without_duplicate_runs():
    from meltygui import Source
    from meltygui.editor import syntax

    syntax.tools()
    source = Source("LIMIT = 10\nREADY = True\n")
    left, right = EditorState(), EditorState()

    @gui
    def pair(input_value: tuple):
        draw_editor(source, name="first", state=left, left=0.0, top=0.0, width=340, height=180)
        draw_editor(source, name="second", state=right, left=350.0, top=0.0, width=340, height=180)

    host = Host(pair, input_value=())
    try:
        host.click(95, 8)
        host.frame(keys=[(keys.KEY_END, 0)])
        host.cache.executor.end_frame()
        duplicates = []
        for char in "34":
            host.frame(keys=[(ord(char), 0)], text=char)
            duplicates.append(host.cache.executor.end_frame())
        for _ in range(3):
            host.frame()
            duplicates.append(host.cache.executor.end_frame())
        assert left.editor.doc.text == right.editor.doc.text == source.text
        assert source.text.startswith("LIMIT = 1034")
        assert not any(duplicates)
    finally:
        host.close()


@pytest.mark.parametrize("delay", [0, 1, 2])
def test_editor_delayed_acceptance(delay):
    state = EditorState()
    host = Host(draw_editor, input_value="x", state=state, single_line=True, complete=False,
                width=260, height=28)
    host.adopt = False
    try:
        host.click(12, 10)
        host.frame(keys=[(keys.KEY_END, 0)])
        model = "x"
        replies = {}
        for frame, char in enumerate("abcd" + " " * 8):
            model = replies.get(frame, model)
            text = char.strip()
            pressed = [(ord(text.upper()), 0)] if text else []
            changed, value = host.frame(input_value=model, keys=pressed, text=text)
            if changed:
                replies[frame + delay + 1] = value
        assert model == state.editor.doc.text == "xabcd"
    finally:
        host.close()


def test_replacement_arriving_with_a_key():
    state = EditorState()
    host = Host(draw_editor, input_value="x", state=state, single_line=True, complete=False,
                width=260, height=28)
    try:
        host.click(12, 10)
        host.frame(keys=[(keys.KEY_END, 0)])
        host.frame(keys=[(keys.KEY_A, 0)], text="a")
        changed, value = host.frame(input_value="zz", keys=[(keys.KEY_B, 0)], text="b")
        assert changed and value == "zzb"
    finally:
        host.close()



