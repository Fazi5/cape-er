# CAPE-ER overnight results, 20 December 2026

All ten scheduled stages passed. The two PCs delivered substantial speedups on both workloads. Selective planning provided a separate benefit on heterogeneous synthetic data. The real product workload scaled well with two PCs, but a global plan remained competitive.

## Completion and checks

The laptop connected at 03:36 PKT. The distributed smoke test, synthetic benchmark and PDC2020-C benchmark finished by 04:44:57. The desktop then ran two local MPI suites, four replay suites and the remaining 500K category + price benchmark. It finished at 08:19:42. The two queues ran sequentially.

The distributed validator reproduced the stored summaries and paired comparisons, checked file hashes and rank placement, and checked output signatures against the reference. There were 34 rank rows for smoke and 102 each for synthetic and PDC, including calibration. Each full suite measured four strategies in five layouts over three repetitions. The desktop-only MPI suites each had 90 rank rows. Replay summaries were regenerated separately from timings, and the final category + price stage had 15 validated blocks of 11 strategies each. No missing stages or output mismatches were found. Agreement is based on aggregate counts and checksums.

| W2 test input | Pairs examined | Candidates | True matches | Output checksum |
|---|---:|---:|---:|---|
| Synthetic h=1, data seed 6 | 72,174,951 | 106,655 | 76,483 | `1367623092366341926` |
| PDC2020-C 2M brand | 1,009,781,232 | 11,623,155 | 40,647 | `13773266286261049776` |

## Two-PC MPI

Using profiled weights as the primary comparison, CAPE-Cost achieved **1.82× on synthetic data and 1.51× on PDC**. Equal weights reached 1.75× on PDC, the highest observed PDC speedup for CAPE-Cost.

Faizan's laptop used 20 threads and Muhib's desktop used 12. Median CAPE-Cost time includes work assignment, planning, execution and result reduction. The data were replicated on both hosts. Replication, loading, MPI startup and calibration are excluded. The results describe processing with inputs available in memory. For example, in the equal PDC layout median loading alone took about 8.1 s on the laptop and 6.5 s on the desktop, potentially in parallel.

| Layout | Synthetic ms | Speedup | Efficiency | PDC seconds | Speedup | Efficiency |
|---|---:|---:|---:|---:|---:|---:|
| Laptop alone | 1,023.4 | | | 74.110 | | |
| Desktop alone | 1,187.5 | | | 88.665 | | |
| Equal pairs | 591.6 | 1.73× | 92.9% | 42.388 | 1.75× | 95.2% |
| Thread counts | 650.5 | 1.57× | 84.5% | 52.681 | 1.41× | 76.6% |
| Profiled | 563.8 | 1.82× | 97.5% | 48.929 | 1.51× | 82.5% |

Speedup divides the faster single-host median for the same strategy by the two-host median. Efficiency divides measured two-host throughput by the sum of both single-host throughputs. The best policy per dataset was identified after observing these runs.

Profiling used GlobalSparse throughput on synthetic data seed 4 or on the 1M brand subset. The PDC comparison tests transfer across sizes of related data. The profiled policy beat thread weights by median time in both suites. On synthetic its three times were 563.6, 563.8 and 737.9 ms, against 591.6, 578.1 and 600.9 ms for equal splitting. Three repetitions and one slow run warrant caution about the lead over equal splitting.

The [MPI driver](../../CAPE-MPI/driver.cpp) used weighted `lpt+split` with pair counts. The earlier design proposed `lptcost` and 500K → 1M calibration and evaluation. The run used overlapping 1M → 2M subsets. Each rank calibrated its own predicate costs, drew the global sample from the full input and restricted local sampling to its [assigned slices](../../CAPE-MPI/build.py). A split partition can receive different local plans on the two ranks.

### Where CAPE-Cost spent time on PDC

| Policy | Laptop pair share | Laptop execution | Desktop execution | Predicate evaluations per pair, laptop / desktop |
|---|---:|---:|---:|---:|
| Equal | 50.0% | 38.89 s | 42.06 s | 4.43 / 4.58 |
| Profiled | 54.4% | 48.49 s | 30.22 s | 4.56 / 4.43 |
| Threads | 62.5% | 52.20 s | 25.58 s | 4.48 / 4.55 |

The equal layout won all three PDC repetitions. Its median time was 13.4% lower than profiling and 19.5% lower than thread weighting. Both weighted policies left the laptop on the critical path. The profiled split also assigned it more predicate evaluations per pair. The counts alone cannot establish the cause of the entire timing gap. These measurements do not establish that equal splitting will always win on real workloads.

The 1M profile predicted standalone GlobalSparse execution times of 73.764 s on the laptop and 87.868 s on the desktop for the 2M pair count. The measured 2M medians were 73.646 s and 87.806 s, both within 0.2%. The predicted laptop share was 54.36% versus 54.39% from measured 2M execution rates. The standalone capacity estimates transferred closely.

### Post-hoc PDC workload diagnostic

We reconstructed the three assignments from the archived weights and verified their per-rank pair counts against the logs. Using the **Fixed W2 order** holds the evaluation order constant. We sampled 300,000 pairs uniformly with replacement per rank and policy (1.8 million draws, RNG seed 426). No new timings were taken.

| Policy | Laptop pair share | Estimated laptop share of title edit-distance cells | Laptop Fixed execution / laptop standalone |
|---|---:|---:|---:|
| Equal | 50.0% | 53.8% | 52.9% |
| Threads | 62.5% | 71.9% | 70.8% |
| Profiled | 54.4% | 66.7% | 65.8% |

For each pair, the cell count is the product of the two title byte lengths if execution reaches title edit distance, and zero otherwise. This counts the inner iterations of [the edit-distance algorithm](../../CAPE-Cost/src/cape.cpp). We multiplied each rank's sample mean by its assigned pair count to estimate its total cells. Under profiling, 22.34% of sampled laptop pairs reached this predicate versus 13.12% on the desktop, averaging 717 and 426 cells per assigned pair respectively. This demonstrates a difference in assigned work for one predicate. The contribution to total time remains uncertain because per-partition times were not recorded.

For each of four strategies and three policies, we divided each rank's median execution time by its own standalone median for the same strategy, then summed the two ratios. On PDC these 12 sums ranged from **0.997 to 1.009**. This check uses ratios of medians across three repetitions. Opposing changes in machine performance can cancel. The workload sample above provides separate evidence of uneven work per pair.

#### Reproducing the diagnostic

Run from the repository root on Linux or WSL with Python 3.11+, g++ with OpenMP and the original runner folder. Set `CAPE_PDC_DIR` to the directory containing `pdc_2m_brand.tsv` if it differs from the default below. The [script](diagnostic/work_mix.py) checks the input hash and compiles a temporary helper. The [reference CSV](diagnostic/work_mix.csv) contains the six Fixed rows. Exact random draws can vary across C++ standard library implementations.

```bash
export CAPE_PDC_DIR="${CAPE_PDC_DIR:-../PDC2020-C/runner}"
archive=results/overnight-20261220
(cd "$archive" && sha256sum -c SHA256SUMS)
python3 -B "$archive/diagnostic/work_mix.py" | diff -u "$archive/diagnostic/work_mix.csv" -
```

### Separating scheduling from planning

| Median processing time | Synthetic profiled | PDC profiled | PDC equal |
|---|---:|---:|---:|
| Fixed | 646.6 ms | 48.745 s | 41.502 s |
| GlobalSparse | 667.0 ms | 48.810 s | 41.645 s |
| Original CAPE | 586.1 ms | 48.922 s | 42.855 s |
| CAPE-Cost | 563.8 ms | 48.929 s | 42.388 s |

For each repetition, saving is 100 × (1 − CAPE-Cost time / GlobalSparse time). The median of these paired percentages can differ from a ratio of median times.

| CAPE-Cost median paired saving | Synthetic | PDC |
|---|---:|---:|
| Equal | +14.33% | −1.11% |
| Threads | +19.32% | −0.28% |
| Profiled | +14.29% | −0.08% |

On synthetic data CAPE-Cost won all three profiled comparisons. On PDC it won one of three under equal allocation. The fixed order had the lowest PDC median, very close to GlobalSparse. The large PDC gain is attributable to distributing the work. There is no consistent incremental advantage from local planning on this test.

Fixed and GlobalSparse had equal predicate counts in 23 of 24 PDC rank comparisons. In [equal allocation, repetition 2, desktop](mpi/night-20261220-033147/pdc/raw.csv#L51-L55), GlobalSparse performed 2.014 billion checks in 43.29 s versus 2.375 billion in 41.23 s for Fixed. The outputs agreed. Independent calibration could have changed the global order. The logs omit the coefficients and exact orders, so the cause remains unconfirmed.

## Desktop follow-up

**Single-host MPI.** Splitting the desktop into ranks of four and eight threads gave mixed results. On PDC the best two-rank CAPE-Cost median was 89.42 s with profiling, compared with 87.80 s for one 12-thread rank. On synthetic data thread weighting took 1,208 ms against 1,320 ms for one rank. These are separate controls for the two-host results.

**Frozen-plan replay.** The four new suites produced 432 timed measurements and 72 warm-ups over 12 inputs. Combining them with the earlier desktop seed 1 gives three planner seeds crossed with three data seeds per heterogeneity level. Each cell uses six timed rounds of a frozen plan.

| Planner seed | h=1 data seed 4 | Seed 5 | Seed 6 | Median execution saving vs GlobalSparse |
|---|---:|---:|---:|---:|
| 1 | +19.40% | +28.84% | +18.37% | +19.40% |
| 2 | +14.98% | +16.06% | +17.17% | +16.06% |
| 3 | +14.95% | +15.48% | +17.10% | +15.48% |

At h=1 the median across nine cells was +17.10%. CAPE-Cost selected 21–58 of 1,000 partitions and beat both Fixed and GlobalSparse in every timed round (54/54). The estimated one-use net saving, including the measured planning difference, was positive in all nine cells (+159 to +388 ms). At h=0 it selected zero local plans in all nine cells. The median of the nine cell medians was +0.08% and all nine one-use estimates were negative. Timings within a cell share the same plan. Changes in order and calibration can also affect comparisons across seeds. The additional seeds did not establish a consistent benefit of the confidence margin over costPoint.

**500K category + price.** Median paired total savings relative to GlobalSparse were −0.97% for W1, −0.21% for W2 and −0.42% for W3. CAPE-Cost won 1 of 15 individual comparisons. With this stage included, the desktop grid covers three sizes (100K, 250K and 500K), three blocking keys and three workloads. Each setting contributes one median across five paired repetitions. The separate 1M and 2M scale checks are outside this grid.

| Baseline | Median CAPE-Cost saving across 27 settings | Settings won |
|---|---:|---:|
| GlobalSparse | −1.56% | 5/27 |
| Original CAPE | +4.60% | 20/27 |
| Global | −0.10% | 13/27 |
| costPoint | −0.25% | 12/27 |

The comparable laptop figure supplied in Faizan's report was −1.72% against GlobalSparse with 4/27 wins. That figure was taken from the report and was not independently recomputed here.

**Additional scale check.** The earlier standalone 1M and 2M brand W2 run gave +4.07% (4/5 wins) and −1.93% (2/5) respectively against GlobalSparse. These measurements are separate from the MPI standalone baselines and the 27-setting grid.

The 1M benefit did not persist at 2M. At 2M GlobalSparse also trailed Global by 3.49% in median paired time, winning 2/5 rounds. Plan storage differs between those controls, so the gap may include storage effects as well as timing variation.

## Evidence and recommendation

Use the synthetic replay to establish where selective planning pays, the 27-setting real grid to show its limits, and the MPI results to establish distributed scaling. Keep equal assignment as a primary control. Report all three policies and the calibration boundary. No failed stage requires a rerun.

- [Distributed verification receipt](mpi/night-20261220-033147/FINISHED.json)
- [Synthetic MPI summary](mpi/night-20261220-033147/synthetic/summary.csv) and [rank measurements](mpi/night-20261220-033147/synthetic/raw.csv)
- [PDC MPI summary](mpi/night-20261220-033147/pdc/summary.csv) and [rank measurements](mpi/night-20261220-033147/pdc/raw.csv)
- [Desktop progress log with replay and local MPI run paths](mpi/overnight/progress.log)
- [500K category + price summary](cost/scale-20261220-061823-lt4gnbzk/summary.csv)

- [Standalone 1M and 2M brand W2](cost/scale-20261220-011056-_kj3urz3/summary.csv)
- [Local MPI PDC](mpi/pdc-local-20261220-044514-9u9z9zlh/summary.csv) and [local MPI synthetic](mpi/synthetic-local-20261220-060857-xulhzin7/summary.csv)
- [Replay planner seeds 2 and 3](replay/) and [earlier seed 1](../replay-desktop/)
- [Earlier desktop grid](../desktop-20261219/cost/) and [CAPE-MPI implementation](../../CAPE-MPI/)

## Archive layout

The mpi directory also includes the two preliminary local checks at 03:08 and 03:09. The corresponding full desktop benchmarks started at 04:45 and 06:08. Original machine paths in manifests, logs and completion markers are preserved. Use the final directory name under mpi, replay or cost to find the archived run. The laptop coordinated the distributed stages. The launcher in dual_night.py is specific to this pair of machines.

Dataset files, compiled executables and duplicate launch and build snapshots are excluded. The source files are in this revision. To verify the archived outputs from this directory on Linux or WSL, run `sha256sum -c SHA256SUMS`.
