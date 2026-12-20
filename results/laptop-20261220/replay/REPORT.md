# Frozen-plan replay: laptop replication and cross-machine comparison

Internal research record, not paper text.

- **Laptop run:** 2026-12-20, 01:17:00 to 01:41:05 PKT.
- **Code:** commit `45b80d0` (`CAPE-Replay/`, which reuses `CAPE-Cost/` from `41b5fce` unchanged), in a detached worktree at `~/hb-replica/cape-er-45b80d0`.
- **Reference:** the desktop runs in `results/replay-desktop/` of the same commit.

## Verdict

**The desktop findings replicate.**
- **H1:** frozen CAPE-Cost plans ran faster than frozen GlobalSparse on all three heterogeneous seeds, in all 18 of 18 timed rounds on **each** machine. The median of the seed medians was +20.8% on the laptop and +19.4% on the desktop.
- **H0 and real data:** on homogeneous synthetic data, and on all three real PDC2020-C inputs, there is no execution advantage beyond the identical-plan control. This holds even with planning excluded.
- **Outputs:** they were identical to the desktop's for every input.

## Setup and integrity

- **Laptop:** i7-13650HX, 20 OpenMP threads (`.wslconfig`: processors=20, memory=16GB), g++ 15.2.0, Python 3.14.4. AC power, Windows power mode "Best performance" (scheme Balanced). Planner seed 1, 6 repetitions, W2 rules, unchanged runner.
- **Desktop:** Ryzen 5 5600X, 12 threads. Each machine uses its native thread count; only relative, within-machine savings are compared.
- **Pre-checks:**
  - Desktop archive: `SHA256SUMS` 51/51 OK.
  - Laptop source hashes equal the source hashes in all five desktop manifests.
  - PDC manifest hash `eeb2ca99…`, and the three real inputs verified.
  - `check.py` passed.

| Stage | Inputs | Timed | Warmups | Elapsed | Validation |
|---|---|---|---|---|---|
| H1 (h = 1, seeds 4–6) | 3 | 108 | 18 | 143 s | PASS |
| H0 (h = 0, seeds 4–6) | 3 | 108 | 18 | 70 s | PASS |
| A: 250K catbrand | 1 | 36 | 6 | 20 s | PASS |
| B: 500K brand | 1 | 36 | 6 | 211 s | PASS |
| C: 250K catprice | 1 | 36 | 6 | 986 s | PASS |
| **Total** | **9** | **324** | **54** | 24 min | **378/378 observations** |

Every input passed every check (details per input in `integrity.csv`):
- COMPLETE marker present, 6 strategies, one warmup each, 6 timed rounds each, 42 rows in total.
- Identical candidate count, hash and true-positive count across all rows.
- Stable predicate counts per frozen plan, with GlobalReplay equal to GlobalSparse.
- Every strategy occupied each execution position exactly once.
- `summary.csv` equals an independent recomputation from `timings.csv`.
- Input SHA-256 equals the desktop's, and output (candidates, hash, TP) equals the desktop's.
- No failures, no reruns, no excluded observations. Run return codes were all 0.

## Cross-machine results

Execution-only savings against frozen GlobalSparse. Each value is the median of 6 within-round paired differences.

- "Control" is GlobalReplay, which uses the identical plan table; the laptop's per-round range is in brackets.
- One-use net subtracts the extra planning measured once.
- Break-even is the projected number of uses until the net becomes positive.

| Input | CAPE-Cost desktop % (wins, local) | CAPE-Cost laptop % (wins, local) | Control desk / lap [lap range] | costPoint d / l | AuditSelected d / l | Fixed d / l | Eval reduction % d / l | One-use net ms d / l | Break-even d / l |
|---|---|---|---|---|---|---|---|---|---|
| H1 s4 | +19.40 (6/6, 25) | +20.83 (6/6, 22) | +3.36 / −0.75 [−15.6, 1.3] | +16.11 / +25.25 | +20.35 / +28.69 | +4.61 / +11.83 | 21.5 / 3.7 | +256 / +222 | 1 / 1 |
| H1 s5 | +28.84 (6/6, 58) | +22.63 (6/6, 15) | −0.89 / −0.52 [−15.1, 1.5] | +28.23 / +25.52 | +31.52 / +26.43 | +18.93 / +10.21 | 7.0 / 6.0 | +388 / +193 | 1 / 1 |
| H1 s6 | +18.37 (6/6, 30) | +17.31 (6/6, 8) | +1.19 / +0.36 [−3.6, 14.6] | +14.94 / +18.61 | +16.39 / +18.96 | −0.19 / +1.50 | 38.1 / 36.4 | +231 / +154 | 1 / 1 |
| H0 s4 | +0.31 (3/6, 0) | −0.13 (2/6, 0) | +0.19 / +0.48 [−6.8, 1.6] | −1.04 / −0.53 | −0.16 / −0.52 | −1.06 / −0.85 | 0 / 0 | −7 / −20 | 6 / none |
| H0 s5 | +0.11 (4/6, 0) | −0.11 (3/6, 0) | −2.78 / −1.45 [−15.3, 2.4] | −0.56 / +1.21 | −2.37 / −1.46 | +0.63 / +0.44 | 0 / 0 | −6 / −27 | 13 / none |
| H0 s6 | +0.07 (3/6, 0) | +0.31 (4/6, 0) | −2.79 / −0.17 [−0.8, 1.1] | +0.03 / +0.47 | −4.30 / −1.76 | −0.58 / −0.49 | 0 / 0 | −12 / −55 | 36 / 44 |
| A 250K catbrand | +0.53 (4/6, 0) | −0.64 (3/6, 0) | +1.21 / −0.80 [−10.4, 3.7] | +0.40 / +0.26 | +0.11 / −2.83 | −5.31 / −8.37 | 0 / 0 | −5 / −51 | 4 / none |
| B 500K brand | −0.99 (2/6, 71) | −0.17 (3/6, 101) | +1.72 / −0.54 [−3.3, 16.1] | +0.33 / −0.07 | +1.13 / −0.90 | −2.19 / −0.38 | 2.7 / 3.6 | −169 / −100 | none / none |
| C 250K catprice | +1.11 (3/6, 74) | +1.01 (6/6, 104) | −2.77 / +0.90 [−2.3, 7.7] | +0.62 / +0.82 | −1.56 / +2.38 | +0.08 / +1.03 | 2.2 / 4.0 | +170 / +73 | 1 / 1 |

Projected nets at 2, 5, 10 and 50 uses, for every strategy and machine, are in `cross_machine_comparison.csv`.

**Planning cost, measured once per policy:**
- CAPE-Cost adds 24–57 ms on the laptop and 7–19 ms on the desktop for the synthetic inputs, and 92–165 ms on B and C.
- AuditSelected adds 0.9–3.5 s on the laptop and 1.0–4.3 s on the desktop.
- Laptop planning is slower than the desktop's despite more threads, which matches earlier observations of slower CPU-side sampling under WSL on this machine.

**Additional check (not in the runner's summary).** On H1, the declared `fixed` order also beats GlobalSparse on some seeds (laptop +11.8% and +10.2%; desktop s5 +18.9%), so the global optimizer's W2 plan is not always the better of the two baselines. CAPE-Cost still beats `fixed` by 12.2–17.2% (laptop) and 12.0–17.4% (desktop), and beats the per-round better of `fixed` and GlobalSparse by 12.0–17.1%, winning 6/6 rounds on every H1 seed on both machines. The H1 gain is therefore not an artefact of a weak global plan.

## Research questions

- **RQ1 (physical advantage on heterogeneous workloads, both machines): yes.**
  - CAPE-Cost won 18/18 rounds on each machine. Seed medians were +17.3%, +20.8% and +22.6% on the laptop, and +18.4%, +19.4% and +28.8% on the desktop.
  - It got there with 8–22 local plans on the laptop and 25–58 on the desktop, out of 1,000 partitions.
  - The local plan counts differ because budgets and calibration depend on the clock. The effect does not.
- **RQ2 (homogeneous inputs fall back to the global plan): yes.** Zero local plans on all three H0 seeds on both machines, and predicate counts identical to GlobalSparse. The residual savings (−0.13% to +0.31%) are within the control's medians (−2.8% to +0.5%).
- **RQ3 (real PDC benefit once recurring planning is removed): no.**
  - A selected no local plans.
  - B adopted 71/101 local plans that cut predicate evaluations by 2.7–3.6% but did not shorten execution (−0.99% / −0.17%).
  - C's +1.1% / +1.0% is no larger than the control's own deviation on that input (−2.8% / +0.9%). Its 6/6 laptop wins coincide with a control that also favours the replayed arm (4/6).
  - The predicate reductions on real data do not translate into time.
- **RQ4 (does AuditSelected materially beat CAPE-Cost?): only modestly, and at far higher cost.**
  - On H1, AuditSelected leads by 1.6–7.9 points on the laptop (+28.7%, +26.4%, +19.0%) and by −2.0 to +2.7 points on the desktop, using 890–996 local plans per input against CAPE-Cost's 8–58.
  - Its planning (about 1.6–2.0 s) makes its one-use net negative everywhere, with break-even after 5–9 uses on H1.
  - On H0 and real data it is neutral or negative.
  - It is a heuristic reference, not an oracle.
- **RQ5 (independent advantage of the confidence margin over costPoint): no.**
  - On the laptop, costPoint was ahead on all three H1 seeds (+25.3% vs +20.8%, +25.5% vs +22.6%, +18.6% vs +17.3%) with more local plans (47/52/27 vs 22/15/8).
  - On the desktop the two were split (+16.1% vs +19.4%, +28.2% vs +28.8%, +14.9% vs +18.4%).
  - The margin makes adoption more conservative without a consistent benefit. Because clock-based stopping changes sample counts, this is not a controlled test of the margin alone.
- **RQ6 (can reuse recover planning?):**
  - **On H1**, CAPE-Cost's planning is recovered in the first use on both machines (one-use net +154 to +388 ms), and AuditSelected's after 5–9 projected uses.
  - **On real data**, no amortisation is supported. A, B and H0 never break even or need 4–44 uses of a gain that is within noise.
  - C's projected 50-use gain (+11.7 s laptop) is the projection of a saving that the control cannot distinguish from noise.
  - All of these are projections for unchanged data and rules, not measured multi-batch runs.
- **RQ7 (larger than timing variation?):**
  - **On H1, yes.** Control medians stay within ±3.4%. The smallest single H1 CAPE-Cost round was +8.8% on the laptop, while every CAPE-Cost median exceeded 17%.
  - **Elsewhere, no.** Control medians range from −2.8% to +1.7%, and single control rounds range from −28.7% (desktop H0 s4) to +16.1%. Every H0 and real-data difference lies inside that envelope.
  - The control indicates variability. It is not a significance test.
- **RQ8 (plan library or freeze?): freeze the implementation and write the paper.**
  - A reusable plan library only adds value if stored plans run faster. On H1 they already pay off on first use, so reuse adds little. On real PDC they do not run faster, so reuse would amortise a zero gain.
  - The remaining evidence gap is generality (planner seeds, a second real dataset, other rule sets), not plan storage.

## Limitations

- One planning instance per policy and input (seed 1). Planning-time variance and plan-choice variability across seeds are not measured.
- Three independent synthetic data seeds per heterogeneity level. The six rounds are repeated timings of the same frozen plans, so they are not independent samples, and the 18 H1 rounds are not 18 datasets.
- Only W2, only three real inputs drawn from one corpus (nested samples), and the synthetic generator is the authors' own.
- Timings exclude loading, calibration, chunk construction and validation. They are component timings, not end-to-end latency.
- Laptop thermal and WSL scheduling noise is visible in single-round outliers (for example −15.6% in an H1 control round). Medians and paired designs reduce, but do not remove, its influence.
- Absolute times are not compared between machines.

## Files (`C:\programs\PDC\cape-replay-laptop-results\`)

- `runs/`: five original run directories (H1, H0, A, B, C), each with `manifest.json`, `COMPLETE`, `summary.csv` and, per input, `timings.csv`, `paired.csv`, `plans.tsv` and `input.sha256`.
- `console/`: time-stamped stage logs with return codes. `driver_20261220_011700.log` is the full driver log.
- `environment.txt` (hardware, WSL, compiler, power) and `desktop_archive_check.txt`.
- `integrity.csv` (per-input validation) and `cross_machine_comparison.csv` (45 matched desktop/laptop comparisons). `per_input_long.csv` has the same data in long form.
- `replay_comparison.png`.
- Scripts: `rp_run.sh` (driver), `validate.py`, `analyse_replay.py`, `plot_replay.py`. Re-run the analysis with
  `python3 -B analyse_replay.py runs ~/hb-replica/cape-er-45b80d0/results/replay-desktop .`
- Archive: `C:\programs\PDC\cape-replay-laptop-results-20261220.tar.gz`, with SHA-256 in the matching `.sha256` file.
