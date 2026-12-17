import os
import time
from pathlib import Path

from meltygui import text_index as index


def test_discovery_prunes_generated_dependency_copies_at_any_depth(tmp_path):
    sources = ['app.py', 'platforms/ios/launcher.py', 'src/build_tools.py']
    generated = ['build/lib/copied.py', 'dist/package/copied.py',
                 'platforms/ios/build/dependencies/python/lib/copied.py',
                 '.venv/lib/dependency.py']
    for relative in sources + generated:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('def symbol(): pass\n')
    assert index._walk_rel_files(str(tmp_path)) == sorted(sources)


def test_the_roster_tracks_repeated_edits_and_deletion(tmp_path):
    """The project's symbol tables are the Rust roster's (model/roster_model.py; the trigram index and its
    overlay are gone): an edit on disk, noted, replaces the file's table; every later edit does too and moves
    the generation, an unchanged text does not; a file the project no longer lists leaves the tables."""
    from meltygui.model.roster_model import Roster
    folder = Path(os.path.realpath(tmp_path))
    path, other = folder / 'sample.py', folder / 'other.py'
    path.write_text('def first(): pass\n')
    other.write_text('def kept(): pass\n')
    roster = Roster(folder, paths=[str(path), str(other)], roots=[str(folder)])
    named = lambda name: [row[:3] for row in roster.named(name)]
    try:
        roster.settle()
        assert named('first') == [(str(path), 'first', 'def')]
        path.write_text('def from_disk(): pass\n')
        roster.changed(str(path))
        deadline = time.monotonic() + 5
        while not roster.named('from_disk') and time.monotonic() < deadline:
            time.sleep(.01)
        assert named('from_disk') == [(str(path), 'from_disk', 'def')] and named('first') == []
        first = roster.generation(str(path))
        roster.push(str(path), 'def second_name(): pass\n', 1)
        roster.settle()
        second = roster.generation(str(path))
        assert named('second_name') == [(str(path), 'second_name', 'def')] and named('from_disk') == [] and second > first
        roster.push(str(path), 'def second_name(): pass\n', 2)
        roster.settle()
        assert roster.generation(str(path)) == second, 'the same text tells nobody'
        roster.push(str(path), 'def third(): pass\n', 3)
        roster.settle()
        assert named('third') == [(str(path), 'third', 'def')] and named('second_name') == [] and roster.generation(str(path)) > second
        path.unlink()
        roster.files([str(other)], [str(folder)])
        roster.settle()
        assert named('third') == [] and named('kept') == [(str(other), 'kept', 'def')] and roster.native.counts()[0] == 1
    finally:
        roster.close()
