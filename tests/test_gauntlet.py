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
        assert np.array_equal(host.settled(app.draw), base), 'the layout did not come back with its STATE'


def test_an_author_folder_rebuilt_from_the_repo_passes_its_check(tmp_path):
    import check
    import kit
    dest = kit.new('05_print', tmp_path / 'screen')
    shutil.copy(gauntlet.SCREENS / '05_print.py', dest / 'app.py')
    assert check.check(dest, say=lambda line: None) == []
    assert {'BRIEF.md', 'API.md', 'TASK.md', 'target.json', 'target.png', 'source.png', 'out.png'} <= {p.name for p in dest.iterdir()}


def test_readouts_run_on_a_screen():
    import readout
    app = gauntlet.load('04_text_import')
    with gauntlet.Host(app.SIZE) as host:
        found = readout.recorder(app, host)
    assert found['seeds'] and found['right'] and not found['wrong']
    app = gauntlet.load('19_cupti_activityopenmp_struct')
    with gauntlet.Host(app.SIZE) as host:
        assert readout.finder(app, host)
