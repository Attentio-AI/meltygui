"""draw_files through the native input and cache paths, and its listing on a private copy of the sample."""
import os
import shutil
import threading

import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.view.common.context_menu_view import draw_context_menu
from meltygui.view.common.value_view import row

import files_pane.files_view as files_view
from files_pane import draw_files
import files_pane.tree as tree
from files_pane.tree import listing, marks, search

SAMPLE = os.path.join(os.path.dirname(__file__), '..', '..', 'examples', 'coding_workspace_sample')
LEFT = TOP = 10.


@pytest.fixture
def project(tmp_path):
    root = tmp_path / 'project'
    shutil.copytree(SAMPLE, root)
    (root / '.git').mkdir()
    (root / '.git' / 'HEAD').write_text('ref')
    (root / '.venv' / 'lib').mkdir(parents=True)
    (root / 'tempo' / '__pycache__').mkdir(exist_ok=True)
    (root / 'empty').mkdir()
    return str(root)


@pytest.fixture
def show():
    hosts = []

    def open_pane(root, **arguments):
        if root and os.path.isdir(root):
            assert listing(root).settled.wait(5)
        host = Host(draw_files, left=LEFT, top=TOP, root=root, return_extras=True, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_pane
    for host in hosts:
        host.close()


class Waker:
    """A reader that is told when the listing changes."""

    def __init__(self, tree):
        self.event = threading.Event()
        tree.read(self, 0)

    def wake(self, node):
        self.event.set()


def at(index):
    line = row()
    return LEFT + 60., TOP + line + 4. + index * line + line * .5


def press(host, point):
    result = host.frame(point, True)            # a press opens; the release changes nothing
    assert host.frame(point, False)[0] is False
    return result


def names(host):
    return [rel for rel, _, _ in host.result[2].pane.listed]


def test_listing_skips_tooling_and_sorts_folders_first(project):
    tree = listing(project)
    assert tree.settled.wait(5)
    assert tree.dirs[''] == (('empty', 'tempo', 'tests'), ('README.md',))
    assert '__pycache__' not in tree.dirs['tempo'][0]
    assert not any(part in rel for rel in tree.files for part in ('.git', '.venv', '.pyc'))


def test_listing_follows_the_folder(project):
    tree = listing(project)
    assert tree.settled.wait(5)
    waker = Waker(tree)
    os.makedirs(os.path.join(project, 'tempo', 'meter'))
    with open(os.path.join(project, 'tempo', 'meter', 'bar.py'), 'w'):
        pass
    while 'tempo/meter/bar.py' not in tree.files:
        assert waker.event.wait(5)
        waker.event.clear()
    shutil.rmtree(os.path.join(project, 'tempo'))
    while 'tempo' in tree.dirs:
        assert waker.event.wait(5)
        waker.event.clear()
    assert not any(rel.startswith('tempo') for rel in tree.files)
    tree.leave(waker, 0)


def test_search_ranks_names_first():
    files = ('tests/test_beats.py', 'tempo/beats.py', 'docs/about/beat_tables.md', 'b/e/a/t.py')
    assert search(files, 'beat') == (['tempo/beats.py', 'docs/about/beat_tables.md', 'tests/test_beats.py',
                                      'b/e/a/t.py'], 4)
    assert search(files, 'zz') == ([], 0) and search(files, '  ') == ([], 0)
    assert search(files, 'beat', current=lambda: False) is None
    assert marks('tempo/beats.py', 'bt') == [6, 9]
    assert marks('b/e/a/t.py', 'beat') == [0, 2, 4, 6]


def test_search_reads_in_chunks_and_ranks_the_best(monkeypatch):
    monkeypatch.setattr(tree, 'CHUNK', 3)
    monkeypatch.setattr(tree, 'LIMIT', 2)
    files = tuple(f'd{i}/song{i}.py' for i in range(10)) + ('song.py',)
    assert search(files, 'song') == (['song.py', 'd0/song0.py'], 11)


def test_click_opens_files_and_folders(show, project):
    host = show(project, input_value=None)
    assert host.result[:2] == (False, None)
    assert names(host) == ['empty', 'tempo', 'tests', 'README.md']
    assert press(host, at(3))[:2] == (True, os.path.join(project, 'README.md'))
    press(host, at(1))
    assert names(host)[1:5] == ['tempo', 'tempo/__init__.py', 'tempo/beats.py', 'tempo/song.py']
    assert press(host, at(3))[:2] == (True, os.path.join(project, 'tempo', 'beats.py'))
    press(host, at(1))
    assert 'tempo/beats.py' not in names(host)


def test_type_a_few_letters_and_enter(show, project):
    host = show(project, input_value=None)
    press(host, (LEFT + 60., TOP + 5.))             # the header takes the keyboard
    host.frame(text='beat')
    state = host.result[2]
    assert state.query == 'beat' and names(host) == ['tempo/beats.py', 'tests/test_beats.py']
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    changed, path, state = host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert changed and path == os.path.join(project, 'tests', 'test_beats.py')
    # The filter is left and the file is shown in the tree.
    assert state.query == '' and state.cursor == 'tests/test_beats.py' and 'tests' in state.folds[project]
    host.frame(text='zzz')
    assert names(host) == [] and host.frame(keys=[(glfw.KEY_ENTER, 0)])[:2] == (False, path)
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)] * 2)
    assert host.result[2].query == 'z'
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    assert host.result[2].query == ''


def test_arrows_walk_the_tree(show, project):
    host = show(project, input_value=None)
    press(host, at(1))                              # opens tempo, and the press takes the keyboard
    press(host, at(1))                              # closes it again
    keys = lambda *pressed: host.frame(keys=[(key, 0) for key in pressed])
    keys(glfw.KEY_RIGHT)
    assert 'tempo' in host.result[2].folds[project]
    keys(glfw.KEY_RIGHT, glfw.KEY_DOWN)
    assert host.result[2].cursor == 'tempo/beats.py'
    assert keys(glfw.KEY_ENTER)[:2] == (True, os.path.join(project, 'tempo', 'beats.py'))
    keys(glfw.KEY_LEFT)
    assert host.result[2].cursor == 'tempo'
    keys(glfw.KEY_LEFT)
    assert 'tempo' not in host.result[2].folds[project]
    keys(glfw.KEY_END)
    assert host.result[2].cursor == 'README.md'


def test_selection_is_revealed_and_open_files_marked(show, project):
    beats = os.path.join(project, 'tempo', 'beats.py')
    host = show(project, input_value=beats, opened=(beats, '/elsewhere/x.py'))
    state = host.result[2]
    assert 'tempo' in state.folds[project] and state.cursor == 'tempo/beats.py'
    assert state.pane.lit == {'tempo/beats.py'} and state.pane.holds == {'tempo'}


@pytest.mark.parametrize('case', ['empty', 'missing', 'none'])
def test_empty_missing_and_no_root(show, project, case):
    root = {'empty': os.path.join(project, 'empty'), 'missing': os.path.join(project, 'gone'), 'none': None}[case]
    host = show(root, input_value=None)
    assert host.result[:2] == (False, None) and names(host) == []
    press(host, at(0))
    host.frame(text='a', keys=[(glfw.KEY_ENTER, 0), (glfw.KEY_DOWN, 0)])
    assert host.result[:2] == (False, None)


@pytest.mark.parametrize('size', [(40., 12.), (12., 400.), (400., 40.)])
def test_tiny_sizes_draw_and_take_input(show, project, size):
    width, height = size
    host = show(project, input_value=None, width=width, height=height)
    host.frame((LEFT + width / 2, TOP + height - 1.), True)
    host.frame((LEFT + width / 2, TOP + height - 1.), False, wheel=-3.)
    host.frame(keys=[(glfw.KEY_DOWN, 0), (glfw.KEY_PAGE_DOWN, 0)])
    assert host.result[2].offset >= 0.


def test_large_listing_searches_on_the_worker(show, project, monkeypatch):
    monkeypatch.setattr(files_view, 'INLINE', 0)
    host = show(project, input_value=None)
    press(host, (LEFT + 60., TOP + 5.))
    host.frame(text='song')
    pane = host.result[2].pane
    _worker = files_view._worker
    _worker.submit(lambda: None).result(5)          # the search ahead of it is done
    host.frame()
    assert names(host) == ['tempo/song.py'] and pane.searched[1] == 'song'


def test_open_files_lead_the_filter(show, project):
    host = show(project, input_value=None, opened=(os.path.join(project, 'tests', 'test_beats.py'),))
    press(host, (LEFT + 60., TOP + 5.))
    host.frame(text='beat')
    assert names(host) == ['tests/test_beats.py', 'tempo/beats.py']


def test_a_right_click_copies_the_path_of_its_row(show, project, monkeypatch):
    copied = []
    monkeypatch.setattr(files_view.imgui, 'set_clipboard_text', copied.append)
    host = show(project, input_value=None)
    point = at(3)
    host.frame(point)
    host.io.mouse_down[1] = True
    host.frame(point)
    host.io.mouse_down[1] = False
    host.frame(point)
    host.frame(point)
    body = draw_context_menu.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    x, y = host.cache.position(node)
    host.click(x + 10., y + row() * 1.5)          # the second option
    host.frame()
    assert copied == ['README.md']


def test_nothing_runs_when_idle(show, project):
    host = show(project, input_value=None)
    press(host, at(1))
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    for _ in range(3):
        host.frame()
    assert executor.runs == before
