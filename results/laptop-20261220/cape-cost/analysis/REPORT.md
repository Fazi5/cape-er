# CAPE-Cost on the laptop: results record

Internal lab record, not paper text. Code: commit `41b5fce` (`CAPE-Cost/`), run unchanged with default parameters (budget 3%, opportunity 10%, s0 128, smax 2048, z 1.645, min gain 5%, planner seed 1). Strategies were the 11 defaults, without `--include-slow`.

## Setup
- **Machine:** i7-13650HX (20 threads, all used by OpenMP), 15 GiB in WSL2 (`.wslconfig`: processors=20, memory=16GB), RTX 4050 Laptop 6 GB (SM 8.9, driver 617.71).
- **Toolchain:** g++ 15.2.0, CUDA 13.3, Python 3.14.4.
- **Power:** on AC, Windows power mode "Best performance", throughout.
- **Repository:** a Linux-native clone at `~/hb-replica/cape-er-41b5fce`. The existing `C:\programs\PDC\cape-er` checkout was inspected but not modified.
- **Data:** `~/hb-replica/PDC2020-C/runner`. The SHA256SUMS manifest hash is `eeb2ca99…` and all 17 files are OK. `bench.py` re-verified each input after copying it to tmpfs.
- **The 11 "could not be read" files** reported earlier come from the parent manifest. They are all under `subsets/` (category and currency subsets, plus `membership.tsv.gz`), which were deliberately not copied. No runner file is missing.

## Stages and integrity

| Stage | Run folder | Blocks | Rows | Configs | Outputs per config | COMPLETE |
|---|---|---|---|---|---|---|
| A pilot, 100K | `pilot-20261219-203044-6_382df0` | 45 | 495 | 9 | 1 | yes |
| B1 diagnostic, 250K catbrand W2 | `diagnostic-20261219-212755-yu3j0yn1` | 1 | 11 | 1 | 1 | yes |
| B2 diagnostic, 500K brand W2 | `diagnostic-20261219-212807-wwhfwzrs` | 1 | 11 | 1 | 1 | yes |
| B3 diagnostic, 250K catprice W2 | `diagnostic-20261219-212912-43682jgu` | 1 | 11 | 1 | 1 | yes |
| C synthetic, h 0/0.5/1, seeds 4–6 | `synthetic-20261219-213333-_4__d4rj` | 135 | 1,485 | 27 | 1 | yes |
| D1 250K + 500K, brand + catbrand | `scale-20261219-215329-iw6oml5g` | 60 | 660 | 12 | 1 | yes |
| D2 250K catprice | `scale-20261219-220450-2ce5c535` | 15 | 165 | 3 | 1 | yes |
| D3 500K catprice (1.23B pairs) | `scale-20261219-223519-4p336r9e` | 15 | 165 | 3 | 1 | yes |
| E GPU, 100K + 250K catbrand | `gpu-20261219-223159-amvofoyn` | 30 | 660 (CPU + GPU) | 6 | 1 | yes |

- **Failed runs: 0. Hash mismatches: 0.** In every timed config, all 11 strategies and all 5 repetitions produced the same records, partitions, pairs, candidates, hash and pair completeness. The GPU rows all report `hash_match_cpu=1`.
- **Diagnostic timings (B) are kept separate** and are not used in any table below. 1M and 2M were not run.
- **Wall time:** A about 7 min; B+C+D1+D2+E 1 h 08 min; D3 1 h 46 min.

The full per-config table is in `all_configs.csv` and the stage checks are in `integrity.csv`.

## Main comparison

All numbers are medians of paired, within-repetition differences. The fair baseline is **GlobalSparse**, which uses the same sparse plan storage as CAPE-Cost but does no local planning.

| Group | GlobalSparse vs Global | CAPE-Cost vs GlobalSparse | Wins (median > 0) | Sampled / adopted (median) |
|---|---|---|---|---|
| PDC CPU, all 27 configs | +2.17% (22/27) | **−1.72%** | 4/27 | 81 / 0 |
| PDC CPU, runs ≥ 1 s (9) | +0.28% | **−1.36%** | 1/9 | 214 / 8 |
| Synthetic h = 0 (9) | −1.37% | **−3.79%** | 0/9 | 42 / 0 |
| Synthetic h = 0.5 (9) | +0.09% | **+4.15%** | 7/9 | 49 / 6 |
| Synthetic h = 1 (9) | −0.22% | **+10.18%** | 7/9 | 65 / 15 |
| GPU device rows (6) | +24.79% (6/6) | −3.70% | 0/6 | 0 / 0 |

**PDC2020-C, per config (CPU).** CAPE-Cost against Global / GlobalSparse / original CAPE, in %:

- **The only real-data case where local specialisation paid off** is 500K catprice W2: +0.21 / **+0.47** (4/5 wins) / +0.05.
  - CAPE-Cost adopted 105 local plans.
  - Execution was 597 ms faster, planning was 174 ms slower, so it netted +432 ms out of about 91.9 s.
- **The other three PDC "wins" against GlobalSparse** (100K brand W3 +8.8%, 100K catbrand W1 +8.5%, 250K catbrand W1 +0.7%) **sampled no partitions**. CAPE-Cost ran the same plan as GlobalSparse in those configs, so the differences are timing noise on 30–60 ms runs.
- **Every config where CAPE-Cost sampled but adopted nothing lost**, by 0.6–10.9% against GlobalSparse.
- **In several configs where it did adopt plans, execution got slower:**
  - 100K brand W2: 5 plans, −1.2 ms
  - 250K brand W2: 26 plans, −3.5 ms
  - 250K catprice W2: 86 plans, −26 ms
  - 500K catprice W1: 8 plans, −21 ms

## Research questions

- **H1. Does CAPE-Cost improve total runtime over global planning?**
  - **Against Global:** yes in 16 of 27 PDC CPU configs. But **GlobalSparse alone beats Global in 22/27, by up to 27%**. The gain comes from dense plan-table allocation in Global's planning time (5–8 ms at 37K–55K partitions) and is not attributable to specialisation.
  - **Against GlobalSparse on real data: not supported.** The median is −1.72% (−1.36% on long runs), with one genuine win, 500K catprice W2 at +0.47%.
  - **On heterogeneous synthetic data: supported.** +4.2% at h = 0.5 and +10.2% at h = 1, 7/9 configs won at each level.
- **H2. Does cost-aware admission reduce wasted planning work?**
  - **Yes, for work volume.** Compared with capeMatched, admission cuts sampled partitions from 275 to 74 (real data) and from 236 to 42 (h = 0), and rejected worker time from 446 to 128 ms (real) and from 234 to 46 ms (h = 0).
  - It raises the median from −21.4% to −6.7% against GlobalSparse on real data.
  - **It does not eliminate waste.** At h = 0, where there is nothing to gain, CAPE-Cost still samples about 42 partitions per run and loses 1.7–6.1% (0/9 wins). The 10% attainable-saving prior admits partitions that cannot pay off.
- **H3. Does combining budget and admission beat either alone?**
  - **Mixed.** The combination is best on heterogeneous synthetic data: h = 1 gives CAPE-Cost 10.18% vs budget-only 8.72% vs admission-only 8.91%; h = 0.5 gives 4.15% vs 3.04% vs 1.88%.
  - **Budget-only is best on real PDC** (−1.54% vs −1.72%, 6/27 vs 4/27 wins; long runs −1.07% vs −1.36%) **and at h = 0** (−1.01% vs −3.79%).
  - Not supported as a general claim.
- **H4. Does the confidence margin improve decisions compared with costPoint?**
  - **Inconclusive.** Medians are within about 0.7 points in every group except h = 0 (CAPE-Cost −3.79% vs costPoint −2.28%) and h = 0.5 (+4.15% vs +3.45%).
  - costPoint adopts more plans (for example 18 vs 8 median on long PDC runs) without a consistent payoff.
  - Clock-based stopping changes the sample counts between the two, as the README warns. The decision traces should be inspected before any claim is made.
- **H5. Does CAPE-Cost keep the benefit of partition-specific planning as heterogeneity increases?**
  - **Yes.** Its saving against GlobalSparse rises from −3.8% (h = 0) to +4.2% (h = 0.5) and +10.2% (h = 1), and it beats original CAPE's medians (−3.5%, +2.5%, +8.0%) at h = 0.5 and h = 1.
  - On the high-gain W2 configs, original CAPE captures about 2–3% more (CAPE-Cost vs CAPE −1.7% to −3.0%), because the budget caps discovery.

## Further observations

- **The budget is soft and often exceeded.** Discovery wall time exceeded the budget in 19 of 66 configs, by up to 19× (100K catbrand W2, CPU reference in the GPU suite: 0.86 ms budget, 16.3 ms spent). The pilot cost estimate understates the real cost of a parallel wave on small inputs. The absolute overrun is at most about 21 ms, but that is the size of the losses on short runs.
- **GPU:** CAPE-Cost almost never sampled on the GPU (median 0). Its −3.7% against GlobalSparse, and the +14–28% that every sparse variant shows against Global, are differences in **plan representation and upload**, not specialisation. This confirms the concern raised from the desktop runs.
- **Original CAPE** loses to GlobalSparse on real data (median −7.6%, 1/27), the same direction as on Muhib's desktop.

## Limitations
- One planner seed. PDC sizes are nested samples of one corpus, so the sizes are not independent evidence.
- Runs shorter than about 100 ms are dominated by noise.
- The timings are component timings (planning + execution, plus upload on the GPU). They exclude loading and the shared calibration.
- The hash check is a compact signature, not a full pair-set comparison.
- One laptop. Absolute times must not be compared with the desktop's.
- Parameters were not tuned. Any sensitivity test (opportunity, budget, seeds 1–3) must be declared before it is run.

## Files
- **Results:** `C:\programs\PDC\cape-cost-results\` (one folder per stage, with manifest, run.log, raw per-block CSVs, paired.csv, summary.csv, the diagnostic `decisions.csv`/`audit.csv`, source snapshot and console log). Driver logs are `cc_*.log`.
- **Analysis:** `analysis\` contains this file, `all_configs.csv`, `integrity.csv`, `analyse_all.py` and `cape_cost_overview.png`.
- **Linux originals:** `~/hb-replica/cape-er-41b5fce/CAPE-Cost/runs/`.
- **Archive for the desktop:** `C:\programs\PDC\cape-cost-laptop-results-20261220.tar.gz` (SHA-256 in the matching `.sha256` file).
