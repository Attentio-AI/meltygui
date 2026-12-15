"""Check source identity independently of layout and replay every gap on the real binding."""
import tempfile
from pathlib import Path

from origins import Inputs, load

from meltygui import imgui
from meltygui.model.source_file_model import flush
from meltygui.model.source_model import Source


def trial(folder, moved):
    inputs = Inputs(load(folder, moved))
    look, file = inputs.look, inputs.source.file
    print('start', file.path, file.head, look.color)
    other = look.independent
    file.text = file.text.replace('0.07, 0.32', '0.17, 0.32', 1)
    print('text before bridge', look.color)
    inputs.apply_editor()
    assert look.color == (0.17, 0.32, 0.46)
    file.grown.read()
    private = Source(file.text, file.path)
    private.tree['Look']['color'] = (0.0, 0.0, 0.0)
    assert look.color == (0.17, 0.32, 0.46)
    inputs.source.tree['color'] = (0.12, 0.51, 0.21)
    assert look.color == (0.12, 0.51, 0.21)
    inputs.write(('color',), (0.1, 0.23, 0.69))
    assert look.color == (0.1, 0.23, 0.69) and look.independent == other
    assert 'color = (0.1, 0.23, 0.69)' in file.text
    print('tree and live', look.color, look.color, look.independent)
    expect = ('metrics', 'row', 'space') if moved else ('gap',)
    shared = None
    capture = imgui.DrawCapture('a2')
    try:
        for value in (8, 14, 92, 14, 8):
            if shared is not None:
                inputs.write(shared, float(value))
            imgui.new_frame()
            imgui.begin('trial')
            capture.begin_view(400, 480, 0, 0, b'trial')
            imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, 0.0))
            try:
                records = inputs.observe()
            finally:
                imgui.pop_style_var()
                capture.end_view(True)
                imgui.end()
                imgui.render()
            print(value, inputs.gaps, inputs.directions)
            if not inputs.gaps:
                print(records)
            shared, = [key for key, column in inputs.directions.items() if column == (1, 1, 0)]
            assert shared == expect
            assert inputs.directions[('scale',)] == (value, value, 0)
            assert inputs.read(shared) == value and inputs.gaps == (value, value, 8)
            flush()
            assert Path(file.path).read_text() == file.text
    finally:
        capture.close()
    assert Inputs(load(folder, moved)).read(shared) == 8.0


if __name__ == '__main__':
    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (680, 580)
    io.fonts.get_tex_data_as_rgba32()
    with tempfile.TemporaryDirectory() as folder:
        for moved in (False, True):
            trial(folder, moved)
    imgui.destroy_context(context)
