"""A saved crash report names the app that wrote it."""
import pytest

from meltygui.core.runtime.toggles import Toggles
from meltygui.core.windowing import glfw_utils
from meltygui.core.windowing.surface import Surface


@pytest.fixture
def reports_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(Toggles.CrashReports, 'directory', str(tmp_path))
    monkeypatch.setattr(Toggles.CrashReports, 'auto_save', True)
    return tmp_path


def test_report_header_names_the_app(reports_folder, monkeypatch):
    monkeypatch.setattr(Surface, 'app_id', 'melty-code-editor')
    path = glfw_utils.save_crash_report('Traceback', exception=ValueError('boom'))
    assert 'app: melty-code-editor\n' in open(path).read().split('\n\n')[0]
