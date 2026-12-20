# CAPE-ER | Proposal review and manuscript guide

**Working title**  
*When Does Partition-Specific Planning Pay Off in Parallel Entity Blocking?*

**Decision.** Keep the proposal's two scientific questions. Lead with planning-inclusive comparisons of selective and shared plans. Use frozen plans to explain the execution effect, the point-estimate control to assess confidence, and two-host results to test scaling. The most useful distinction is between **work that is expensive** and **work that reordering can avoid**.

This review compares the one-page CS-426 proposal *Confidence-Gated Partition-Adaptive Execution Planning for Parallel Entity Blocking (CAPE-ER)*, supplied as `CAPE-ER_Research_Project_Proposal.pdf` (SHA-256 `06df4453f5ea6641dba6ee0a4f632bec63b229e94ff7498f06f0681ec0b88512`), with the [frozen evidence at 2e8d21a](https://github.com/Fazi5/cape-er/tree/2e8d21a). The [working outline](outline.tex) is separate from the [earlier draft](../main.tex). The research questions organize completed work retrospectively. They were not preregistered.

## 1. What the proposal promised

| Proposal item | Status and evidence | How to write it |
|---|---|---|
| Challenge one plan for all partitions | **Tested.** [HyperBlocker §4.2, p. 312](https://www.vldb.org/pvldb/vol18/p308-xie.pdf#page=5) explicitly reuses one plan. [CAPE-Cost](../../CAPE-Cost/README.md) compares a shared order with local overrides using a common host representation. | Distinguish the paper's tree, the released example and our controlled GlobalSparse baseline. Only the DBLP-ACM adapter runs the external system. |
| Sample each partition and estimate predicate effectiveness and cost | **Changed by design.** Original [PerPart](../../src/cape.cpp) searches each partition containing pairs. CAPE-Cost screens by size and predicted opportunity, schedules large eligible blocks in waves, separates local training and validation, and retains a default order. | Explain why screening avoids spending the pilot everywhere. Distinguish eligible, sampled and adopted counts. A partition can be skipped or sampled and rejected. |
| Deploy only when reliable savings exceed the extra cost | **Partial.** [Admission and continuation](../../CAPE-Cost/src/discovery.hpp) forecast future work. [Adoption](../../CAPE-Cost/src/cost.hpp) compares a lower estimate with 5% of validation baseline work and remaining switch cost. Prior search is sunk. | Never promise a positive measured saving per block. The 3% budget is soft. Independent local validation and a repeated-look adjustment provide a heuristic margin. Total measured comparisons judge actual payback. |
| Determine whether confidence avoids unnecessary optimization | **Tested, incremental advantage unestablished.** Against costPoint, paired total savings on PDC were −0.25% desktop and +0.37% laptop. Synthetic medians were −0.15% and −0.72%. | costPoint shares early stopping and differs at final deployment. Clock budgets can change coverage. Attribute the overall results to the policy as a whole. |
| Compare fixed ordering, one global plan and an optimizer per partition | **Covered in the original implementation.** [R1 reproduction](../../results/repro/repro_DESKTOP-PJKJHSJ_20261219_171549.csv) and [PDC P1](../../results/desktop-20261219/queue/summary.csv) include all three. [Final runner](../../CAPE-Cost/bench.py) omits slow PerPart by default. | Keep one table for the earlier controlled comparisons. The final grid cannot establish a direct CAPE-Cost versus PerPart speedup. AuditSelected is an exploratory reference with a different sampling policy. |
| Real and synthetic data with different partition characteristics | **Delivered and extended.** [Generator](../../CAPE-Cost/gen/gen_synth.py), [PDC builder](../../gen/pdc_build.py), [input inventory](../../results/pdc2020c-inputs.csv) and DBLP-ACM. | Give the nested PDC samples priority over expanded WDC runs. Report the synthetic mixture parameter as the probability of a non-base profile. At zero, partitions still differ in size and sampled values. |
| Execution time, rule evaluations, planning overhead | **Measured with a metric substitution.** The [evaluator](../../CAPE-Cost/src/cape.cpp) counts predicate computations, including per-predicate counters in CPU output. Rule entries are not instrumented. | Name the unit “predicate evaluations.” One rule may trigger multiple tests and a cached predicate can serve multiple rules. Do not relabel this counter as rule evaluations. |
| Consistent blocking output | **Checked within fixed inputs and rules.** CAPE strategies agree on candidate counts, checksums and retained-match counts. The HyperBlocker study checks sorted output IDs against a reference. | Define the pair universe. Distinguish pairs examined from candidates emitted and reference matches retained. A checksum is a compact consistency check. Equal outputs across plans do not recover links excluded by the key. |
| OpenMP and heterogeneous MPI | **Delivered.** [Original R2](../../scripts/run_repro_partner.sh) covers CPU thread scaling. [CAPE-MPI](../../CAPE-MPI/README.md) covers a two-host experiment with three repetitions per layout. | R2 used original CAPE. Two-host results used CAPE-Cost and controls. Separate strategy improvement from parallel speedup. Record the calibration and data-transfer boundary. |
| GPU acceleration if feasible | **Explored.** CUDA arms plus a separate [HyperBlocker study](../../results/hyperblocker-dblp/) on DBLP-ACM. | Distinguish the GPU plan-upload and best-of-five kernel measure from the HyperBlocker run timer. The adapter embeds original CAPE. No local DBLP-ACM plans were deployed. |

## 2. What survives the change of implementation

### A. The baselines originally promised

Original desktop R1, synthetic W1–W3. Each entry is the median percentage saving of **original CAPE** against the indicated comparator. Pair by workload, heterogeneity, seed and repetition, take five-repeat medians, then the median across nine workload/seed combinations. Three seeds vary data and planner together. All 135 paired blocks agreed on output counts and hashes. The label spans four comma-separated fields in the raw file, so parse strategy and timing columns from the right.

| Heterogeneity | Fixed | Global | PerPart |
|---|---:|---:|---:|
| 0 | +63.63% | −2.23% | +66.23% |
| 0.5 | +70.97% | −1.30% | +64.87% |
| 1 | +45.76% | +7.10% | +49.46% |

The large margin over PerPart measures the value of avoiding exhaustive local search. Only the Global column tests the value of departing from an optimized shared order. In the original desktop PDC P1 grid, CAPE won 6/27 against Global with a median of −2.71%. Use this progression to motivate the cost revision. Keep all earlier-build numbers in their own table.

### B. The primary and explanatory results

| Evidence | Desktop | Laptop | Valid inference |
|---|---|---|---|
| CAPE-Cost CPU sweep, h = 0 / 0.5 / 1 | −0.24 / +3.71 / +9.89% | −3.79 / +4.15 / +10.18% | Measured planning plus execution vs GlobalSparse. Each level covers three data seeds × three workloads. |
| PDC CPU grid | −1.56%, 5/27 wins | −1.72%, 4/27 wins | Median across 27 settings on each host. Same nested product samples. |
| PDC CPU grid vs original CAPE in the same build | +4.60%, 20/27 | +5.76%, 22/27 | The revision generally reduces cost relative to the initial gate, yet still trails the shared control. |
| Frozen W2, h = 1 | +17.10%, 54/54 across nine cells | +20.83%, 18/18 across three cells | Execution only. Restrict the cross-machine comparison to planner seed 1, for which desktop gives +19.40%. |
| Frozen W2, h = 0 | +0.08%, zero local overrides across nine cells | Zero overrides on the seed-1 subset | Discovery still costs time. All nine desktop estimated one-use net values are negative here and positive at h = 1. |
| Frozen PDC A / B / C | +0.53 / −0.99 / +1.11% | −0.64 / −0.17 / +1.01% | A = 250K category + brand, B = 500K brand, C = 250K category + price. All six medians fall within their identical-plan control ranges. No equivalence test. |
| Desktop-only extensions | 1M +4.07%, 2M −1.93% | No matched standalone sweep | Brand W2, five pairs of timings each. The improvement at 1M did not persist. |

The 17.10% result and the 9.89% result differ in **both timing boundary and workload coverage**. Subtracting them does not measure planning overhead. Use the paired planning and execution components from the same blocks for F4.

### C. A useful result even when the headline is negative

Six decision audits recorded 86 and 80 adopted overrides on desktop B and C, 105 and 79 on laptop B and C, and none on A. All 350 adoptions scored positively on the audit's cost model. They are decisions across runs on overlapping data, not 350 independent wall-time wins. The audit samples separately above 20,000 pairs and enumerates smaller partitions. It shares the calibrated model.

| Modeled gross work saved, 100 × realized_model_ms / global_model_ms | A | B | C |
|---|---:|---:|---:|
| Desktop | 0.00% | 0.65% | 0.45% |
| Laptop | 0.00% | 1.03% | 0.49% |

This supports a limited opportunity under the fitted model. Model error remains possible. In the [PDC MPI exception](../../results/overnight-20261220/mpi/night-20261220-033147/pdc/raw.csv#L51-L55), GlobalSparse performed about 15% fewer checks than Fixed yet took about 5% longer. Calibration coefficients and exact order were not logged.

### D. Scheduling addresses a different question

- **Within a host.** Original desktop CAPE R2, W2, h = 0.5, seed 1. Median time fell from 4,924.11 ms to 595.613 ms at 12 threads, giving 8.27× versus one thread. Five repetitions per team size. Do not assign this speedup to CAPE-Cost.
- **Across hosts.** [CAPE-MPI](../../CAPE-MPI/driver.cpp) used CPU ranks, replicated inputs, local predicate calibration, a full-input global sample and local draws from owned slices. It ran pair-count `lpt+split`. The earlier MPI design discussed cost-based assignment, broadcast costs and 500K → 1M. Those details were absent from the original one-page proposal. The measured transfer is 1M → 2M on overlapping samples.
- **Policy choice.** Report profiled weights for both workloads. CAPE-Cost reached 1.82× and 1.51× against its faster standalone host. Equal splitting reached 1.75× on PDC. State all three policies and three individual timings. One synthetic profiled run reached 738 ms. MPI processing includes assignment, planning, execution and reduction. Exclude initial replication, startup, loading, training and calibration.
- **Post-hoc diagnostic.** Under Fixed, the laptop had 54.4% of PDC pairs and an estimated 66.7% of title edit-distance cells. It took 65.8% of its own standalone execution time. This ratio is not a fraction of MPI elapsed time. The sum of the two normalized times ranged from 0.997 to 1.009 across 12 median-based comparisons. Opposing machine effects can cancel. The [reconstruction](../../results/overnight-20261220/diagnostic/work_mix.py) establishes a difference in one predicate's work, without timing every partition.

### E. What the HyperBlocker comparison shows

The [published method](https://www.vldb.org/pvldb/vol18/p308-xie.pdf) motivates the question. The [public source at 8f50c31](https://github.com/SICS-Fundamental-Research-Center/HyperBlocker/tree/8f50c31e0a5b796624b9c709e623e503c8aee968) and [recorded adapter metadata](../../results/hyperblocker-dblp/meta.json) define the experiment. The released example's equality-first ordering and the paper's scored tree are different baselines. HB-Original, HB-Global and HB-CAPE share the study harness and safety fixes. An untouched upstream CLI check covers the bounded subset only.

For full DBLP-ACM at eight requested buckets, six active tasks, 18 paired blocks per GPU, year equality stays first. HB-Global chooses authors before title. Against HB-Original, median paired **run-time** savings were +23.09% desktop and +26.14% laptop. HB-CAPE against HB-Global gave +0.05% and −0.19%, with zero adopted local plans. This is evidence for global ordering in this integration. The sample search used the original CAPE gate. Do not claim a CAPE-Cost improvement over published HyperBlocker results.

## 3. Manuscript structure and figure handoff

The [editable outline](outline.tex) uses a single-column review layout. The existing Elsevier-style source and its figures stay intact. Transfer the reviewed sections to the submission template once the target format is settled. The section order below separates the two original research questions from the engineering question. The suggested allocations concern main text, excluding figures, tables and references.

| Outline | Share | Argument and required evidence |
|---|---:|---|
| §1 Introduction | 10% | Start with two similarly sized blocks whose work differs. Ask when reordering pays, what confidence adds and how the implementation scales. State the real-data limitation in the abstract. |
| §2 Background and formulation | 10% | Relate execution trees to short-circuit rules and predicate reuse. Explain why order preserves pure Boolean decisions. Compare [adaptive filter ordering](https://doi.org/10.1145/1007568.1007615) with per-block choice. Use [PDC2020-C](https://webdatacommons.org/largescaleproductcorpus/wdc-products/index.html) and [WDC-24](https://webdatacommons.org/largescaleproductcorpus/wdc-products/categorization/) as different data resources. |
| §3 Selective planning | 15% | Show the sequence from original CAPE to budgeted local search. Include the admission, budget, paired lower estimate, growth and fallback rules. State the timing assumptions behind modeling. |
| §4 Implementation and protocol | 15% | Specify W1–W3, blocking keys, processor configurations, counters, seeds, pairing, hash checks, and which timer belongs to each experiment. |
| §5 RQ1 and RQ2 | 22% | Start with cost-inclusive comparisons and the earlier three-baseline table. Use replay to separate execution from discovery. Test the incremental contribution of the confidence margin. |
| §6 Mechanism and RQ3 | 15% | Show the small modeled opportunity on products, separate OpenMP and MPI scaling, then explain the sample of assigned work. |
| §7 External evaluation and threats | 10% | Address DBLP-ACM and CUDA independently. Discuss shared samples, timing variability, calibration, post-hoc analyses and limits of generalization. |
| §8 Conclusion | 3% | Answer each question in one sentence. Propose estimated-work scheduling as a future comparison. |

### Figure contract for the consolidated package

Save vector PDF exports under `paper/revision/figures/` using the names below, or change the first argument of each `\plotplace` in the outline. Source IDs track the agreed deliverables. The paper numbers rendered figures in reading order. Each colored callout is replaced automatically when its PDF exists. Set `\outlinefalse` in place of `\outlinetrue` to remove the review page breaks after insertion.

| Incoming PDF | Placement | Required comparison and verification |
|---|---|---|
| `01-heterogeneity.pdf` | §5.1 | Planning-inclusive savings vs GlobalSparse, by h, workload and host. Include CAPE and ablations. Use the same zero line. |
| `02-replay.pdf` | §5.2 | Show six rounds per frozen plan, control ranges and nine desktop vs three laptop seed cells per synthetic level. Keep A/B/C visible. |
| `03-real-grid.pdf` | §5.1 | Both 27-setting grids. Mark zero local plans in all five repetitions separately from mixed adoption. Keep the two standalone scale checks outside the grid. |
| `04-planning.pdf` | §6 | Compare paired extra planning and execution saving in ms, include rejected work, and compute net within repetition. Do not sum overlapping worker times. |
| `05-scaling.pdf` | §6.2 | Profiled, threads and equal, two workloads, three repeats, faster same-strategy host baseline. Do not compare speedup to change of strategy. |
| `06-work-mix.pdf` | §6.2 | Fixed only. Pair fraction, estimated title edit-distance work fraction and per-host normalized execution. Draws are 300K per rank and policy. |
| `07-hyperblocker.pdf` | §7.1 | Paired run time per GPU, eight buckets primary, one and 32 sensitivity, bounded stock check separate. |
| Master claim table | Supplement | For each number record commit, path, file SHA-256, filter, strategy, baseline, metric, pairing key, aggregation, unit, sample count and figure panel. |

### Evidence map and checks before submission

- [Legacy reproduction](../../results/repro/) and [PDC P1](../../results/desktop-20261219/queue/) supply original baselines and the OpenMP control.
- [Desktop CPU/GPU runs](../../results/desktop-20261219/cost/) plus [500K category + price and the scale extension](../../results/overnight-20261220/cost/) and [laptop runs](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/cape-cost) supply the final grid. Filter by suite first. GPU folders also contain CPU references that would otherwise duplicate settings.
- [Desktop seed 1](../../results/replay-desktop/), [desktop seeds 2 and 3](../../results/overnight-20261220/replay/) and [laptop seed 1](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/replay) supply replay. Exclude repeat zero. Use a median of within-cell medians.
- [Two-host runs](../../results/overnight-20261220/mpi/night-20261220-033147/) and [post-hoc diagnostic](../../results/overnight-20261220/diagnostic/) supply scheduling results. Count global timing once per launch. [Desktop HyperBlocker](../../results/hyperblocker-dblp/paired.csv) and [laptop HyperBlocker](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/hyperblocker-dblp) are a different executable and timer.
- Move legacy WDC amplification, parameter sweeps, single-host MPI controls and detailed ablations to the supplement. The earlier abstract's peak speedups, run-count headline and generic confidence claim need replacing. The earlier MPI description uses a different scheduler. Keep only checked definitions, rule thresholds and references from that draft.
- Use the [runner's exact rule definitions](../../CAPE-Cost/bench.py) for the appendix and [source thresholds](../../CAPE-Cost/src/cape.cpp) for the predicate table. CUDA uses planning, upload and the best of five timed kernels. There are nine desktop and six laptop category-and-brand GPU settings. Restrict matched GPU comparisons to 100K and 250K.
- The draft bibliography is a starting set. Complete the related-work comparison and venue formatting before submission. Keep the analysis overlay's checksum and the safety fixes documented. The third-party patch and data files are outside the Git archive, so commit hashes alone cannot rebuild every input and adapter.

### Build the working outline

Run twice in `paper/revision/` with a current TeX installation. Build outputs can go into a temporary folder. The source compiles without plot files or a bibliography tool.

```bash
pdflatex -interaction=nonstopmode -halt-on-error outline.tex
pdflatex -interaction=nonstopmode -halt-on-error outline.tex
```
