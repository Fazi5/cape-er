# CAPE-ER reproduction and external validation

## Ryzen 5 5600X and RTX 4070 reproduction

The [reproduction](repro/) ran [the partner script](../scripts/run_repro_partner.sh) at commit 4b374a3. R0 reproduced 100,993 candidates and hash `9c84af82bd85da80`. The log reports zero failures and zero hash mismatches. Candidate counts and hashes agree within all 135 R1 groups, 35 R2 groups and six R2b groups. All 32 GPU rows passed their CPU comparison.

R1 measured total CPU time including planning at 12 threads. Values below are median paired percentage reductions relative to global over three data seeds and five repetitions per seed. Negative values mean the strategy took longer.

| Workload | Heterogeneity | CAPE | CAPE holdout | Size | Pilot |
|---|---:|---:|---:|---:|---:|
| W1 | 0 | 0.85 | −0.84 | −37.41 | −12.06 |
| W1 | 0.5 | −4.00 | −1.82 | −42.98 | −11.45 |
| W1 | 1 | 10.46 | 7.91 | −25.07 | 7.52 |
| W2 | 0 | −2.57 | −4.22 | −38.34 | −9.62 |
| W2 | 0.5 | 0.86 | 1.70 | −28.34 | −2.61 |
| W2 | 1 | 20.70 | 18.62 | 0.58 | 18.16 |
| W3 | 0 | −3.29 | −2.71 | −45.22 | −20.97 |
| W3 | 0.5 | 0.19 | −0.77 | −37.78 | −14.01 |
| W3 | 1 | −0.76 | −2.95 | −30.41 | −8.05 |

The largest benefit was W2 at maximum heterogeneity. The pilot captured much of that gain. W3 showed no consistent improvement. To parse the raw reproduction CSVs, treat the first four fields as the composite label. The header lists them as one field. Pair each strategy with global by this label and calculate 100 × (1 − strategy total_ms / global total_ms) before taking the median.

## HyperBlocker on DBLP-ACM

![Timing distributions and effect of partition count](hyperblocker-dblp/timings.png)

The isolated study used [HyperBlocker 8f50c31](https://github.com/SICS-Fundamental-Research-Center/HyperBlocker/tree/8f50c31e0a5b796624b9c709e623e503c8aee968) and the same CAPE commit as the reproduction. HB-Original retains the public release's default equality-first order in a common build with initialized string storage, a 512-entry matching buffer, synchronized reduction and event timers. The public example differs from the scored planner described in [section 4.2 of the paper](https://www.vldb.org/pvldb/vol18/p308-xie.pdf#page=5).

Year equality always runs first. T denotes title then authors and A denotes authors then title. The similarity thresholds remain 0.81 for title and 0.79 for authors. HB-Global samples one order. HB-CAPE uses the same global seed and applies the CAPE gate to each left × right task. Eight requested buckets produced six tasks with 1,190,415 input pairs. Three seeds each covered all six execution orders.

| Policy | Median run time | Median process wall time | Median paired run-time reduction vs original |
|---|---:|---:|---:|
| HB-Original | 619.8 ms | 915.7 ms | — |
| HB-Global | 483.0 ms | 778.8 ms | 23.09% |
| HB-CAPE | 478.7 ms | 775.4 ms | 22.84% |

Both sampled policies picked authors first throughout. HB-CAPE kept the global plan in every DBLP-ACM task. Its paired reduction against HB-Global was 0.05% with a 95% interval of −0.53% to 1.93% from 10,000 bootstrap resamples of paired blocks within seeds. This supports global reordering on this input. The separate [synthetic check](hyperblocker-dblp/local-test.log) exercised a local switch and is excluded from the timings.

Run time includes partitioning, planning, transfers, GPU execution and candidate output. Wall time includes loading, startup and exit. Both exclude a shared 1.14 s calibration on these tables. A single fresh execution would lose the time saving. Of one, eight and 32 requested buckets, one was fastest for every policy.

All 90 full-data runs returned the same 2,476 candidates as the CPU reference, retaining 2,099 of 2,224 labeled pairs (94.38%). The remaining 24 trials include the untouched upstream CLI on a subset excluding 13 oversized records. They matched 2,470 candidates and retained 2,094 of 2,217 eligible links. The untouched CLI took a median 584.7 ms on that subset versus 610.8 ms for the common build's default order.

See [timings](hyperblocker-dblp/timings.csv), [paired estimates](hyperblocker-dblp/paired.csv), [per-task diagnostics](hyperblocker-dblp/tasks.csv) and [trial logs](hyperblocker-dblp/trials.log). Log names identify sections in the combined file. The integration source and upstream data remain in the separate study workspace.

## PDC2020-C input coverage

The [15 prepared inputs](pdc2020c-inputs.csv) cover five sizes and three blocking keys. On the same 100,012 offers, category plus brand retained 34.33% of within-cluster pairs at 673,511 comparisons. Brand retained 40.88% at 2,548,425 comparisons. Category plus price retained 42.94% at 49,633,267 comparisons. These are pre-filter coverage statistics. No execution speedup is inferred from them.
