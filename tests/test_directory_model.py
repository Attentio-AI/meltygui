"""Desktop bookmarks navigate without changing the selected file or folder."""

from pathlib import Path

import pytest

from meltygui.model.directory_model import Listing


@pytest.fixture
def bookmarks(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    config = tmp_path / 'settings'
    monkeypatch.setenv('XDG_CONFIG_HOME', str(config))
    path = config / 'gtk-3.0' / 'bookmarks'
    path.parent.mkdir(parents=True)
    return path


def test_favorites_follow_desktop_order_and_labels(bookmarks, tmp_path):
    bookmarks.write_text(
        'file:///work%20in%20progress Current work\n'
        'file:///other Current work\n'
        'file:///other/ Duplicate\n'
        'bad line\nsftp://[bad\nfile:///bad%00path\n'
        'file://localhost/music%20%26%20sound\n'
        'file:///\n'
    )
    assert list(Listing(tmp_path).favorites.items()) == [
        ('/work in progress', 'Current work'),
        ('/other', 'Current work'),
        ('/music & sound', 'music & sound'),
        ('/', '/'),
    ]


def test_legacy_bookmarks_only_when_the_desktop_file_is_missing(bookmarks, tmp_path):
    assert not Listing(tmp_path).favorites
    (tmp_path / '.gtk-bookmarks').write_text('file:///tmp Temporary\n')
    assert Listing(tmp_path).favorites == {'/tmp': 'Temporary'}
    bookmarks.write_text('')
    assert not Listing(tmp_path).favorites


def test_only_connect_requests_a_mount(bookmarks, tmp_path, monkeypatch):
    import subprocess

    uri = 'sftp://host.example/work'
    bookmarks.write_text(f'{uri} Shared work\n')
    calls = []

    def run(args, **kwargs):
        calls.append(args[1])
        assert args[-1] == uri
        if 'mount' not in calls:
            raise subprocess.CalledProcessError(2, args)
        return subprocess.CompletedProcess(args, 0, f'local path: {tmp_path}\n'.encode())

    monkeypatch.setattr('shutil.which', lambda name: '/usr/bin/gio')
    monkeypatch.setattr(subprocess, 'run', run)
    assert Listing(tmp_path).favorites == {uri: 'Shared work'}
    assert not calls
    assert Listing(uri).folder is None
    assert calls == ['info']
    assert Listing(uri, connect=True).folder == Path(tmp_path)
    assert calls == ['info', 'mount', 'info']
