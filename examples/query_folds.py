"""Find two queries that disagree on attention but agree on every output coordinate.

Run .venv/bin/python examples/query_folds.py [trace.npz] on CPU. The optional
fixture supplies projected queries, keys and values, never search labels. Throughout,
x denotes K / sqrt(d). We search the softmax head before the output projection.
"""

import os
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from time import perf_counter

if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
from numpy.linalg import norm, solve

TRACE = Path(__file__).resolve().parents[1] / "build" / "attention_trace.npz"
STEPS = 24
TOL = 1e-9
MIN_TV = 0.10
TARGET = 0.20
EDIT = 0.10


def softmax(scores):
    p = np.exp(scores - scores.max(axis=-1, keepdims=True))
    return p / p.sum(axis=-1, keepdims=True)


def radii(q):
    return norm(q, axis=-1, keepdims=True)


def initial_queries(x, pair, fixed=False):
    """Flatten extreme scores, or start near the observed query for the fixed control."""
    if fixed:
        near = pair.copy()
        near[1] = pair[0] + .15 * (pair[1] - pair[0])
        near[1] *= norm(pair[0]) / norm(near[1])
        return near

    centered = x - x.mean(0)
    start = solve(np.eye(x.shape[1]) + centered.T @ centered, pair.T).T
    return start * (radii(pair) / radii(start))


def search(x, v, start, method, fixed=False):
    """Minimum-norm damped Newton updates, tangent to two fixed-radius spheres."""
    q = start.copy()
    r = radii(q)
    active = slice(1 if fixed else 0, None)
    free, radius = q[active], r[active]
    cosine = start[0] @ start[1] / r.prod()
    if method == "mass":
        # The mass difference on this fixed key subset is a lower bound on TV.
        a, b = softmax(start @ x.T)
        v = np.column_stack((v, a > b))

    for step in range(STEPS):
        p = softmax(q @ x.T)
        y = p @ v
        residual = y[0] - y[1]
        if method == "mass":
            residual[-1] -= TARGET
        elif method == "angle":
            residual = np.append(residual, q[0] @ q[1] / r.prod() - cosine)
        if norm(residual) < TOL / 100:
            return q, step

        # dy/dq is the attention-weighted cross covariance of v and x.
        w = p[active]
        jac = (v.T * w[:, None, :]) @ x - y[active, :, None] * (w @ x)[:, None, :]
        jac[-1] *= -1
        if method == "angle":
            jac = np.concatenate((jac, q[::-1][active, None, :] / r.prod()), axis=1)
        u = free / radius
        jac -= (jac @ u[:, :, None]) * u[:, None, :]
        gram = (jac @ jac.swapaxes(1, 2)).sum(0)
        gram.flat[::len(gram) + 1] += 1e-11 * max(gram.trace() / len(gram), 1e-16)
        change = -(solve(gram, residual) @ jac)
        # Cap each step at a quarter radius before returning to the sphere.
        free += change / max(1, 4 * np.max(radii(change) / radius))
        free *= radius / radii(free)
    return q, STEPS


def locate_fold(x, v, q):
    """Post-search diagnostic on a chord in ambient query space."""
    def jacobian(t):
        p = softmax((q[0] + t * (q[1] - q[0])) @ x.T)
        return (v.T * p) @ (x - p @ x), p

    def sign(t):
        return np.linalg.slogdet(jacobian(t)[0])[0]

    # Bisect the first determinant sign change. Same signs can hide even crossings.
    lo = 0.
    orientation = sign(lo)
    for hi in np.linspace(0, 1, 9)[1:]:
        if orientation * sign(hi) <= 0:
            break
        lo = hi
    else:
        return None
    for _ in range(38):
        mid = (lo + hi) / 2
        if orientation * sign(mid) > 0:
            lo = mid
        else:
            hi = mid

    jac, p = jacobian(mid)
    left, s, right = np.linalg.svd(jac)
    # One null direction and nonzero normal curvature along it indicate a fold.
    bend = (p * ((x - p @ x) @ right[-1]) ** 2) @ (v - p @ v)
    isolated = s[-1] < 1e-6 * s[-2] and s[-2] > 1e-9 * s[0]
    if isolated and abs(left[:, -1] @ bend) > 1e-6 * norm(bend):
        return mid
    return None


def intervene(x, v, q, p, y, entry=None):
    """Increase one raw K entry for both queries and rerun the entire head."""
    if entry is None:
        i = abs(p[0] - p[1]).argmax()
        a, b = q
        j = np.where(a * b < 0, np.minimum(abs(a), abs(b)), 0).argmax()
        c = abs(v[i] - y[0]).argmax()
    else:
        i, j, c = entry
    edited = x.copy()
    edited[i, j] += EDIT / np.sqrt(x.shape[1])
    delta = softmax(q @ edited.T) @ v - y
    # Independent finite-edit identity, valid even for a large logit change.
    t = p[:, i] * np.expm1(q[:, j] * EDIT / np.sqrt(x.shape[1]))
    expected = (t / (1 + t))[:, None] * (v[i] - y)
    np.testing.assert_allclose(delta, expected, rtol=1e-8, atol=1e-12)
    return i, j, c, delta[:, c]


def reference():
    x = np.array([[1., -1.], [1., 1.], [-1., -1.], [-1., 1.]])
    v = np.array([[-1, -1], [3, 1], [-3, 1], [1, -1]])
    a = np.array([np.log(3), 0.5 * np.log(3 / 7)])
    q = np.stack((a, -a))
    p = softmax(q @ x.T)
    y = p @ v
    np.testing.assert_allclose(p[:, 0], [.63, .03], atol=1e-14)
    np.testing.assert_allclose(y, [[0, -.32], [0, -.32]], atol=1e-14)
    fold = locate_fold(x, v, q)
    assert fold is not None and abs(fold - .5) < 1e-9, "expected a fold at q=0"
    *_, delta = intervene(x, v, q, p, y, (0, 0, 0))
    assert delta[0] < 0 < delta[1], "reference edit should reverse direction"
    print(f"Reference  p[0]={p[:, 0]}  both y=(0,-0.32)  fold at q=0  "
          f"K[0,0]+={EDIT}  dy[0]={delta}")


def compare(rows, group, x, v, observed, start, methods, *, fixed=False, label="", folds=True):
    for method in methods:
        q, steps = search(x, v, start, method, fixed)
        np.testing.assert_allclose(radii(q), radii(start), rtol=1e-12)
        if fixed:
            assert np.array_equal(q[0], observed[0]), "the observed query moved"
        p = softmax(q @ x.T)
        y = p @ v
        gap = norm(y[0] - y[1])
        tv = abs(p[0] - p[1]).sum() / 2
        hit = gap < TOL and tv >= MIN_TV
        opposite = preset = False
        cosine = replay = np.nan
        fold = None
        bucket = rows[group, method]
        if hit:
            *_, direct = intervene(x, v, q, p, y, (0, 0, 0))
            preset = direct.min() < -TOL and direct.max() > TOL
            i, j, c, delta = intervene(x, v, q, p, y)
            opposite = delta.min() < -TOL and delta.max() > TOL
            if folds:
                fold = locate_fold(x, v, q)
            cosine = ((q / radii(q)) * (observed / radii(observed))).sum(1).mean()
            ya, yb = softmax(q.astype(np.float32) @ x.T.astype(np.float32)) @ v.astype(np.float32)
            replay = norm(ya - yb)
            if label and method == "mass" and not any(row[1] for row in bucket):
                location = "" if fold is None else f"  fold candidate t={fold:.4f}"
                print(f"{group} example  {label}  gap={gap:.2e}  TV={tv:.3f}{location}\n"
                      f"  p[{i}]={p[:, i]}  K[{i},{j}]+={EDIT}  dy[{c}]={delta}")
        found = (fold is not None) if folds else np.nan
        bucket.append((gap, hit, opposite, preset, found, tv, steps, cosine, replay))


def synthetic(rows):
    seed = 20261223
    print(f"Gaussian heads  44 keys in 12D  seed={seed}  control V=K/sqrt(d)")
    rng = np.random.default_rng(seed)
    for _ in range(64):
        x, v = rng.standard_normal((2, 44, 12))
        x /= np.sqrt(x.shape[1])
        q = rng.standard_normal((2, x.shape[1]))
        q *= np.sqrt(x.shape[1]) / radii(q)
        compare(rows, "Gaussian", x, v, q, q, ("plain", "angle", "mass"))
        # With V=x, (q1-q2) @ (y1-y2) equals the symmetric KL divergence.
        compare(rows, "V=x", x, x, q, q, ("mass",))
    assert not any(row[1] for row in rows["V=x", "mass"]), "tied control found a false match"
    assert any(row[1] and row[2] for row in rows["Gaussian", "mass"]), "no blind witness"


def traces(rows, path):
    with np.load(path) as data:
        keys, values, queries = (data[name] for name in ("keys", "values", "queries"))
        prompts, layers, heads = (data[name] for name in ("prompts", "layers", "kv_heads"))

    # Two actual query heads at each position see the very same causal prefix.
    n, d = keys.shape[-2:]
    print(f"Qwen  {n} keys in {d}D  last position for search  "
          "observed query norms, first query retained only in fixed runs")
    future = np.triu(np.ones((n, n), dtype=bool), 1)
    gaps = []
    for i, j in np.ndindex(keys.shape[:2]):
        x = keys[i, j].astype(float) / np.sqrt(d)
        v = values[i, j].astype(float)
        q = queries[i, j].astype(float)
        scores = q @ x.T
        scores[:, future] = -np.inf
        a, b = softmax(scores)
        separated = abs(a - b).sum(1) / 2 >= MIN_TV
        gaps.extend(norm((a - b)[separated] @ v, axis=1))

        pair = q[:, -1]
        start = initial_queries(x, pair)
        repeated = len(np.unique(v, axis=0)) < n
        group = "repeat V" if repeated else "distinct V"
        label = f"{prompts[i]} L{layers[j]} KV{heads[j]}"
        compare(rows, group, x, v, pair, start, ("plain", "angle", "mass"),
                label=label, folds=not repeated)

        # What if one endpoint must be exactly the first realized query?
        near = initial_queries(x, pair, fixed=True)
        compare(rows, "fixed " + group, x, v, pair, near, ("mass",),
                fixed=True, label=label, folds=not repeated)

    print(f"Observed Qwen pairs  {keys.shape[0] * keys.shape[1] * n} causal prefixes  "
          f"{len(gaps)} with TV >= {MIN_TV}  {np.sum(np.array(gaps) < TOL)} hits  "
          f"min separated gap={min(gaps, default=np.nan):.3g}")


def report(rows):
    print(f"One start, up to {STEPS} Newton updates each. Equal means full L2 < {TOL:g}. "
          f"Hit also requires TV >= {MIN_TV}.")
    print("Plain targets equal outputs. Angle also targets the starting cosine. "
          f"Mass targets a {TARGET} gap on one fixed key subset.")
    print("Opposite changes above tolerance after K[0,0] on y[0] (base) or a "
          "selected entry on a selected coordinate (pick).")
    print("Fold counts hits with a candidate fold along the straight segment. "
          "Skipped for repeated V rows.")
    print("Medians show TV among equal outputs, steps across starts and mean cosine "
          "to the original pair among hits.")
    print("FP32 is worst replay L2 among hits. A dash means no applicable trials.")
    print("case               solve    n  equal  hits  base  pick  fold     TV  steps    cos      FP32")
    for (group, method), batch in rows.items():
        gap, hit, opp, preset, fold, tv, steps, cosine, replay = np.array(batch).T
        equal = gap < TOL
        hits = hit.astype(bool)
        folded = f"{fold.sum():.0f}" if np.isfinite(fold[0]) else "-"
        median_tv = f"{np.median(tv[equal]):.3f}" if equal.any() else "-"
        cos = f"{np.median(cosine[hits]):.3f}" if hits.any() else "-"
        worst = f"{max(replay[hits]):.2e}" if hits.any() else "-"
        print(f"{group:18} {method:6} {len(batch):3} {equal.sum():6} {hits.sum():5} "
              f"{preset.sum():5.0f} {opp.sum():5.0f} {folded:>5} {median_tv:>6} "
              f"{np.median(steps):6.1f} {cos:>6} {worst:>9}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, nargs="?", help="Override build/attention_trace.npz")
    path = parser.parse_args().trace
    if path is not None and not path.is_file():
        parser.error(f"Missing trace file {path}")
    path = path or TRACE

    started = perf_counter()
    reference()
    rows = defaultdict(list)
    synthetic(rows)
    if path.is_file():
        print(f"Trace  {path}")
        traces(rows, path)
    else:
        print("No build/attention_trace.npz found. Running seeded synthetic cases only.")
    report(rows)
    print(f"CPU run {perf_counter() - started:.2f}s. A miss does not establish uniqueness.")


if __name__ == "__main__":
    main()
