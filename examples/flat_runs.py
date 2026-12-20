"""A hundred made-up training runs for the flat demos: name -> loss per step.

`STEPS` and `make` are the levers.
"""
import numpy as np

STEPS = 3000                    # steps per run


def make(name, lr, wd, batch, seed):
    """A loss curve with noise, the odd spike, and a divergence for the largest rates."""
    rng = np.random.default_rng(abs(hash((lr, wd, batch, seed))) % 2 ** 32)
    t = np.arange(STEPS)
    floor = 0.25 + 40 * wd ** 2 + 0.02 * seed + abs(np.log10(lr) + 3.3) * 0.15
    loss = floor + 2.2 * np.exp(-t * lr * batch / 40) + rng.normal(0, 0.012 * 256 / batch, STEPS)
    for at in rng.choice(STEPS, size=int(lr * 2000), replace=False):
        loss[at:at + 40] += rng.uniform(0.2, 1.2) * np.exp(-np.arange(min(40, STEPS - at)) / 6)
    if lr >= 3e-3 and seed % 2:
        start = int(rng.integers(STEPS // 3, STEPS))
        loss[start:] += np.expm1((t[start:] - start) / 300)
    return tuple(loss.tolist())


def runs():
    found = {}
    for lr in (1e-4, 3e-4, 1e-3, 3e-3):
        for wd in (0.0, 0.01, 0.1):
            for batch in (64, 256):
                for seed in range(5):
                    if len(found) < 100:
                        name = f"lr{lr:.0e}_wd{wd:g}_bs{batch}_seed{seed}".replace('e-0', 'e-')
                        found[name] = make(name, lr, wd, batch, seed)
    return found


RUNS = runs()
