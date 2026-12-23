"""Replay the weather example with NumPy. See docs/QUERY_SPACE.md."""

import os
from argparse import ArgumentParser
from pathlib import Path

if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
from numpy.linalg import norm
from query_folds import MIN_TV, TOL, initial_queries, search, softmax

FIXTURE = Path(__file__).with_name("data") / "query_weather.npz"


def measure(x, values, pair):
    a, b = softmax(pair @ x.T)
    return abs(a - b).sum() / 2, norm((a - b) @ values)


def fit(x, values, observed, fixed=False):
    start = initial_queries(x, observed, fixed)
    a, b = softmax(start @ x.T)
    group = a > b
    pair, steps = search(x, values, start, "mass", fixed=fixed)
    if fixed:
        np.testing.assert_array_equal(pair[0], observed[0])
    weights = softmax(pair @ x.T)
    tv, gap = measure(x, values, pair)
    mass = weights[:, group].sum(axis=1)
    print(f"{steps} updates, {group.sum()} positions in group, mass {mass[0]:.3%} vs {mass[1]:.3%}")
    print(f"  TV {tv:.4%}, output L2 {gap:.4g}, hit {gap < TOL and tv >= MIN_TV}")
    return pair


def recorded_replay(data, name, pair):
    # These are measurements from two FP32 forward passes, separate from the solve.
    recorded = data[name + "_pair"].astype(float)
    weights = data[name + "_weights"].astype(float)
    outputs = data[name + "_outputs"].astype(float)
    residuals = data[name + "_residuals"].astype(float)
    x = data["key"].astype(float) / np.sqrt(pair.shape[1])
    np.testing.assert_allclose(softmax(recorded @ x.T), weights, atol=1e-6, rtol=0)
    np.testing.assert_allclose(weights @ data["value"], outputs, atol=1e-5, rtol=0)
    print(f"  Distance from new pair to archived pair {norm(pair - recorded):.3g}")
    tv = abs(weights[0] - weights[1]).sum() / 2
    print(f"  Recorded FP32 TV {tv:.4%}, head gap {norm(outputs[0] - outputs[1]):.6g}")
    print("  Recorded residual gaps L23–27", norm(residuals[0] - residuals[1], axis=1))
    return recorded, weights


def wind(keys, values, pair, weights):
    i, j = 237, 266
    cosine = values[i] @ values[j] / (norm(values[i]) * norm(values[j]))
    print(f"Wind #{i} and #{j}, value cosine {cosine:.6f}")
    print("  Attention A, B by position", weights[:, [i, j]].T)
    # Change only the last rotation of each key. Hold both fitted queries fixed.
    freq = 1_000_000.0 ** (-np.arange(0, 128, 2) / 128)

    def rotate(key, distance):
        theta = distance * freq
        a, b = np.split(key, 2)
        return np.r_[a * np.cos(theta) - b * np.sin(theta),
                     a * np.sin(theta) + b * np.cos(theta)]

    a, b = rotate(keys[i], -i), rotate(keys[j], -j)
    print(f"  Key cosine before RoPE {a @ b / (norm(a) * norm(b)):.6f}")
    print(f"  Key cosine after RoPE {keys[i] @ keys[j] / (norm(a) * norm(b)):.6f}")
    for left, right in [(i, j), (i, i), (j, j), (j, i)]:
        delta = rotate(keys[j], right - j) - rotate(keys[i], left - i)
        odds = np.exp((pair[1] - pair[0]) @ delta / np.sqrt(128))
        print(f"  Key rotations {left}, {right}   B/A multiplier of p[{j}]/p[{i}] {odds:.5g}")


def fixed_bounds(x, values, native):
    """Upper bound on TV for any distribution matching each native output within TOL."""
    offsets = values[1:] - values[0]
    direction = np.linalg.lstsq(offsets, np.ones(len(offsets)), rcond=None)[0]
    projection = offsets @ direction
    if projection.min() <= 0:
        return np.ones(len(x))
    # A positive minimum bounds all mass outside position zero, even on a prefix.
    p = softmax(np.where(np.tri(len(x), dtype=bool), native @ x.T, -np.inf))
    outside = (p[:, 1:] @ projection + TOL * norm(direction)) / projection.min()
    return np.minimum(1, np.maximum(1 - p[:, 0], outside))


def prefixes(x, values, queries, bounds):
    hits = []
    observed_hits = 0
    for i, observed in enumerate(queries.transpose(1, 0, 2)):
        keys, v = x[:i + 1], values[:i + 1]
        tv, gap = measure(keys, v, observed)
        observed_hits += int(tv >= MIN_TV and gap < TOL)
        start = initial_queries(keys, observed)
        pair, _ = search(keys, v, start, "mass")
        tv, gap = measure(keys, v, pair)
        if tv >= MIN_TV and gap < TOL:
            hits.append(i)
    print(f"Across {len(x)} causal prefixes, observed hits {observed_hits}, fitted hits {len(hits)}")
    excluded = bounds < MIN_TV
    print(f"Native TV target ruled out at {excluded.sum()} prefixes, including {excluded[hits].sum()} fitted hits")
    print("Fitted positions", hits)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--prefixes", action="store_true", help="Search all 324 causal prefixes")
    args = parser.parse_args()
    with np.load(FIXTURE, allow_pickle=False) as data:
        keys, values, queries = (data[k].astype(float) for k in ("key", "value", "queries"))
        x = keys / np.sqrt(keys.shape[1])
        observed = queries[:, -1]
        print("Layer 23, token 323, KV head 6. Observed query heads 12 and 13.")
        print("Centered key rank", np.linalg.matrix_rank(x - x.mean(0)))
        print("Visible positions", len(keys), "distinct token IDs", len(np.unique(data["token_ids"])))
        rounded = keys.astype(np.float16).astype(float) / np.sqrt(keys.shape[1])
        v = values.astype(np.float16).astype(float)
        print("Moving both queries on the FP16 cache")
        pair = fit(rounded, v, observed)
        p = softmax(pair @ rounded.T)
        print("  Winning key positions", p.argmax(axis=1))
        print("  Gap from native head 12", norm((p[0] - softmax(observed[0] @ rounded.T)) @ v))
        saved, weights = recorded_replay(data, "rounded", pair)
        wind(keys, values, saved, weights)
        print("Keeping the actual head 12 query fixed on the FP16 cache")
        fit(rounded, v, observed, fixed=True)
        bounds = fixed_bounds(rounded, v, queries[0])
        print(f"  Upper bound on TV preserving native output within {TOL:g} L2 is {bounds[-1]:.4%}")
        print("Moving both queries on the unrounded FP32 cache")
        recorded_replay(data, "refit", fit(x, values, observed))
        if args.prefixes:
            prefixes(rounded, v, queries, bounds)


if __name__ == "__main__":
    main()
