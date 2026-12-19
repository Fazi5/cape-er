# CAPE-Cost

This standalone OpenMP and CUDA research copy starts from CAPE-ER revision
`e7ccde670a2d2939bab2e174c2c18da6f9271973`. The original implementation, its results,
the live PDC queue, MPI and HyperBlocker are outside this implementation.
`baseline.sha256` records the starting files relative to the original checkout.

## Question and decision rule

Does paying for fewer local searches reduce planning plus execution time while
preserving the blocking result? Compare **capeCost vs globalSparse** to measure
payback after controlling for global plan storage. Also compare with **global**
for the practical gain over the original design, and **cape** for improvement
over the old gate. Run all controls in this copy. Historical runs used a
different build, timing boundaries and strategy order.

1. Optimize a common global order. Estimate its work per pair, the observed
   cost of a global draw (including the partition scan), and search plus scoring
   cost per sample. Floor draw cost at the modeled CPU cost of all predicates.
2. Before sampling, estimate partition execution wall time from pair count and
   global cost. Divide CPU work by effective execution lanes. GPU calibration
   already measures device throughput. Admit a partition only if a plausible
   saving (default 10%) exceeds the projected pilot share plus switch cost.
3. Prioritize the largest eligible blocks. Use a soft discovery budget of 3%
   of predicted global execution. Reserve whole pilot waves and charge actual
   elapsed time, including screening and rejected searches, against later waves.
   Dispatch and the last wave can exceed the budget. A budget of zero disables
   local sampling for budgeted variants. Screening still costs time.
4. Draw unique pairs, alternating between local plan search and validation.
   Score paired global minus local modeled costs on validation pairs. Apply a
   one-sided normal margin corrected for the planned number of looks. Adopt if
   the lower estimate beats both the 5% minimum gain and remaining switch cost.
   Otherwise grow only if the next draw and full re-search fit the remaining
   quota and the upper estimate justifies that expense. Charge earlier work to
   the batch even when an individual plan gets rejected.
5. Reuse the global order for every empty override. The host retains one empty
   slot per partition. CUDA still expands the selected orders into its normal
   dense device table, timed separately.

`src/cost.hpp` defines the cost arithmetic and validation sampling.
`src/discovery.hpp` implements admission, wave scheduling and diagnostics.
Defaults are initial hypotheses. They assume one use, zero extra switch cost,
and effective CPU lanes equal to the OpenMP team size. Small waves can use
fewer workers. Estimates can be optimistic under skew or memory contention.
Local validation is separate from local search. The global sample may overlap
it. Repeated-look adjustment does not guarantee confidence across all blocks.

## Matched comparisons

| Strategy | Initial screen | Discovery and growth | Final decision |
|---|---|---|---|
| capeMatched | Legacy | Legacy stopping | Lower bound |
| capeAdmission | Cost-aware | Legacy stopping | Lower bound |
| capeBudget | Legacy | Budgeted, incremental | Lower bound |
| capeCost | Cost-aware | Budgeted, incremental | Lower bound |
| costPoint | Cost-aware | Same rule as capeCost | Mean at final look |

These five use the same sparse representation and disjoint sampling method.
The budget treatment also changes prioritization and continuation. Clock-based
decisions can produce different sample counts even with identical seeds.
Inspect counts before interpreting the confidence comparison. For a fixed
one-look check set `--s0 128 --smax 128`.

Additional controls are fixed, global, globalSparse, cape, capeH and capePoint.
The last removes the original gate's margin at all looks. `--include-slow`
also adds pilot, size and perpart. The original policy rules are retained.
Shared instrumentation includes the initial plan table allocation in planning
time. Keep this comparison separate from archived measurements.

## Prepare and launch later

In Ubuntu WSL, start at the repository root. By default the runner looks for
`PDC2020-C/runner` beside the repository. For any other layout set
`export CAPE_PDC_DIR=/absolute/path/to/PDC2020-C/runner` to the folder containing
`SHA256SUMS`, `summary.csv` and the TSVs. These commands preview the design only.

```bash
cd CAPE-Cost
python3 -B bench.py --suite pilot
python3 -B bench.py --suite diagnostic --sizes 250k --keys catbrand --workloads W2
python3 -B bench.py --suite scale
python3 -B bench.py --suite gpu --sizes 100k 250k 500k 1m 2m
python3 -B bench.py --suite synthetic
```

Only append **`--execute`** when ready. Nothing is scheduled. The runner
requires Linux, Python 3, g++, OpenMP and procps. GPU runs also need CUDA
with the desktop's sm_89 target. Execution acquires the desktop queue lock,
checks for benchmark and transfer processes, creates a fresh run folder,
snapshots the source and builds the selected binary. It copies one selected
input at a time to Linux temporary storage and verifies it against the pinned
PDC manifest. Synthetic files are generated only upon explicit execution.

| Suite | Default design |
|---|---|
| pilot | 100K, brand, catbrand and catprice, W1–W3, five repeats, 45 blocks |
| diagnostic | Same 100K matrix, one repeat, decision traces and CPU model audit only |
| scale | 250K, 500K, 1M and 2M, same keys and rules, five repeats, 150 blocks after skips |
| gpu | 100K catbrand, W1–W3, five blocks per workload with CPU references and GPU calibration |
| synthetic | 1,000 partitions, maximum size 8,000, heterogeneity 0, 0.5 and 1, data seeds 4–6, W1–W3 |

The four-billion-pair cap excludes 1M and 2M catprice. Skips appear in the
plan. Each timing block shares the data and calibration and deterministically
shuffles strategy order. The default planner seed is 1. Use `--seeds 1 2 3`
to add planner seeds, `--threads 1` for a serial cost-model check, and
`--repeats` for repeated measurements. The report keeps seeds separate.
Use `--budget`, `--opportunity`, `--exec-lanes`, `--plan-lanes` or
`--switch-ns` for predeclared sensitivity tests. Freeze parameters before
validation. PDC sizes overlap and repetitions measure timing variation.
Use disjoint clusters or a separate source for independent real-data evidence.

## Reading a completed run

Look under `runs/<suite>-<time>-<unique>/` for the manifest, snapshot,
build and command log, per-block CSVs and `COMPLETE`. A missing marker means
the run has not passed all checks. The programs compare candidate counts,
candidate hashes and true-positive counts. GPU checks cover warmup and each
timed kernel. The runner also checks input dimensions, strategy coverage,
within-block pair completeness and consistency across repeats. Hash agreement
is a compact check, not exhaustive pair-set comparison.

- `paired.csv` subtracts within each block. Positive net time saved equals
  baseline execution minus strategy execution, less extra planning and extra
  GPU plan upload. `summary.csv` gives paired medians, range, win count and
  zero-adoption count. Report losses as well as gains.
- Raw `total_ms` is planning plus execution. Timing excludes loading, common
  calibration, CPU chunk construction and shared GPU data upload. The GPU
  figure uses the fastest of five timed kernels following a warmup. The paired
  report also charges measured plan expansion and upload. These are selected
  component timings, not complete application latency.
- `eligible` counts blocks passing the initial screen. `sampled_parts` counts
  those actually visited. `sample_pairs` includes global draws. `local_draws`
  covers local draws only. Cost-specific fields are populated for the five
  matched strategies. Other rows carry zero placeholders.
- `screen_ms` is part of `discovery_wall_ms`. Worker times can overlap.
  `rejected_worker_ms` is a subset of sampling and search work. Do not add
  these fields to wall time. `model_batch_net_ms` subtracts measured discovery
  wall time and estimated deployment from summed adopted lower estimates.
  This is a model diagnostic. Use paired timings to decide whether work paid off.
- Diagnostic runs generate `decisions.csv` and `audit.csv` separately from
  timing summaries. The audit uses all pairs up to 20,000 per block and an
  independent sample above that. The legacy worth criterion charges one modeled
  pilot. `adopted_worth` and `missed` refer to that same set.
  `positive_model_gain` only describes the sign of gross model savings.

## Non-benchmark checks

```bash
bash -n build.sh
python3 -B tests/check.py
g++ -std=c++17 -fopenmp -fsyntax-only src/cape.cpp
```

`tests/policy.cpp` tests decision thresholds, a two-observation confidence
calculation, global fallback and option validation. Build it separately with
C++17 and OpenMP. It never launches the executor. `bash build.sh cpu` and
`bash build.sh gpu` only compile binaries in the current source copy.
