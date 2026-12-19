# Frozen plan replay

Run inside CAPE-Replay on Ubuntu WSL. This CPU-only experiment reads the sibling CAPE-Cost source and uses its original W2 rules, generator, input checks and queue lock. Set CAPE_PDC_DIR to the prepared runner folder if it is outside the default location. No changes to old runs are needed.

```bash
python3 -B check.py
python3 -u -B run.py A --threads 12 --execute
python3 -u -B run.py H0 --threads 12 --execute
python3 -u -B run.py H1 --threads 12 --execute
python3 -u -B run.py B --threads 12 --execute
python3 -u -B run.py C --threads 12 --execute
```

Without --execute each command previews its selection. Each invocation gets a fresh runs directory. A is 250K CatBrand, B is 500K Brand, C is 250K CatPrice. H0 and H1 reproduce the homogeneous and heterogeneous synthetic inputs for seeds 4, 5, 6. The planner seed defaults to 1. Use --seed to study a new planning instance and --repeats 12 for more balanced rotations.

Each input is calibrated once. The program builds fresh plans once per policy, saves the selected defaults and overrides in plans.tsv and holds them unchanged for all timed rounds. Prior diagnostics did not archive executable plans. Every strategy runs a checked warmup. Each group of six rounds uses a seeded permutation and cyclic rotations so every strategy occupies each position once. Timing excludes loading, calibration, chunk construction, validation and logging. The hot loop and chunk construction are copied from CAPE-Cost at 41b5fce.

- globalSparse is the primary frozen baseline. globalReplay uses exactly the same table as a noise control. Its raw planning time is zero because it shares the table. The analysis charges both equally.
- fixed uses the declared order. capeCost and costPoint use the original planners. Their clocks can lead to different coverage.
- auditSelected uses a fresh sparse global plan, then searches every partition with at least four pairs using up to 20,000 unique draws. It optimizes on half and adopts on strictly lower modeled cost on the other half. Local training and scoring are disjoint. Global draws can overlap them. Execution evaluates the entire input including sampled pairs. This is an exploratory reference, not an oracle or out-of-sample test.

Only use directories with COMPLETE. Check timings.csv for raw plans and execution times including warmups (repeat 0), paired.csv for within-round differences, and summary.csv for medians and execution wins. Candidate counts, hashes and true-positive counts must match across all runs. Predicate evaluation counts must stay stable per policy.

Positive saved_exec_pct means faster execution than globalSparse. Compare to variation in globalReplay before inferring a benefit. Net milliseconds at N uses equal N times the paired execution saving less the one-time planning difference. These are projections for unchanged data and rules, not measured multi-batch deployments. Payback is the first strictly positive projected use count given a positive median execution saving. One plan build per strategy cannot establish planning-time variance. Repeat with independent planning seeds before making strong claims.
