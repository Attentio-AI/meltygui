"""The runs both trace demos explore: five noisy decaying losses with a spike each.

Change STEPS for longer runs, the table in RUNS for others.
"""
import math
import random

STEPS = 20000                    # length of every run


def run(seed, rate, floor):
    """A noisy decaying loss, with a spike, as a tuple of floats."""
    noise = random.Random(seed)
    spike = noise.randrange(STEPS // 4, STEPS)
    return tuple(floor + 2.5 * math.exp(-rate * i / STEPS) + .04 * noise.gauss(0., 1.)
                 + (.6 * math.exp(-abs(i - spike) / 40.)) for i in range(STEPS))


RUNS = {f'lr={lr:g}': run(i, rate, floor) for i, (lr, rate, floor) in
        enumerate(((1e-4, 3., .45), (3e-4, 6., .32), (1e-3, 9., .30), (3e-3, 12., .41), (1e-2, 15., .62)))}
