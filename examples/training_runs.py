"""Four synthetic training runs with one event each: a spike, a restart, a divergence, a plateau.

    from training_runs import NAMES, RUNS, STEPS
"""
import numpy as np

STEPS = 20000


def fake_runs():
    """name -> loss per step: four runs with an event each, for the brush to find."""
    rng = np.random.default_rng(3)
    t = np.arange(STEPS)
    base = 2.5 * np.exp(-t / 3000.0) + 0.4
    noise = lambda size: rng.normal(0.0, size, STEPS)
    spike = base + noise(0.02)
    spike[7310:7340] += np.linspace(1.6, 0.0, 30)
    restart = np.where(t < 12000, base, 2.5 * np.exp(-(t - 12000) / 1500.0) + 0.35) + noise(0.02)
    diverge = base + noise(0.03)
    diverge[16500:] += np.exp((t[16500:] - 16500) / 600.0) * 0.01
    diverge[18200:] = np.nan
    plateau = np.maximum(base, 1.1) + noise(0.01)
    plateau[15000:] = base[15000:] * 0.8 + noise(0.01)[15000:]
    found = {'spike': spike, 'restart': restart, 'diverge': diverge, 'plateau': plateau}
    return {name: tuple(values.tolist()) for name, values in found.items()}


RUNS = fake_runs()
NAMES = tuple(RUNS)
