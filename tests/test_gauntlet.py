"""Every gauntlet screen draws headless and follows its STATE (tests/gauntlet/gauntlet.py)."""
import copy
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
        assert len(base) >= 400, 'the screen is nearly empty'
        host.frame(app.draw)
        assert np.array_equal(gauntlet.layout(), base), 'the same STATE drew another frame'
        changed = 0
        for key, value in gauntlet.variants(start):
            with gauntlet.moved(app, key, value):
                changed += not np.array_equal(host.settled(app.draw), base)
        assert changed >= 2, 'fewer than two STATE entries change the layout'
        assert np.array_equal(host.settled(app.draw), base), 'the layout did not come back with its STATE'
