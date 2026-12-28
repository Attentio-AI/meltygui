"""Run .venv/bin/python tools/inspection/derivatives_plan.py to edit a disposable copy."""
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from tempfile import TemporaryDirectory

from meltygui.model.derivatives_model import derivatives
from meltygui.model.source_file_model import flush


def app():
    some_value = 200.0
    some_value_two = 0.5
    return bar(some_value, some_value_two)


def bar(scale, gain):
    width = scale * gain * gain
    right = width + 12  # noqa: F841
    return derivatives()


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / 'scene.py'
        copyfile(__file__, path)
        scene = run_path(str(path))
        source = scene['app']()
        print('Original', dict(source))
        source.width = 100
        print('Edited  ', dict(source))
        flush()
        print('Rerun   ', dict(run_path(str(path))['app']()))


if __name__ == '__main__':
    main()
