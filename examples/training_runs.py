"""Made-up training runs for the brush demos: name -> loss per zero-based step, with events in them.

The runs and their events are the levers below.
"""
import numpy as np

STEPS = 50_000


def run(seed, spike=None, drop=None, diverge=None):
    """A loss curve: a decay with noise, a spike at `spike`, a learning rate drop at `drop`,
    nan from `diverge` on."""
    rng = np.random.default_rng(seed)
    t = np.arange(STEPS)
    loss = 2.5 * np.exp(-t / (6000 + 900 * seed)) + 0.4 + 0.03 * rng.standard_normal(STEPS)
    if spike is not None:
        loss[spike:spike + 40] += np.linspace(1.8, 0.0, 40)
    if drop is not None:
        loss[drop:] -= 0.15
    if diverge is not None:
        loss[diverge - 300:diverge] += np.geomspace(0.01, 20.0, 300)
        loss[diverge:] = np.nan
    return tuple(loss.tolist())


RUNS = {
    'baseline': run(0, drop=30_000),
    'warm restart': run(1, spike=12_000, drop=30_000),
    'lr 3e-4': run(2, spike=41_500),
    'no clip': run(3, diverge=37_000),
}


NAMES = list(RUNS)
CHOSEN = {}                     # picked names -> the chosen dict, kept so its identity is stable


def chosen(names):
    key = tuple(names)
    if key not in CHOSEN:
        CHOSEN[key] = {name: RUNS[name] for name in names if name in RUNS}
    return CHOSEN[key]
