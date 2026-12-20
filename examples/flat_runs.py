"""Synthetic training runs for the flat demos: {name: tuple of floats}, one loss per step.

    from flat_runs import make
    runs = make()               # 100 runs of 3000 steps; a quarter spike once, some lr 3e-3 runs diverge

Levers: `RUNS`, `STEPS` and the `seed` of `make`.
"""
import numpy as np

RUNS = 100
STEPS = 3000


def make(count=RUNS, steps=STEPS, seed=7):
    """{name: tuple of floats}: noisy loss curves with warmup, decay and the odd spike or divergence."""
    rng = np.random.default_rng(seed)
    t = np.arange(steps, dtype=float)
    runs = {}
    for i in range(count):
        lr = (1e-4, 3e-4, 1e-3, 3e-3)[i % 4]
        batch = (64, 256, 1024)[i // 4 % 3]
        name = f'lr{lr:.0e}-bs{batch}-seed{i // 12}'.replace('e-0', 'e-')
        floor = 1.6 + .4 * rng.random() - .1 * np.log10(batch / 64)
        speed = 4e3 * lr * (1 + .3 * rng.standard_normal())
        loss = floor + 3. * np.exp(-speed * t / 10) + .04 * rng.standard_normal(steps)
        if rng.random() < .25:                         # a spike that recovers
            at = int(rng.integers(steps // 5, steps - 100))
            loss[at:] += 1.5 * np.exp(-(t[at:] - at) / 40)
        if lr >= 3e-3 and rng.random() < .5:           # a run that diverges and stops reporting
            at = int(rng.integers(steps // 2, steps))
            loss[at:] = np.nan
        runs[name if name not in runs else f'{name}-{i}'] = tuple(loss.tolist())
    return runs
