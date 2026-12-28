"""`Source(thing, at=...)` (model/source_version_model.py): the code at launch and at a git commit,
read only, in a repository made for the test."""
import importlib.util
import os
import shutil
import subprocess
import sys

import pytest

from meltygui.model import source_version_model
from meltygui.model.source_file_model import flush
from meltygui.model.source_model import Source
from meltygui.model.source_version_model import Fixed, capture, root_of

GIT = shutil.which('git')
FIRST = 'GAIN = 1\n\n\nclass Knobs:\n    level = 1\n'
SECOND = FIRST.replace('level = 1', 'level = 2')
THIRD = SECOND.replace('GAIN = 1', 'GAIN = 3')
FOURTH = THIRD.replace('level = 2', 'level = 4')


def run(folder, *arguments):
    subprocess.run([GIT, '-C', str(folder), '-c', 'user.name=test', '-c', 'user.email=test@example.com', *arguments],
                   check=True, capture_output=True, close_fds=False)


@pytest.fixture
def knobs(tmp_path, request):
    """A module in a repository of its own: committed as FIRST and SECOND, changed to THIRD and not committed."""
    path = tmp_path / 'pkg' / 'knobs.py'
    path.parent.mkdir()
    run(tmp_path, 'init', '-q')
    versions = getattr(request, 'param', (FIRST, SECOND))
    for text in versions:
        path.write_text(text)
        run(tmp_path, 'add', '.')
        run(tmp_path, 'commit', '-q', '-m', 'knobs')
    if not hasattr(request, 'param'):
        path.write_text(THIRD)
    (tmp_path / 'new.py').write_text('NEW = 1\n')               # untracked
    (tmp_path / 'large.py').write_text('LARGE = 1\n' * 10)      # untracked, over the cap of this test
    name = f'version_knobs_{request.node.name}'
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    del sys.modules[name]


def test_the_launch_version_is_the_working_state_when_the_first_source_was_made(knobs, tmp_path, monkeypatch):
    monkeypatch.setattr(source_version_model, 'LARGEST', 50)
    status = subprocess.run([GIT, '-C', str(tmp_path), 'status', '--porcelain'], capture_output=True, text=True, close_fds=False).stdout
    disk = Source(knobs.Knobs)                          # the first source of the repository: its state is kept from here
    kept = capture(knobs.__file__)
    kept.done.wait()
    assert kept.error is None and root_of(knobs.__file__) == str(tmp_path) and 'large.py' in kept.left and 'new.py' not in kept.left
    # Nothing was written into the repository: its index and its objects are as they were.
    assert subprocess.run([GIT, '-C', str(tmp_path), 'status', '--porcelain'], capture_output=True, text=True, close_fds=False).stdout == status
    assert subprocess.run([GIT, '-C', str(tmp_path), 'cat-file', '-e', kept.tree], capture_output=True, close_fds=False).returncode != 0
    # Unchanged since: read from disk. Then the file changes, and the launch version is still what it was.
    launch = Source(knobs.Knobs, at='launch')
    assert isinstance(launch.file, Fixed) and launch.file.fixed and launch.tree['level'] == 2 and launch.file.text == THIRD
    disk.tree['level'] = 4
    flush()
    assert open(knobs.__file__).read() == FOURTH and launch.tree['level'] == 2
    assert Source(knobs, at='launch').file is launch.file
    # A file first asked for after it changed is read from the captured tree.
    (tmp_path / 'new.py').write_text('NEW = 2\n')
    assert Source(tmp_path / 'new.py', at='launch').text == 'NEW = 1\n'
    source_version_model.VERSIONS.pop((knobs.__file__, 'launch'))
    assert Source(knobs, at='launch').text == THIRD
    # One left out for its size is said, not answered with another state.
    (tmp_path / 'large.py').write_text('LARGE = 2\n')
    large = Source(tmp_path / 'large.py', at='launch')
    assert large.text == '' and 'not kept' in large.file.error


def test_a_commit_is_read_like_the_file(knobs):
    assert Source(knobs.Knobs, at='HEAD').tree['level'] == 2 and Source(knobs, at='HEAD').text == SECOND
    assert Source(knobs, at='HEAD^{tree}').text == SECOND
    assert Source(knobs.Knobs, at='HEAD~1').tree.plain() == {'level': 1} and Source(knobs, at='disk').text == THIRD
    assert Source(knobs, at='HEAD').file is Source(knobs.Knobs, at='HEAD').file is not Source(knobs, at='HEAD~1').file
    missing = Source(knobs, at='no-such-revision')
    assert missing.text == '' and len(missing.tree) == 0 and 'failed' in missing.file.error


def test_a_version_is_read_only(knobs):
    head = Source(knobs.Knobs, at='HEAD')
    head.tree['level'] = 9
    head.text = 'class Knobs:\n    level = 9\n'
    head.file.text = 'x = 1\n'
    assert head.file.splice(0, 0, 'x') is None and head.file.put('y') is None
    assert head.tree['level'] == 2 and head.file.text == SECOND and head.file.head == 1 and not head.file.grown.pending
    flush()
    assert open(knobs.__file__).read() == THIRD


def test_what_has_no_version(tmp_path, knobs):
    with pytest.raises(ValueError, match='not kept yet'):
        Source(knobs, at='running')
    loose = tmp_path.parent / f'loose_{os.getpid()}.py'
    loose.write_text('A = 1\n')
    try:
        assert root_of(str(loose)) is None
        for at in ('launch', 'HEAD'):
            with pytest.raises(LookupError, match='in no git repository'):
                Source(loose, at=at)
    finally:
        loose.unlink()


def test_history_entries_are_read_only_sources_with_commit_metadata(knobs, tmp_path):
    run(tmp_path, 'branch', 'topic/old', 'HEAD~1')
    run(tmp_path, 'tag', 'original', 'HEAD~1')
    source = Source(knobs.Knobs)
    recent, first = source.history
    author = subprocess.check_output([GIT, '-C', str(tmp_path), 'show', '-s', '--format=%an'], text=True, close_fds=False)
    assert recent.commit.author == author.strip() and recent.commit.message == 'knobs'
    assert recent.commit.date.tzinfo is not None
    assert recent.commit.parents == (first.commit.id,) and first.commit.parents == ()
    assert recent.commit.id == source.committed.commit.id == Source(knobs, at='HEAD').commit.id
    assert first.commit.id == source.tags['original'].commit.id
    assert [item['level'] for item in source.history[::-1]] == [1, 2]
    assert source.history[0] is recent and source.history[-1] is first
    first['level'] = 99
    assert first['level'] == 1 and first.file.fixed and first.file.text == FIRST
    assert source.commit is None and source.launch.file.text == THIRD
    assert source.worktrees[tmp_path.name].file is source.file
    other = source.branches['topic/old']
    assert other['level'] == 1 and [item.commit.id for item in other.history] == [first.commit.id]
    assert [item.commit.id for item in first.history] == [first.commit.id]
    run(tmp_path, 'branch', 'new-topic')
    source.history.refresh()
    assert source.branches['new-topic']['level'] == 2


METHOD = """class Knobs:
    @staticmethod
    def level():
        return 1

class Other:
    def level(self):
        return 10
"""


@pytest.mark.parametrize('knobs', [(METHOD, METHOD.replace('10', '20'),
                                    METHOD.replace('return 1\n', 'return 3\n'),
                                    METHOD.replace('return 1\n', 'return 3\n').replace('@staticmethod', '@classmethod'))],
                         indirect=True)
def test_symbol_history_ignores_a_sibling_with_the_same_name(knobs):
    module = Source(knobs)
    assert len(module.history) == 4
    method = Source(knobs.Knobs.level)
    assert [item.commit.id for item in method.history] == [module.history[i].commit.id for i in (0, 1, 3)]
    assert 'return 3' in method.history[0].text and 'return 1' in method.history[-1].text
    assert len(Source(knobs.Other.level).history) == 3
    assert len(Source(knobs.Knobs).history) == 3


def test_history_without_commits_or_a_repository(tmp_path):
    path = tmp_path / 'empty.py'
    path.write_text('')
    loose = Source(path)
    assert not loose.history and not loose.branches and loose.committed is None
    repo = tmp_path / 'unborn'
    repo.mkdir()
    run(repo, 'init', '-q')
    empty = Source(repo / 'not tracked.py')
    assert not empty.history and not empty.tags and empty.committed is None
    assert not empty.history.error


def test_history_in_a_cached_view_wakes_on_completion_and_stays_idle(knobs, monkeypatch):
    from concurrent.futures import Future

    from editor_host import Host

    from meltygui import gui
    from meltygui.core.runtime.background import Background

    pending, shown = [], []

    def submit(function, *args):
        job = Future()
        pending.append((job, function, args))
        return job

    @gui
    def latest():
        history = Source(knobs.Knobs).history
        shown.append(history[0].commit.message if history else None)

    monkeypatch.setattr(Background, 'submit_io', submit)
    host = Host(latest, width=320., height=200.)
    try:
        assert shown == [None]
        job, read, args = pending.pop()
        job.set_result(read(*args))
        host.frame()
        host.frame()
        assert shown == [None, 'knobs'] and not pending
    finally:
        host.close()
