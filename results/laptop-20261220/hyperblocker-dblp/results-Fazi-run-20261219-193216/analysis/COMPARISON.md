# HyperBlocker + CAPE on DBLP-ACM: laptop replication vs desktop

Internal lab record (not paper text). Laptop run: `run-20261219-193216`. Desktop reference: `cape-er-repo/results/hyperblocker-dblp` (commit e7ccde6).

## Verdict

**Reproduced.** All 114 laptop runs returned the exact expected candidate sets. Every qualitative conclusion from the desktop holds on the RTX 4050 Laptop:

- Sampled global ordering beats the released equality-first order by a large, tight margin.
- HB-CAPE never adopted a local plan, so it matches HB-Global within about ±0.9%.
- One bucket is the fastest configuration.
- The gate costs a small, consistent amount at 32 buckets.

## Setup

| | Laptop (Fazi) | Desktop (Muhib) |
|---|---|---|
| CPU | i7-13650HX, 20 threads | Ryzen 5 5600X, 12 threads |
| GPU | RTX 4050 Laptop 6 GB, SM 8.9, driver 617.71 | RTX 4070 12 GB, SM 8.9, driver 621.47 |
| OS | WSL2 6.18.58.1, Ubuntu 26.04 | same |
| Toolchain | CUDA 13.3.73, g++ 15.2.0, CMake 3.31.6, gflags 2.2.2, yaml-cpp/RapidCSV pinned submodules | same |
| HyperBlocker | 8f50c31 | 8f50c31 |
| CAPE source | e7ccde6, cape.cpp sha256 07f6747b… | same digest |
| Study scripts | benchmark/build/prepare/study.cuh/data.sha256 byte-identical to desktop meta.json; overlay.diff identical (790b851c…) | — |
| Binaries | compiled locally (hb-study a14d99b9…, stock 5d0cc25b…) | compiled locally (a2e58d44…, c1f7af66…) |
| Power | AC; Windows power mode overlay "Best performance" (scheme Balanced) | desktop |
| Planning threads | 6 (OMP) | 6 |
| One-time calibration | 1,277.0 ms | 1,140.5 ms |
| Calibrated GPU ns/unit (title, authors) | 0.1046, 0.1200 | 0.0833, 0.1075 |
| Calibrated CPU ns/unit (title, authors) | 0.692, 0.710 | 0.466, 0.574 |

## Correctness (both machines)

| Input | Rows | Pairs | Candidates | Sorted-output SHA-256 | Gold retained | Runs passing |
|---|---|---|---|---|---|---|
| full | 2,616 × 2,294 | 6,001,104 | 2,476 | 3125ca4b… | 2,099 / 2,224 (94.38%) | 90/90 on each |
| bounded | 2,610 × 2,287 | 5,969,070 | 2,470 | f118cc27… | 2,094 / 2,217 (94.45%) | 24/24 on each |

- **Stock functional checks on the laptop:** 5/5 passed (tiny 2; sample 125 ×2; bounded 2,470 ×2).
- **Synthetic local-plan check:** HB-CAPE picked opposite orders for the two groups (`[1, 0]`), with 256/256 pairs verified. It is excluded from the timings.

## Timings (median run_ms; 8 buckets = 18 trials, others 6)

| Input / buckets (tasks) | Variant | Laptop | Desktop | Laptop planner ms | Desktop planner ms | Sampled / adopted |
|---|---|---|---|---|---|---|
| full / 8 (6) | HB-Original | 683.1 | 619.8 | 0.001 | 0.001 | — |
| | HB-Global | 504.4 | 483.0 | 7.73 | 4.69 | 0 / 0 |
| | HB-CAPE | 506.4 | 478.7 | 8.87 | 5.81 | 6 / 0 |
| full / 1 (1) | HB-Original | 573.6 | 361.3 | | | |
| | HB-Global | 379.4 | 256.9 | 1.62 | 1.12 | |
| | HB-CAPE | 378.3 | 255.3 | 2.14 | 1.67 | 1 / 0 |
| full / 32 (9) | HB-Original | 825.0 | 711.3 | | | |
| | HB-Global | 605.3 | 560.4 | 12.30 | 7.39 | |
| | HB-CAPE | 605.8 | 565.6 | 14.02 | 8.76 | 9 / 0 |
| bounded / 8 (6) | HB-Original | 674.1 | 610.8 | | | |
| | HB-Global | 488.2 | 449.8 | | | |
| | HB-CAPE | 486.8 | 450.1 | | | |
| | Upstream CLI (untouched) | 658.4 | 584.7 | | | |

**GPU kernel sum, full / 8:**
- Laptop: 663.3 → 476.6 ms (−28.2%)
- Desktop: 601.5 → 458.6 ms (−23.8%)

The authors-first order was faster in every one of the 6 tasks, in all 18 blocks, on both GPUs.

## Paired run-time savings (median %, 95% bootstrap interval, faster blocks)

| Input / buckets | Comparison | Laptop | Desktop |
|---|---|---|---|
| full / 8 | Original → Global | 26.14 [25.98, 26.26], 18/18 | 23.09 [22.69, 23.98], 18/18 |
| | Original → CAPE | 25.99 [25.54, 26.08], 18/18 | 22.84 [22.72, 23.76], 18/18 |
| | Global → CAPE | −0.19 [−0.87, 0.17], 6/18 | 0.05 [−0.53, 1.93], 9/18 |
| full / 1 | Original → Global | 34.10 [33.79, 34.62] | 28.08 [25.63, 30.70] |
| | Global → CAPE | 0.42 [−0.15, 0.85] | −0.51 [−2.12, 6.49] |
| full / 32 | Original → Global | 26.66 [26.65, 26.88] | 22.46 [19.85, 23.02] |
| | Global → CAPE | **−0.17 [−0.43, −0.14]**, 1/6 | **−1.22 [−1.73, −0.88]**, 1/6 |
| bounded / 8 | Original → Global | 27.75 [27.23, 27.86] | 26.33 [25.90, 27.17] |
| | Global → CAPE | 0.04 [−0.10, 0.73] | −0.01 [−0.13, 0.02] |

The full set, including wall-time rows, is in `paired_laptop_vs_desktop.csv` and `summary_laptop_vs_desktop.csv`.

## Answers to the brief's questions

1. **Does sampled global planning beat the released order on both GPUs?** Yes. It saves 26.1% on the laptop and 23.1% on the desktop at 8 buckets, with every block faster on both. This gain comes from **global predicate reordering**, which HyperBlocker's paper describes (§4.2) but its public example does not use. It is not a CAPE contribution.
2. **Does confidence-gated specialisation add anything on the laptop?** No. It sampled every task and adopted 0 of 204 task-plans, so it ran the same plan as HB-Global. The difference was −0.19%, with an interval that includes zero. No improvement can be credited to partition adaptation here.
3. **Does different hardware lead to different plans?** No. The calibrated cost coefficients differ: authors/title GPU unit ratio 1.15 on the laptop vs 1.29 on the desktop, and CPU costs are about 1.3–1.5× higher on the laptop. Yet both machines chose authors-first globally and kept it in every task. On this input the decision is not sensitive to the hardware.
4. **Is one bucket again fastest?** Yes, on both machines: 379 vs 504 vs 605 ms on the laptop (Global). Partitioning DBLP-ACM into year buckets adds per-task overhead that is larger than any benefit.
5. **How much does planning overhead cost on the slower GPU?**
   - The planner takes 7.7 ms (Global) and 8.9 ms (CAPE) out of about 505 ms, which is 1.5–1.8%, against 1.0–1.2% on the desktop.
   - The gate's extra cost over Global is 0.5–1.7 ms on the laptop.
   - The planner runs on the CPU, so the higher overhead reflects the laptop's CPU-side sampling under WSL, not the GPU.
   - The one-time calibration (1.28 s) pays for itself after about 7 runs at the 8-bucket saving (179 ms per run). On the desktop it takes about 8 runs (137 ms per run). **A single fresh run on a new workload is slower overall.**
6. **Are the desktop conclusions reproducible?** Yes. The same outputs, plans and decisions appear, and the direction and approximate size of every effect match. The absolute times differ, as expected: the laptop is 4–10% slower at 8 buckets and 48–59% slower at 1 bucket, where raw GPU throughput dominates.
7. **When does HB-Global beat HB-CAPE?** At 32 buckets (9 tasks), on both GPUs. HB-CAPE was slower by 0.17% on the laptop and 1.22% on the desktop, with both intervals excluding zero. The gate samples every task, about 1,150 extra pairs, and then keeps the global plan. That is a measurable but small cost of gating on a workload whose partitions don't differ.

## Discrepancies and likely causes

- **Larger relative gains on the laptop** (26% vs 23% at 8 buckets; 34% vs 28% at 1 bucket). The laptop GPU spends more time per similarity unit, so the kernel is a larger share of run time, and reordering saves kernel time.
- **Process wall time is noisy on the laptop.** Wall times cluster around 750 ms and around 900 ms or more, regardless of variant. Global→CAPE wall-time savings come out at −2.4% (interval −8.5 to +1.7) for full/8 but **+2.5%** (interval +1.5 to +8.2) for bounded/8, which is the opposite sign. Wall time includes process launch and exit under WSL, so Global vs CAPE wall-time differences are noise. Use `run_ms` for conclusions. The Original → Global wall-time savings (19–25%) are consistent.
- **The untouched upstream CLI is 2.4% faster than the integrated original-order build** on bounded data (658 vs 674 ms). The desktop showed the same direction, at 4.5%. The integrated build adds synchronized reduction, a 512-entry scratch buffer, initialization and event timers. Report this whenever HB-Original is compared with the public release.

## Deviations from the runbook

- The workspace is `~/hb-replica`, not `mktemp -d`.
- The PDC runner files were reused from the earlier verified copy (`~/pdc-data`) through hard links, then re-verified (17/17 and the manifest hash).
- `plot.py` was not run: it hard-codes "RTX 4070" in the title and has fixed axis limits. `hb_dblp_laptop_vs_desktop.png` was made from the raw `timings.csv` files instead.
- There were no source, threshold, sampling or benchmark-design changes, no timeouts, no failed trials and no excluded observations.

## Files

**Laptop run (WSL):** `/home/faizan/hb-replica/HyperBlocker-audit/dblp-study/run-20261219-193216/`

**Windows copy:** `C:\programs\PDC\hb-replica\results-Fazi-run-20261219-193216\`
- `timings.csv` (114 rows), `summary.csv`, `paired.csv`, `tasks.csv`, `results.txt`, `local-test.log`
- `units.txt` (calibration), `calibration-wall-ms.txt`, `meta.json`, `manifest.txt`
- `full.verified`, `bounded.verified`
- per-trial logs
- `build-logs/`
- `analysis/`: this file, `REPRODUCE.md`, the two comparison CSVs and the figure

**Phase logs:** `C:\programs\PDC\hb-replica\phaseA_*.log`, `phaseB_*.log`, `phaseC_*.log`
