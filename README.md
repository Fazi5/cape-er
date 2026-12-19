# CAPE-ER — Confidence-gated, Partition-Adaptive Execution planning for parallel Entity blocking

CS-426 Parallel & Distributed Computing research project — M Muhib Khan (231567), M Faizan Mahdi (231594).

## What it does
Rule-based blocking: a pair of records in the same partition becomes a candidate if **any rule** holds; a rule is a
conjunction of predicates (exact match, numeric closeness, token Jaccard, edit-distance similarity). Evaluation
short-circuits and memoises predicate results, so the **order** of rules/predicates changes cost but never the output.

Four strategies (all must produce the identical candidate set — checked by an order-independent hash):

| strategy | plan |
|---|---|
| `fixed`   | declared rule order |
| `global`  | one plan optimised on a global pair sample (HyperBlocker-style) |
| `perpart` | every partition sampled (`--smax` pairs) and given its own plan |
| `cape`    | **confidence gate**: skip partitions too small to repay a pilot sample; grow the sample (s0, 2·s0 … smax) and adopt a local plan only when the lower confidence bound of the per-pair saving exceeds `min_gain` × global cost |

Execution is parallelised with OpenMP over row-chunks of roughly equal pair counts (dynamic schedule);
planning is parallel over partitions.

## Layout
```
src/cape.cpp          engine (C++17 + OpenMP)
gen/gen_synth.py      synthetic generator: Zipf partition sizes, archetypes T/D/B/P/M, heterogeneity h
scripts/run_quick.sh  first experiment batch (E2 heterogeneity sweep, E3 thread scaling)
results/              CSV output
```

## Predicates (ids for `--rules`)
`0 brand_eq, 1 cat_eq, 2 price_close, 3 title_jac≥0.5, 4 desc_jac≥0.3, 5 model_ed≥0.75, 6 title_ed≥0.7`

Workloads (rules separated by `;`): `W1 = 0,3;2,5,1;3,4,5;4,6,2`  `W2 = 3,4,5;0,1,4;2,5,6` (default)  `W3 = 3,4,5,0;4,5,2;3,6,1`

## Run
```bash
g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape
python3 gen/gen_synth.py --parts 1000 --max-size 8000 --h 0.5 --out data/syn.tsv
./cape --data data/syn.tsv --threads 20 -v              # all four strategies
./cape --data data/syn.tsv --strategy cape --s0 128 --smax 2048 --z 1.645 --min-gain 0.05 --csv results/x.csv --label test
```

## Notes / findings so far
* Per-thread counters are kept on each thread's stack: an earlier version used a shared array of counters and
  suffered **false sharing** (identical plans ran up to 50% slower depending on heap layout).
* The cost model (calibrated ns per work unit) predicts per-pair cost within ~10%; `min_gain` (default 5%) stops plan
  switches whose predicted saving is within model error.
