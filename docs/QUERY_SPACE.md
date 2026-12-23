# Mapping query space for one attention head

Two fitted queries picked different winning keys in the same Qwen attention
head. One favored **cloud at position 302**, the other **wind at 266**.
They redistributed **32.73%** of the attention, yet their weighted sums of
values differed by only **0.00329** in the FP32 model. The output norm was
about 28.1.

Both queries moved during the search. Their common output on the saved
cache was **26.4** away from the original head's output. For the model's
actual query at this position, the [value vectors bound the possible
shift](#why-keeping-the-original-query-is-harder) to at most **7.56%**
when preserving that output to the search tolerance.

## Run the experiment

From the repository root, use Python 3.12 with NumPy. The first two commands
read a [trace from a synthetic prompt](../examples/data/query_weather.npz).
All three run offline on CPU without model weights.

```sh
python examples/query_space.py
python examples/query_space.py --prefixes
python examples/query_folds.py
```

- [query_space.py](../examples/query_space.py) fits the pair from the two
  observed queries, runs the fixed-query control and independently recomputes
  the weighted sums from recorded probabilities. `--prefixes` repeats the
  search using only the positions visible to each query.
- [query_folds.py](../examples/query_folds.py) contains the solver, a four-key
  example with a known solution and a seeded comparison of search objectives.
  Its default synthetic run also checks a control with values tied to keys.
  It adds a larger sweep if a separate `build/attention_trace.npz` is present.

## Three maps worth separating

For one head and one fixed visible prefix, let `X = all_keys / sqrt(128)`.
Here `X` and `values` each have 324 rows and 128 columns. All query and key
vectors have already undergone normalization and rotary position embedding
(RoPE). The softmax runs over visible positions.

```python
scores = query @ X.T
attention = softmax(scores)
output = attention @ values
```

| What do we keep? | What can we infer about the query? |
| --- | --- |
| A winning key or one target weight | Many queries can select the same key. One query can also give substantial weight to several keys. |
| All 324 probabilities | On this prefix they determine a unique query in exact arithmetic. |
| The 128 coordinates of the weighted sum | Different probability vectors can cancel after multiplication by the values. The experiment searches for pairs realizable by dot-product attention. |

**One weight.** For target position `i`, subtract its score from the row.
A target probability `t` between zero and one gives the equation

```text
logsumexp((X[others] - X[i]) @ query) = log((1 - t) / t)
```

Replacing equality with ≤ gives the convex region where that key gets at
least `t`. A winning key has a different region, the intersection of
`(X[i] - X[j]) @ query >= 0` over all rivals. A key can receive 40% without
winning. Neither region tells us how often the model visits it.

**All weights.** Softmax discards one common score offset. Taking logs and
subtracting their mean removes it exactly. The centered keys have column
rank 128 on this prefix, so the following linear system has at most one
solution for a given strictly positive probability vector.

```text
(X - X.mean(axis=0)) @ query = log(attention) - mean(log(attention))
```

**Weighted sum.** If `delta = attention_A - attention_B`, matching outputs
requires `delta @ values = 0` and `delta.sum() = 0`. The augmented value
matrix with a column of ones has rank 129 here. That leaves 195 possible
directions of cancellation in weight space. Only some can connect two
softmax rows produced by actual queries. We search directly in query space.

## How the solver finds a pair

1. Start from heads 12 and 13 at the last position. Both use KV head 6.
   Let `C` be the centered rows of `X`. Solve
   `(I + C.T @ C) @ seed = observed_query` for each head, then restore
   its original length. This reduces the influence of very large logits.
2. Freeze the group of positions where seed A gives more attention than
   seed B. Here that selects 151 positions. Append the group's indicator as
   a 129th value coordinate. Its weighted sum is the group's attention.
3. Match all 128 output coordinates and target a **20 percentage point**
   difference in group attention. This prevents the trivial solution of
   identical attention. The implementation uses damped, minimum-norm Newton
   steps tangent to the two fixed-length spheres. It caps each update at a
   quarter of that query's length and restores the length after the step.
4. Evaluate output L2 distance and total variation,
   `TV = 0.5 * abs(attention_A - attention_B).sum()`. The benchmark counts a
   hit when L2 is below `1e-9` and TV is at least 10%, with at most 24 updates.
   The group target guides the search. The hit count uses the measured TV.

The derivative of one output with respect to the query is
`values.T @ (attention[:, None] * (X - attention @ X))`. The derivative of
the output difference concatenates the first derivative with the negative
of the second. If the 129 constraints and two length constraints have
independent gradients, the **pair** has 256 − 129 − 2 = 125 local degrees
of freedom at a regular solution. This count neither guarantees a solution
nor applies to a fixed original query.

| Newton updates | TV | Output L2 gap |
| ---: | ---: | ---: |
| 0 | 14.34% | 1.374 |
| 3 | 22.00% | 0.510 |
| 6 | 32.69% | 0.0131 |
| 9 | 32.73% | approximately 2 × 10⁻¹⁴ |

This table uses FP64 arithmetic on FP16-rounded keys and values. Final group
weights are 56.05% and 36.05%. Numerical agreement depends on precision.

## What changes inside the model?

The source is [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3).
All indices start at zero. The prompt ends in “Reading 11. At”. There are
324 visible positions, no padding, 33 token IDs and 324 distinct value rows.

In separate full forward passes, substitute A or B at **layer 23, head 12,
position 323** (`" At"`), after RoPE and before the scaled dot product.
Head 13 supplied a starting direction only. Keep the model parameters,
keys, values and mask fixed at the intervention. Measure the weighted sum
before head concatenation and `o_proj`. Replay later layers normally.

| Measurement | TV | Head output L2 gap |
| --- | ---: | ---: |
| Original fit on rounded cache, FP64 | 32.73% | ≈ 2 × 10⁻¹⁴ |
| Same queries in the FP32 model | 32.73% | 0.003294 |
| Fit again on unrounded keys and values, replay in FP32 | 32.74% | 0.00001021 |

![A and B residuals at token 323 with signed A minus B. The first difference occurs at layer 23.](query-space/residual.png)

A and B show magnitudes. The third panel subtracts signed coordinates
before color mapping and uses its own scale. Green arrows mark the same
layer in each strip of 256 features. In the original replay, earlier tokens
and layers 0–22 match exactly. The layer 23 residual gap is 0.002961 after
both additions. At layer 27 it is 0.003577, about 0.001124% of A's norm
before final RMSNorm. The model here produces embeddings. These measurements
do not evaluate next-token accuracy.

[Inspect the query replacement, keys, values, output projection and MLP](query-space/injection.png).
The yellow outline marks the 128 edited coordinates. The runs first differ in their
keys and values downstream in layer 24.

## Two occurrences of “wind”

At positions 237 and 266, the value cosine is 0.99853. The normalized key
cosine is 0.99916 before RoPE and 0.90681 after it. In the original FP32
replay the probabilities changed as follows.

| Token | A | B |
| --- | ---: | ---: |
| wind #237 | 2.396% | 0.291% |
| wind #266 | 0.884% | 4.460% |

Hold the two queries fixed and change only those keys' last rotary
transform. Measure how switching from A to B multiplies the odds
`p[266] / p[237]`. The softmax denominator cancels in this ratio.

| Rotations assigned to #237 and #266 | Odds multiplier |
| --- | ---: |
| 237, 266 | 41.50 |
| 237, 237 | 1.002 |
| 266, 266 | 1.039 |
| 266, 237 | 0.0251 |

Position explains much of this particular preference reversal. Similar
values help, but exchanging just 2.104 percentage points between these two
positions would change the output by about 0.076 in L2. The full gap is
smaller because other contributions cancel. The solver never selects words
by name.

## Grounding the map in observed queries

Across the 324 weather prefixes, **none of the observed pairs** from
heads 12 and 13 met the hit criterion. The solver found **123 fitted
pairs**, including every position from 230 through 323. An additional replay
injected all 123 positions together. At layer 23, those same 123 residuals
differed. At layer 24 the differences reached all 156 positions from 168
onward through causal attention. [See the exact token mask](query-space/positions.png).

### Why keeping the original query is harder

On the last prefix we fixed the native head 12 query. We started the
second query 15% of the way toward head 13, rescaled to head 12's length.
The solver missed in 24 steps. In fact that start gives A just 6.74% of
the mass on the selected group. Asking A to beat B by 20 percentage
points there is impossible.

There is a stronger check independent of the solver and its choice of
group. The native query assigns 93.26% to the first position. For these
values, we can bound how much attention any candidate can move away from
that position while preserving the output.

1. Subtract the first value from every other value. Call this matrix `D`.
   Solve the least-squares problem `D @ u ≈ 1`. Check the minimum projection
   `m = min(D @ u)` directly. Here it is **0.8920**, strictly positive.
2. For any probability row `r` with output `yr`, the projection
   `(yr - values[0]) @ u` is at least `m * (1 - r[0])`. This follows by
   summing the per-row inequalities with nonnegative weights.
3. If `yr` is within L2 distance `eps` of the native output `y`, then
   `1 - r[0] <= ((y - values[0]) @ u + eps * norm(u)) / m`.
   Both rows share at least `min(p[0], r[0])` of their mass at the first
   position, so their TV is at most `max(1 - p[0], 1 - r[0])`.

On the rounded cache at `eps = 1e-9`, this gives **TV ≤ 7.56%** at
position 323. It rules out a 10% shift even if we allow arbitrary
probabilities. Smaller changes may be possible. The same bound applies to
each prefix by giving future positions zero weight. This is an offline
check using one direction computed from the full bank.

The check rules out a 10% shift for **154 of 324 native head 12 queries**,
including **50 of the 123** positions where moving both queries succeeded.
The remaining positions are inconclusive. Try those first for a search
anchored to a real query.

The next experiment should keep one real query and its prefix fixed,
search several starting directions and compare candidate distances to the
observed query distribution for that head. Separately count pairs that the
model emits without intervention. Report the rate of matches, TV and full
output errors on held-out prompts. A pair of constructed queries alone
cannot establish how frequently the model visits either one.

## Trace provenance

The NumPy archive contains token IDs and text, FP32 keys, values and both
observed query rows at every position. The `rounded_` and `refit_` arrays
contain the injected pair, post-softmax weights, pre-projection head outputs
and post-block residuals for layers 23–27 at the last token. Fitting reads
only the inputs. The reported live measurements come from the recorded
passes. The NumPy script checks them without rerunning the whole model.

The capture used eager attention in evaluation mode on an H100 NVL with
PyTorch 2.11.0 and Transformers 5.14.1. Tokenize the following string
without special tokens, then take the first 324 IDs.

```python
prompt = " ".join(
    f"Reading {i}. At dawn the wind came from the {direction} and cloud cover "
    f"reached {i * 7 % 100} percent. The high was {13 + i % 7} degrees."
    for i, direction in enumerate(["north", "west", "east", "south"] * 6)
)
```
