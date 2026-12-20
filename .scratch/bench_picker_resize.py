"""Frame time of draw_run_picker while its width changes every frame (a divider drag), 100 runs x 400 steps.

    .venv/bin/python .scratch/bench_picker_resize.py
"""
import cProfile
import math
import pstats
import random
import sys
import time

sys.path.insert(0, 'tests')
from editor_host import Host
from meltygui.rust import draw_run_picker

rng = random.Random(1)
RUNS = {f'run{i:03d}/lr3e-4/seed{i % 6}': tuple(.5 + 2 * math.exp(-.02 * t) + rng.gauss(0, .03) for t in range(400))
        for i in range(100)}
chosen = list(RUNS)[:8]
host = Host(draw_run_picker, input_value=chosen, options=RUNS, name='picker', left=0.0, top=0.0, width=300.0, height=640.0)
for i in range(5):
    host.frame()
times = []
profile = cProfile.Profile() if '--profile' in sys.argv else None
for i in range(60):
    start = time.perf_counter()
    if profile:
        profile.enable()
    host.frame(width=300.0 + (i % 30) * 4)
    if profile:
        profile.disable()
    times.append((time.perf_counter() - start) * 1e3)
times.sort()
print(f'resize frame: median {times[len(times) // 2]:.2f} ms, max {times[-1]:.2f} ms')
if profile:
    pstats.Stats(profile).sort_stats('cumulative').print_stats(14)
host.close()
