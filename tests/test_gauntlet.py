"""Every gauntlet screen draws headless and follows its STATE (tests/gauntlet/gauntlet.py)."""
import copy
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent / 'gauntlet'))
import gauntlet


@pytest.mark.parametrize('name', gauntlet.names())
def test_screen_draws_and_follows_its_state(name):
    app = gauntlet.load(name)
    start = copy.deepcopy(app.STATE)
    with gauntlet.Host(app.SIZE) as host:
        base = host.settled(app.draw)
        assert len(base) >= 160, 'the screen is nearly empty'
        host.frame(app.draw)
        assert np.array_equal(gauntlet.layout(), base), 'the same STATE drew another frame'
        changed = 0
        for key, value in gauntlet.variants(start):
            with gauntlet.moved(app, key, value):
                changed += not np.array_equal(host.settled(app.draw), base)
        assert changed >= 2, 'fewer than two STATE entries change the layout'
        assert gauntlet.alike(host.settled(app.draw), base), 'the layout did not come back with its STATE'


def test_an_author_folder_rebuilt_from_the_repo_passes_its_check(tmp_path):
    import check
    import kit
    dest = kit.new('05_print', tmp_path / 'screen')
    shutil.copy(gauntlet.SCREENS / '05_print.py', dest / 'app.py')
    assert check.check(dest, say=lambda line: None) == []
    assert {'BRIEF.md', 'API.md', 'TASK.md', 'target.json', 'target.png', 'source.png', 'out.png'} <= {p.name for p in dest.iterdir()}


def test_ported_screens_carry_their_origin_and_licence():
    """A port of a real application (tests/gauntlet/PORT.md) names where it came from, keeps the licence text beside
    it, and holds nothing that opens a file or runs a program."""
    import check
    for name in gauntlet.names():
        target = gauntlet.target(name)
        if target['technique'] != 'ported':
            continue
        assert all(target['origin'].get(field) for field in check.ORIGIN), name
        assert target['origin']['license'] in check.PERMISSIVE, name
        assert len((gauntlet.SCREENS / f'{name}.LICENSE.txt').read_text()) > 150, name
        assert not check.unsafe(gauntlet.SCREENS / f'{name}.py'), name


def test_readouts_run_on_a_screen():
    import readout
    app = gauntlet.load('04_text_import')
    with gauntlet.Host(app.SIZE) as host:
        found = readout.recorder(app, host)
    assert found['seeds'] and found['right'] and not found['wrong']
    app = gauntlet.load('19_cupti_activityopenmp_struct')
    with gauntlet.Host(app.SIZE) as host:
        found = readout.finder(app, host)
        assert found['traced cleanly'] and not found['screens with a wrong replay']
        solved = readout.solver(app, host)
        assert solved['traced cleanly'] and not solved['screens with a wrong placement']
        coverage = readout.unknowns(app, host)
        assert coverage['readings'] > coverage['readings unknown']


def test_explicit_solver_places_its_control():
    import readout
    found = readout.measured('solver', 'control', readout.CONTROLS['solver'])
    assert found['placed as predicted'] and not found['screens with a wrong placement']


def test_ordinary_margins_move_hosted_content_and_preserve_state():
    import readout
    for name, source in [('control', readout.CONTROLS['hosted']), ('05_print', None)]:
        result = readout.hosted(name, source)
        assert result.get('hosted') and result.get('settled') and result.get('kept'), result
        if name == 'control':
            assert result['moved by the native rule'], result
