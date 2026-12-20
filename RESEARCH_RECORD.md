# CAPE-ER research record

**Confidence-Gated Partition-Adaptive Execution Planning for Parallel Entity Blocking**  
CS-426 · Air University · M. Muhib Khan and M. Faizan Mahdi  
**Evidence cutoff** — 20 December 2026, through [commit 2e8d21a](https://github.com/Fazi5/cape-er/tree/2e8d21a2bc549511b6a9392d7c2e3f1425c3dff5). Includes the desktop, the laptop, both generations of MPI experiments, the separate HyperBlocker study and the subsequent manuscript plan. Dates and clock times below follow the experiment files. They are not a synchronized trace of both computers.

> **The main result.** A selective planner can save substantial time when different partitions favor different predicate orders. On deliberately heterogeneous synthetic workloads, CAPE-Cost reduced planning plus execution time by about 10% on each computer. On 27 real product settings it was typically about 1.6–1.7% slower than a shared plan. Removing discovery time did not uncover a consistent real-data advantage. The evidence supports selective planning under specific conditions. The extra value of the confidence margin remains unestablished.

**How to use this record.** Sections 1–4 recover the research question, provenance, methods and first audit. Sections 5–13 follow the experiments and explain the changes of direction. Sections 14–16 preserve the corrections, archive checks, paper structure and remaining work. The tables retain losses, mixed results, zero-adoption cases and the slower MPI repeat. For individual repetitions, the raw archives referenced beside each table remain authoritative. This document is a synthesis of existing work. No experiments were rerun to create it.

## Contents

1. [Questions and final answers](#1-questions-and-final-answers)
2. [Chronology and provenance](#2-chronology-and-provenance)
3. [What the systems compute](#3-what-the-systems-compute)
4. [Original audit and early evidence](#4-original-audit-and-early-evidence)
5. [Reproduction and first two-computer study](#5-reproduction-and-first-two-computer-study)
6. [Moving from WDC Products to PDC2020-C](#6-moving-from-wdc-products-to-pdc2020-c)
7. [HyperBlocker baseline and integration](#7-hyperblocker-baseline-and-integration)
8. [Original PDC queue and planning failures](#8-original-pdc-queue-and-planning-failures)
9. [Design of CAPE-Cost](#9-design-of-cape-cost)
10. [CAPE-Cost results on both machines](#10-cape-cost-results-on-both-machines)
11. [Frozen-plan replay](#11-frozen-plan-replay)
12. [CAPE-MPI and the overnight run](#12-cape-mpi-and-the-overnight-run)
13. [Resolving the scheduling discrepancy](#13-resolving-the-scheduling-discrepancy)
14. [Corrections and limits of the evidence](#14-corrections-and-limits-of-the-evidence)
15. [Evidence inventory and reproduction notes](#15-evidence-inventory-and-reproduction-notes)
16. [Paper structure and handoff](#16-paper-structure-and-handoff)

## 1. Questions and final answers

### 1.1 Starting point

The one-page proposal, `CAPE-ER_Research_Project_Proposal.pdf`, asked whether all partitions should use the same execution plan and whether a confidence test could prevent unprofitable optimization. Its SHA-256 is `06df4453f5ea6641dba6ee0a4f632bec63b229e94ff7498f06f0681ec0b88512`. The review prioritized research evidence over marks. No assessment rubric was used to decide the conclusions.

[HyperBlocker, section 4.2, p. 312](https://www.vldb.org/pvldb/vol18/p308-xie.pdf#page=5) motivated the common-plan question. A conjunction can fail after its first cheap predicate or after several expensive ones. Which order works best depends on the distribution of the records that actually reach each test. If that distribution changes between blocks, one order might waste work. Finding a better order also costs time. Both effects must be measured in the same comparison.

The early working hypotheses were that CAPE improves upon a global plan on varied data, that a confidence gate beats simpler policies, and that a capacity-aware scheduler helps across heterogeneous computers. The paper now presents these as research questions. They organize completed work retrospectively. They were never preregistered. The replay directory names H0 and H1 refer to synthetic heterogeneity values, unrelated to statistical null and alternative tests.

### 1.2 Decisions supported by the final evidence

| Question | Desktop (D) or first comparison | Laptop (L) or second comparison | Interpretation |
| --- | --- | --- | --- |
| RQ1. When does specialization pay for itself? | h = 0 / 0.5 / 1 gave −0.24 / +3.71 / +9.89% | −3.79 / +4.15 / +10.18% | Savings include planning, relative to GlobalSparse. The direction replicates. The low-heterogeneity penalty differs. |
| Does it pay on real PDC2020-C? | −1.56%, 5/27 positive settings | −1.72%, 4/27 | Both grids include 500K category + price. No consistent advantage. |
| Does a faster executor exist once a plan is available? | W2 h = 1, +17.10% across nine seed combinations, 54/54 rounds won | +20.83% across three seed combinations, 18/18 won | Strong execution-only effect on the synthetic positive control. The three real replay cases cluster around zero. |
| RQ2. Does the final confidence margin improve over costPoint? | −0.15% synthetic, −0.25% PDC | −0.72% synthetic, +0.37% PDC | No reliable incremental advantage from the final margin. Search, screening and budgeting are joint changes. |
| RQ3. Can the same strategy scale across two machines? | D + L profiled synthetic, 563.80 ms, 1.82× | D + L profiled PDC, 48.929 s, 1.51× | Each speedup uses the faster standalone CAPE-Cost host. Equal weights reached 1.75× on PDC. Both outcomes use both hosts. |
| Does the external baseline support local planning? | HB-Global vs HB-Original +23.09%, HB-CAPE vs HB-Global +0.05% | +26.14% and −0.19% | Full DBLP-ACM, eight requested buckets. Zero local plans. Evidence for global ordering in this harness. |

The central distinction is between **expensive work** and **avoidable work**. Long strings can make two partitions with the same pair count cost very different amounts. That difference matters to a scheduler, even if both partitions favor the same predicate order. Adaptive planning needs a second condition. An alternative order must avoid enough of that work to recover discovery and deployment time.

### 1.3 Proposal against delivery

| Original intention | What was delivered | Qualification to preserve |
| --- | --- | --- |
| Compare shared and partition-specific plans | Fixed, Global, PerPart, original CAPE, simpler rules, revised CAPE-Cost and a common-storage baseline | PerPart is in the original study. The default final grid omits it. |
| Use a sample to estimate local predicate cost and effectiveness | Global calibration plus partition sampling, an opportunity screen, progressive search and validation | Eligibility, sampling, adoption and benefit are four separate outcomes. |
| Accept a local plan only when worthwhile | Modeled gain tests and a soft discovery budget | Forecasts can be wrong. Rejected work is still paid. No per-block wall-time guarantee. |
| Evaluate confidence | Pilot, Size, holdout, point-estimate controls, ablations, audits and replay | The revised policy often improved over the original. The final confidence margin alone did not establish a win. |
| Measure execution, planning, rule evaluations and consistency | Timers, predicate counters, candidate counts, output checksums and reference matches | The instrumented unit is a predicate evaluation. Rule entries are not counted. |
| Parallel CPU and heterogeneous distributed execution | OpenMP scaling, local MPI checks, two generations of two-PC experiments and an assignment diagnostic | Replicated input, CPU-only CAPE-MPI, two machines. Deployment costs have a separate boundary. |
| GPU exploration | CUDA controls and an external DBLP-ACM adapter on two GPUs | These have different data, timers, implementations and comparison questions. |
| Synthetic and real workloads | Controlled profiles, early WDC Products, nested PDC2020-C and DBLP-ACM | Real product evidence is mixed to negative. Results concern a fixed blocking task, without a downstream matcher. |

## 2. Chronology and provenance

### 2.1 Version ledger

Read the dates of runs separately from the dates of commits. Some commits archived several earlier runs at once. The December 2 batches predate the December 19–20 repository sequence. The last code and diagnostic revision on the desktop was `85be317`. The next archived tree, `2e8d21a`, adds the laptop results. This record uses that tree directly, so a desktop checkout one commit behind can still be reconciled with it.

| Order | Git revision | Transition and evidence |
| ---: | --- | --- |
| 1 | [2683402](https://github.com/Fazi5/cape-er/commit/2683402) | Imported the earlier CAPE-ER implementation, paper draft and results. Established the historical baseline. |
| 2 | [5622220](https://github.com/Fazi5/cape-er/commit/5622220) | Preserved LF endings for scripts and code to keep WSL execution reproducible. |
| 3 | [3d82b09](https://github.com/Fazi5/cape-er/commit/3d82b09) | Added Pilot, Size, CAPE-H, the reproduction workflow, E14 and E14b, and preparation for transfer testing. |
| 4 | [4b374a3](https://github.com/Fazi5/cape-er/commit/4b374a3) | Added PDC2020-C builder and runner. The desktop partner reproduction used this generation of code. |
| 5 | [e977052](https://github.com/Fazi5/cape-er/commit/e977052) | Preserved E14c results for earlier two-PC weights on other inputs. |
| 6 | [f36eefd](https://github.com/Fazi5/cape-er/commit/f36eefd) | Added PDC phase selection and associated E14c reporting. |
| 7 | [e7ccde6](https://github.com/Fazi5/cape-er/commit/e7ccde6) | Recorded desktop reproduction, external benchmark findings and PDC input inventory. Frozen parent for the revised planner. |
| 8 | [41b5fce](https://github.com/Fazi5/cape-er/commit/41b5fce) | Added isolated CAPE-Cost and its benchmark driver without changing the live original queue. |
| 9 | [59f43bc](https://github.com/Fazi5/cape-er/commit/59f43bc) | Preserved original desktop PDC, the first 24 CAPE-Cost real settings, synthetic, audit and GPU observations. |
| 10 | [1dbd629](https://github.com/Fazi5/cape-er/commit/1dbd629) | Added separate CPU plan replay to measure execution after planning. |
| 11 | [45b80d0](https://github.com/Fazi5/cape-er/commit/45b80d0) | Archived desktop planner-seed-1 replay and findings. This was the partner replication reference. |
| 12 | [072364a](https://github.com/Fazi5/cape-er/commit/072364a) | Added CAPE-MPI, overnight evidence, standalone scale extension, local controls, extra replay seeds and remaining desktop real settings. |
| 13 | [85be317](https://github.com/Fazi5/cape-er/commit/85be317) | Added fixed-order work-mix reconstruction and corrected the initial interpretation of PDC scheduling. |
| 14 | [2e8d21a](https://github.com/Fazi5/cape-er/commit/2e8d21a) | Added Faizan’s HyperBlocker, CAPE-Cost and replay package. The archive contains 690 listed files plus the checksum list. |

### 2.2 How the work was separated

| Location | Role |
| --- | --- |
| [src](src/), [gen](gen/), [scripts](scripts/), [multinode](multinode/) | Original CPU, CUDA, MPI, data preparation, reproduction and early two-host workflow. |
| [CAPE-Cost](CAPE-Cost/) | Standalone planning revision copied from `e7ccde670a2d2939bab2e174c2c18da6f9271973`. Starting source hashes are in [baseline.sha256](CAPE-Cost/baseline.sha256). |
| [CAPE-Replay](CAPE-Replay/) | Separate frozen-plan experiment. Reuses the planner and executor with a controlled replay protocol. |
| [CAPE-MPI](CAPE-MPI/) | Isolated distributed adapter, validation, single-host and two-host queue drivers. |
| [results](results/) | Preserved observations. Each generation has a distinct directory or file prefix. |
| [paper](paper/) | Historical source, compiled draft and writing notes. The local `paper/revision/` working outline is separate from the archived draft. |
| `C:\Work\PDC\HyperBlocker-audit` | External pinned source and controlled study harness, kept outside the original implementation. |
| `C:\Work\PDC\PDC2020-C` and `C:\Work\PDC\PDC-desktop` | Source corpus, preparation products, intermediate scripts, queue logs and the original gate review. These sibling folders are machine-local. |

**Operational choices.** Preserve the earlier working implementation, data and measurements. Stage copies and compile in Linux for each new experiment. Give each run its own directory. Validate before using results. Separate data transfer from timed execution and avoid concurrent CPU, GPU, install or heavy I/O tasks on the hosts. Keep the original student Git identities. Review exact paths before staging because line-ending changes can appear as unrelated modifications. The laptop results were packaged separately from a working checkout that also contained a power-saver test and apparent line-ending changes.

### 2.3 Machines and environment

| Item | D — Muhib’s desktop | L — Faizan’s laptop |
| --- | --- | --- |
| CPU | Ryzen 5 5600X, 6 cores, 12 logical threads | Core i7-13650HX, hybrid cores, 20 logical threads |
| GPU | GeForce RTX 4070, 12 GB | GeForce RTX 4050 Laptop GPU, 6 GB |
| Execution | Windows host, Ubuntu under WSL2, about 7.7 GiB visible in the desktop environment | Windows host, Ubuntu under WSL2, about 15 GiB visible, AC power and Best performance reported for replication |
| Typical CPU team | 12 threads | 20 threads |
| Roots | `/mnt/c/Work/PDC` | `/mnt/c/programs/PDC` and a Linux staging checkout under `~/hb-replica` |

The recorded modern toolchain includes GCC 15.2, CUDA 13.3.73, NVIDIA drivers 621.47 on D and 617.71 on L in the HyperBlocker replication and SM 89 builds. The desktop environment identifies Ubuntu 26.04.1 and Open MPI 5.0.10. Use the individual manifests for exact compiler flags, available memory and machine state. A machine label alone does not establish identical clocks, power limits, cache state or software setup across all dates. In particular, a 20-to-12 thread ratio is a weak hardware capacity model.

## 3. What the systems compute

### 3.1 Pair universe and outputs

For a product block with n records the engine examines n(n−1)/2 unordered pairs. Sum that expression across blocks to obtain the work universe. A blocking key decides which pairs can ever be examined. A rule set then decides which examined pairs become candidates. DBLP-ACM instead compares disjoint left and right sources within compatible tasks. Its pair counts use products of task-side sizes.

- **Pairs** are inputs to the rule evaluator. Some generator logs call them `candidate_pairs`. This record separates them from the candidates that survive.
- **Candidates** are pairs emitted by the Boolean rules. They are not all true matches.
- **Reference matches retained**, or TP in these tables, are emitted pairs sharing a reference identity or matching a reference link. PDC cluster IDs are an operational reference.
- **Key retention** is reference links inside the blocking key divided by all reference links. **Conditional completeness** is retained matches divided by links inside the key. **Overall completeness** is retained matches divided by all reference links. Where defined, overall completeness is the product of the other two fractions.
- **Order invariance** means the same candidate result is expected when only evaluation order changes. CAPE checks counts, candidate hashes and, where available, retained matches. The HyperBlocker study also compares sorted IDs against a reference. No hash check establishes the quality of the underlying labels.

### 3.2 Predicates, rules and ordering

The [CPU evaluator](CAPE-Cost/src/cape.cpp) and [benchmark definitions](CAPE-Cost/bench.py) define the following predicates. The numeric IDs matter for reconstructing a saved plan.

| ID | Predicate | Pass condition |
| ---: | --- | --- |
| 0 | Brand equality | Brand values equal |
| 1 | Category equality | Category values equal |
| 2 | Relative price proximity | Absolute difference ≤ 0.10 × the larger price |
| 3 | Title token Jaccard | At least 0.50 |
| 4 | Description token Jaccard | At least 0.30 |
| 5 | Model string normalized edit similarity | At least 0.75 |
| 6 | Title string normalized edit similarity | At least 0.70 |

The similarity for edit distance is 1 − distance / maximum string length, with an explicit empty-string case. The fixed rule order is given below. Each parenthesis is a conjunction. The evaluator accepts when any conjunction passes.

| Workload | Declared order by predicate ID |
| --- | --- |
| W1 | (0 ∧ 3) ∨ (2 ∧ 5 ∧ 1) ∨ (3 ∧ 4 ∧ 5) ∨ (4 ∧ 6 ∧ 2) |
| W2 | (3 ∧ 4 ∧ 5) ∨ (0 ∧ 1 ∧ 4) ∨ (2 ∧ 5 ∧ 6) |
| W3 | (3 ∧ 4 ∧ 5 ∧ 0) ∨ (4 ∧ 5 ∧ 2) ∨ (3 ∧ 6 ∧ 1) |

Early failure can skip a conjunction’s remaining tests. A successful rule can skip later rules. A predicate computed once for a pair can be reused. Consequently, counting calls treats a brand comparison and a long title edit distance as equal units even though the latter may require thousands of dynamic-programming cells. Fewer calls can coincide with more elapsed time. The model uses calibrated rates and proxies such as token counts and products of string lengths to estimate work.

### 3.3 Comparisons and timing contracts

Throughout, **positive savings mean the tested method was faster**. For reference time B and tested time X in the same repetition, saved percent = 100 × (B − X) / B. Speedup = B / X. A 20% time saving equals 1.25× speedup. Negative values below −100% are possible for slow exhaustive methods.

| Family | Count once | What the number can answer |
| --- | --- | --- |
| Original CPU and CAPE-Cost CPU | Planning + execution in the corresponding build | Did the strategy recover planning in one use? Timing instrumentation changed across builds. |
| CAPE-Cost GPU | Host planning + plan upload + best of five timed kernels | How did planners compare under this device protocol? Input loading and full process setup are outside it. |
| Original GPU batches | Read kernel, planning, calibration and upload separately | The old best-kernel speedups do not include every deployment cost. |
| Frozen replay | Execution in the same timed round, excluding warm-up and discovery | Does the chosen plan run faster? One-use net and reuse are projections from a separate build. |
| HyperBlocker | Harness run timer, including partitioning, planning, transfers, kernel and output | How do three orders compare in the same external adapter? Startup and separate calibration are excluded. |
| Early distributed study | Earlier reported wall phases in E14 series | Historical scheduler comparison, with a narrower timer than CAPE-MPI. |
| Final CAPE-MPI | One assignment charge + synchronized planning, execution and output reduction | How does the same method scale after staging? Startup, loading, model calibration and profile training remain separate. |

Pair observations **before** aggregating. Unless a table states otherwise, compute a median of paired savings within each workload, input and seed cell, then a median of those cells for a family. A positive cell counts as one setting win. A round win means that one paired round favored the method. These counts have different denominators. Independent medians of times or components generally do not reconstruct the median paired saving. Each real setting receives equal weight regardless of runtime. Timing repetitions on the same input, plans, machines or nested samples are correlated.

## 4. Original audit and early evidence

### 4.1 Why reproduction came first

The project began with an existing [draft](paper/main.tex), [findings](results/findings.md), plotting scripts, binaries and December 2 CSVs. The question was whether those claims justified going straight to a heterogeneous two-machine run. The decision was to reproduce the core comparisons on the desktop, check the result signature, then interpret distributed improvements separately. Repeating every historical job would have spent time on configurations that could not answer the main question.

The pre-run inspection found machine-specific paths, executable and line-ending risks, dependencies between generation and batch scripts, and an environment that needed WSL tools checked before rebuilding. Saved binaries were insufficient to establish provenance. The safer route was to build from a frozen source copy, record compiler and hardware details, generate or verify data, begin with a known output, and count failed invocations as well as mismatches. A Linux-side working directory also reduced file-system interference during compilation and staging.

The original data audit covered ten result CSVs, 1,022 strategy observations and 216 comparison groups. The draft’s 926-row number leaves out 96 observations in a suspect MPI batch. The difference is explicable only with the exclusion disclosed. Candidate counts and hashes agreed within the original comparisons. Of 68 paired CPU/GPU comparisons, 25 had different predicate counts. Devices can choose different orders while retaining the same output. These records are observations across methods and configurations, far fewer independent tests. Removing the suspect batch leaves 192 groups. The ten files contained 70 distinct candidate hashes. E5 launched strategies individually, so in-process self-checks alone were insufficient. Cross-invocation comparisons were necessary.

The historical experiment numbers also identify changes of backend. E6 tested MPI rank and thread layouts, E7 assignment policies and unequal rank teams, and the b variants added splitting. E8 compared CPU and GPU, E9 varied problem scale, and E10 used device-cost calibration. E11 evaluated WDC on CPU, E12 WDC ×10 on GPU and E13 WDC ×10 with local MPI. E14 had a runner but no two-host result at the original audit. That evidence arrived later.

### 4.2 Reconstructing the legacy claims

| Historical experiment | Observation | Audit decision |
| --- | --- | --- |
| Quick check and E2 heterogeneity | At h = 1, original CAPE vs Global gave +8.96% W1, +18.91% W2 and −2.17% W3. At h = 0 the penalty was about 1.97–3.87%. | A promising workload-dependent effect. W3 already contradicted a universal advantage. |
| E3 OpenMP | Peak original CAPE speedup reported at 20 threads was 14.09× in a single configuration. | Keep as an early observation. Use repeated R2 for scaling and distinguish the hardware. |
| E4a scale | W2 at h = 1, 288,954,498 pairs, Global 4,104.15 ms and CAPE 3,190.25 ms, +22.27%. At roughly 1.156 billion pairs CAPE saved 19.35% vs Global but only 1.18% vs PerPart. | Large blocks can amortize even widespread search. Which baseline is used changes the apparent contribution. |
| E2 and E4b overhead | Against PerPart the observed saving in selected moderate cases was about 41.8–84.36%. | This is evidence for avoiding search on many blocks. It does not quantify the benefit over a well-chosen common plan. |
| E5 sensitivity | High-heterogeneity savings about 14.89–19.21%. Low-heterogeneity outcomes −5.93 to +1.46%. | Some sample-setting changes also affect Global. Avoid treating the curve as a clean one-variable confidence test. |
| Early single-host MPI | Whole partitions at 20 ranks took 5,358.4 ms. The first split run took 13,573.5 ms with imbalance near 20. A subsequent split run took 980.22 ms. | The later 5.47× is a comparison to the poor 20-rank whole-partition layout. The one-rank 20-thread time was 764.17 ms. No two-host claim follows. |
| Early CUDA | Selected kernel-only speedups were 6.01–19.88× from small repeat counts. W2 h = 1 had a reported 97.18 ms phase against another 117.45 ms of upload. In a W2 h = 0.5 comparison, 69.39 ms exceeded Fixed at 49.19 ms. | Preserve the timer label and the slower cases. Device calibration and data movement matter. A best kernel is insufficient for a deployment claim. |

The suspect [01:26 split batch](results/batch3b_20261202_0126.csv) remains archived beside the [whole-partition batch](results/batch3_20261202_0118.csv) and [01:37 split rerun](results/batch3b_20261202_0137.csv). Do not pool them. An anomalous timing or imbalance merits investigation even with a correct output hash. Other original sources are [quick](results/quick_20261202_0032.csv), [batch 2](results/batch2_20261202_0059.csv), [batch 4](results/batch4_20261202_0147.csv), [batch 5](results/batch5_20261202_0200.csv), [batch 6](results/batch6_20261202_0207.csv), [batch 6 GPU](results/batch6gpu_20261202_0215.csv), [batch 6 MPI](results/batch6mpi_20261202_0215.csv) and the [GPU cost log](results/gpu_cost_log.txt).

The old 20-rank whole and split runs also incurred about 235.38 and 242.23 ms of assignment, respectively, outside their wall field. E13’s four-rank WDC ×10 result was 366.16 ms before about 157.07 ms of assignment, compared with a separate CPU mean of 365.35 ms. The earlier GPU W1 WDC result took 56.53 ms for CAPE and 46.07 ms for Global despite no local plan. These are practical examples of why the later methodology separated assignment, execution and adoption.

### 4.3 The first real product data

The original [WDC conversion](gen/wdc_convert.py) deduplicated four archives to 10,422 offers in 1,600 entities. The key produced 1,151 blocks and 355,182 examined pairs. Of 42,601 known same-entity links, 14,927 survived the key, or 35.04%. Missing attributes and proxies matter here, including the currency-derived category and a title-derived model field.

| Early real workload | Candidates | Conditional completeness | Overall completeness, approximate | CAPE vs Global |
| --- | ---: | ---: | ---: | ---: |
| W1 | 14,781 | 38.929% | 13.64% | +5.17% |
| W2 | 13,143 | 10.277% | 3.60% | −7.32% |
| W3 | 5,030 | 9.332% | 3.27% | −5.88% |

The ×5 and ×10 variants introduced perturbed copies. At ×10, W1 conditional completeness of 44.85% corresponded to about 18.61% overall. Expansion provided a stress workload but also changed the population and relatedness of records. The larger row count did not create new independent observations of natural heterogeneity. This was the reason to obtain a genuinely larger product corpus and vary real blocking keys. See the [conversion log](results/wdc_convert_log.txt).

The pre-run audit independently reconstructed the unexpanded pairs and rules. The candidate checksums were `e6f8ecab84c5603f` for W1, `d7c63948ddb3f376` for W2 and `9381ce343fa00649` for W3. The largest original block held 272 offers. The original conversion used a brand or title-head key. The ×10 reference denominator was 1,961,690 within-block links out of 4,729,090 overall under the copy policy. The noisy expansions were not independently regenerated in that audit.

CAPE was slower than Global in eight of nine workload/scale means on WDC, with ×10 overhead around 4.79–5.04% and W1 ×5 overhead reaching 15.00%. The 68.97–94.31% savings against PerPart showed the cost of optimizing every partition. The original [WDC Products](https://webdatacommons.org/largescaleproductcorpus/wdc-products/) archive fingerprints from that audit are preserved below.

| Archive | SHA-256 |
| --- | --- |
| `20multi.zip` | `e30a9d3086ea4a16decec74e29746c98fec203986096748c7e1a055ab3324450` |
| `50multi.zip` | `fed08b5543e746e19df545903b4dd573755ad580f8363ca9ba7954aedc69539f` |
| `80multi.zip` | `5385e2491e82c7f6c208d8eac7ec777a4a44180769f3a339c99803ff2b068981` |
| `val_multi.zip` | `e8be513aa680101951eed0507cfaee6b1c2c92d10ec10170bb39aeac61e92377` |

### 4.4 What changed after the review

1. Add cheap explanations for a possible gain. Pilot tests a single small sample without sequential gating. Size asks whether spending effort only on sufficiently large partitions already works.
2. Add independent local validation in CAPE-H and a separate decision audit. Reusing the same sample to find and assess a plan can favor that plan.
3. Compare predicted Global execution time with measured serial time. A model can rank plans usefully and still misestimate the time available to fund planning.
4. Keep the replicated-data two-PC approach within the available time. Measure what fits the implementation and disclose the cost of getting inputs ready. A coordinator that transmits data was left as future work.
5. Move from listing parallel backends to testing three questions. A speedup from adding hardware and a speedup from changing a plan are independent comparisons.

## 5. Reproduction and first two-computer study

### 5.1 Original planner and baselines

The [legacy implementation](src/cape.cpp) starts from a global sample, uses calibrated predicate costs to simulate short-circuit evaluation, and optimizes an ordering. PerPart independently optimizes blocks containing pairs. Fixed keeps the declared order. Global assigns the optimized shared order to partitions. The original dense representation makes a copy of the common plan for many partitions.

- **Pilot** samples the initial 128 pairs per nonempty block where applicable, optimizes once and uses the point estimate against a 5% threshold.
- **Size** uses the original pre-screen, then a single search at the maximum sample size of 2,048, with the same point decision.
- **CAPE** estimates whether 90% of the global modeled work for a partition could cover the initial full-predicate draw cost, scaled by γ. The default γ is 1. This optimistic screen can admit blocks where a realistic saving is far smaller.
- **Sequential decision.** Start at 128, double toward 2,048, optimize, and score the paired difference between Global and the proposed order. Adopt if the estimated lower bound exceeds 5% of baseline modeled work. Stop if the upper estimate cannot justify the modeled draw cost or the cap is reached. The nominal default z is 1.645.
- **CAPE-H** separates search and evaluation draws and adjusts the margin. That changes effective search sample size and decisions. The old sampling procedure can still revisit a pair. CAPE-Cost later explicitly draws unique local pairs.

The [partner reproduction script](scripts/run_repro_partner.sh) records R0 through R4. The [desktop log](results/repro/repro_DESKTOP-PJKJHSJ_20261219_171549.log) ended with zero reported hash mismatches and zero failed runs. In the main reproduction CSV, 176 groups agree on candidates and hash. The first check, [R0](results/repro/r0_20261219_171549.csv), targets 100,993 candidates and hash `9c84af82bd85da80`. A matching R0 establishes a common reference before timing comparisons. R1 contributed 945 strategy rows, R2 175 and R2b 12. The audit CSV adds 108 R3 and 12 R2b rows. The GPU CSV includes 32 device observations and 32 paired CPU references.

### 5.2 R1 — seven strategies, three seeds, five repetitions

The main [R1/R2 file](results/repro/repro_DESKTOP-PJKJHSJ_20261219_171549.csv) stores a logical four-field label separated by unquoted commas. Parse those labels separately or align the named strategy and timing fields from the right. Treating it as an ordinary rectangular CSV silently moves columns.

R1 contains 3 workloads × 3 heterogeneity values × 3 seeds × 5 repetitions = 135 paired blocks, each with seven strategies. Here each row pools its 15 paired percentages. Global ms is the median reference total. The strategy columns are savings against Global. Positive values for Fixed indicate the hand-written plan beat Global.

| Setting | Global ms | Fixed | PerPart | Pilot | Size | CAPE | CAPE-H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 h=0 | 572.16 | -173.63% | -184.50% | -12.06% | -37.41% | +0.85% | -0.84% |
| W1 h=0.5 | 645.17 | -253.06% | -187.52% | -11.45% | -42.98% | -4.00% | -1.82% |
| W1 h=1 | 1230.01 | -191.90% | -76.30% | +7.52% | -25.07% | +10.46% | +7.91% |
| W2 h=0 | 522.16 | +2.38% | -168.36% | -9.62% | -38.34% | -2.57% | -4.22% |
| W2 h=0.5 | 767.08 | +0.85% | -115.34% | -2.61% | -28.34% | +0.86% | +1.70% |
| W2 h=1 | 1379.06 | +10.26% | -40.08% | +18.16% | +0.58% | +20.70% | +18.62% |
| W3 h=0 | 270.66 | -435.25% | -335.38% | -20.97% | -45.22% | -3.29% | -2.71% |
| W3 h=0.5 | 331.97 | -347.19% | -272.21% | -14.01% | -37.78% | +0.19% | -0.77% |
| W3 h=1 | 892.12 | -86.87% | -101.40% | -8.05% | -30.41% | -0.76% | -2.95% |

For the proposal’s three baselines, use a second view that first reduces five repetitions per workload and seed, then gives the nine workload/seed combinations at each h equal weight. The tested strategy below is **original CAPE**.

| h | vs Fixed | vs Global | vs PerPart |
| ---: | ---: | ---: | ---: |
| 0 | +63.63% | −2.23% | +66.23% |
| 0.5 | +70.97% | −1.30% | +64.87% |
| 1 | +45.76% | +7.10% | +49.46% |

The large margins over Fixed and PerPart can coexist with a loss to Global. W2 h = 1 is particularly informative because Pilot and Fixed also help. The early reproduction coupled the data and planner seed. Later replay varies them separately. The pooled and two-stage medians above answer different aggregation questions.

### 5.3 R2 and R2b — scaling and model error

R2 used original W2, h = 0.5, seed 1, five repeats per thread count. Entries are total milliseconds. CAPE fell from 4,924.11 to 595.61 ms, about 8.27× on 12 threads. The 12-thread comparison with Global is much smaller than that parallel speedup.

| Threads | Fixed | Global | PerPart | CAPE | CAPE-H |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 5190.82 | 5215.69 | 10338.2 | 4924.11 | 4942.6 |
| 2 | 2650.39 | 2696.63 | 5353.81 | 2512.46 | 2549.19 |
| 4 | 1409.46 | 1393.48 | 2845.98 | 1333.34 | 1391.59 |
| 6 | 1010.8 | 999.53 | 2093.17 | 951.44 | 956.45 |
| 8 | 797.03 | 820.53 | 1712.9 | 776.21 | 778.01 |
| 10 | 678.95 | 708.04 | 1552.68 | 684.75 | 688.43 |
| 12 | 605.86 | 625.07 | 1481.26 | 595.61 | 595.9 |

The one-thread R2b audit compares Global’s modeled execution time with measured execution, excluding planning. Signed error is 100 × (predicted / measured − 1). All six estimates were high. The range was about +5.63% to +35.93%, too wide for one blanket “about 10%” description. This is a predicate-cost model test. Section 13 tests a different quantity, measured machine throughput transferred to larger inputs.

| Setting | Modeled ms | Measured ms | Signed error |
| --- | ---: | ---: | ---: |
| W1 h=0 | 4900.27 | 4095.39 | +19.65% |
| W1 h=1 | 6474.07 | 6122.33 | +5.75% |
| W2 h=0 | 5389.18 | 3964.67 | +35.93% |
| W2 h=1 | 7601.9 | 5900.07 | +28.84% |
| W3 h=0 | 2144.8 | 1792.22 | +19.67% |
| W3 h=1 | 3212.37 | 3041.26 | +5.63% |

### 5.4 R3 — prospective decisions checked using modeled costs

The [reproduction audit](results/repro/repro_audit_DESKTOP-PJKJHSJ_20261219_171549.csv) records default and deliberately permissive settings. Each cell is **adopted / non-positive modeled adoptions / missed worthwhile blocks**. Stress used z = 1 and zero minimum gain. These are diagnostic labels from sampled modeled costs. They supply no per-block wall-clock truth.

| Setting | CAPE default | CAPE-H default | CAPE stress | CAPE-H stress |
| --- | ---: | ---: | ---: | ---: |
| W1 h=0 | 0/0/0 | 0/0/0 | 11/9/0 | 0/0/0 |
| W1 h=1 | 64/0/0 | 64/0/0 | 133/19/0 | 92/6/1 |
| W2 h=0 | 0/0/0 | 0/0/0 | 1/1/0 | 0/0/0 |
| W2 h=1 | 115/0/0 | 115/0/0 | 125/4/0 | 122/1/0 |
| W3 h=0 | 0/0/0 | 0/0/0 | 2/2/0 | 0/0/0 |
| W3 h=1 | 49/0/1 | 38/1/5 | 106/5/1 | 73/2/3 |

The stress setting exposed false positives that the ordinary threshold removed in several workloads. Holdout eliminated the homogeneous stress adoptions but also missed additional opportunities in some heterogeneous settings. W3 illustrates the tradeoff. The experiment supports caution in permissive search. It does not establish that a confidence margin improves end-to-end runtime.

### 5.5 R4 — backend-dependent decisions

[GPU reproduction](results/repro/repro_gpu_DESKTOP-PJKJHSJ_20261219_171549.csv), original CAPE only, times in ms as recorded. CPU-model and GPU-model indicate calibration conditions. Compare like-for-like rows and keep this timing boundary separate from the later CUDA protocol.

| Workload and calibration | CPU locals | GPU locals | CPU total | GPU plan | GPU kernel | GPU total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W2 h=0 cpu-model | 0 | 0 | 601.659 | 43.116 | 18.295 | 61.411 |
| W2 h=0 gpu-model | 0 | 0 | 556.088 | 15.580 | 21.245 | 36.824 |
| W2 h=0.5 cpu-model | 51 | 51 | 703.287 | 52.872 | 22.201 | 75.073 |
| W2 h=0.5 gpu-model | 54 | 1 | 722.534 | 15.628 | 22.256 | 37.883 |
| W2 h=1 cpu-model | 115 | 115 | 905.816 | 41.869 | 38.641 | 80.510 |
| W2 h=1 gpu-model | 118 | 4 | 772.675 | 16.544 | 38.591 | 55.136 |
| W1 h=1 gpu-model | 67 | 1 | 750.831 | 18.715 | 27.448 | 46.163 |
| W3 h=1 gpu-model | 76 | 3 | 504.550 | 15.858 | 26.890 | 42.749 |

With W2 h = 1 the GPU adopted 115 local plans with CPU-model pricing and four under GPU-model pricing. Similar kernel times did not imply similar planning costs. CPU plan decisions cannot be assumed appropriate for the GPU. Global model and calibration choices also affect how aggressive the gate appears.

### 5.6 E14, E14b and E14c — the first LAN experiments

The earlier distributed implementation used both computers with replicated data. E14 tested standalone hosts, block and cyclic placement, and split schedules with thread-count or short microbenchmark weights. E14b used observed standalone rates on the evaluated inputs. These were **in-sample**. A possible overlap between the tail of that stage and the partner’s CUDA installation made timing a concern even though outputs matched. E14c applied a 115:100 profile derived from earlier inputs to two different synthetic cases and included separate clean fourth observations for the original inputs. Do not silently replace earlier repetitions with those checks.

The files contain 480, 120 and 220 strategy rows respectively. The table isolates **original CAPE** and uses median recorded wall ms for the first three repetitions. The r4 rows are the additional checks, shown separately. L and D are single machines. Blk and Cyc are block and cyclic. T, A and Pr denote thread, automatic microbenchmark and profile-based weights. P means split pair-count LPT, C means the older split cost-based LPT. A dash indicates an absent combination.

| Input | Series | L | D | Blk | Cyc | T-P | T-C | A-P | A-C | Pr-P | Pr-C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scale_m16000_h1_s1 | E14 | 3339.4 | 4151.7 | 2208.1 | 2100.7 | 2101.8 | 2175.5 | 2484.6 | 2436.2 | - | - |
| scale_m16000_h1_s1 | E14b | - | - | - | - | - | - | - | - | 1969.6 | 1910.3 |
| scale_m16000_h1_s1 | E14b r4 | - | - | - | - | - | - | - | - | 2195.6 | 2034.6 |
| syn_h0.5_s1 | E14c | 545.4 | 589.1 | - | 302.7 | - | 347.7 | - | - | 320.2 | 329.9 |
| syn_h0_s1 | E14 | 460.4 | 507.8 | 288.5 | 283.9 | 294.3 | 299.8 | 290.0 | 394.0 | - | - |
| syn_h0_s1 | E14b | - | - | - | - | - | - | - | - | 251.1 | 248.4 |
| syn_h0_s1 | E14b r4 | - | - | - | - | - | - | - | - | 277.0 | 315.1 |
| syn_h1_s1 | E14 | 625.7 | 680.5 | 367.1 | 335.6 | 360.8 | 385.2 | 397.8 | 424.7 | - | - |
| syn_h1_s1 | E14b | - | - | - | - | - | - | - | - | 377.9 | 371.2 |
| syn_h1_s1 | E14b r4 | - | - | - | - | - | - | - | - | 368.8 | 368.0 |
| syn_h1_s2 | E14c | 859.1 | 1102.1 | - | 884.5 | - | 529.7 | - | - | 550.1 | 491.3 |
| wdc_x10 | E14 | 364.4 | 419.2 | 223.0 | 233.4 | 253.1 | 234.4 | 307.8 | 279.4 | - | - |
| wdc_x10 | E14b | - | - | - | - | - | - | - | - | 225.8 | 231.5 |
| wdc_x10 | E14b r4 | - | - | - | - | - | - | - | - | 233.5 | 235.5 |

The early working summary described the best profiled result on three of four inputs. The quoted figures can be reconstructed using **means** of the original CAPE measurements and choosing the faster of the pair-count and cost-based split policies for the profiled column. The four cases below use the first three repetitions and omit the separate follow-up.

| Original input | L alone mean ms | Best profiled split mean ms | Other useful comparison |
| --- | ---: | ---: | --- |
| 288M heterogeneous | 3,328.3 | 1,927.9 | Thread-count pair split 2,098.0 ms |
| 72M homogeneous | 460.9 | 252.9 | Automatic pair split 286.7 ms |
| WDC ×10 | 368.3 | 225.5 | Block layout 225.4 ms, effectively tied at this precision |
| 72M heterogeneous | 622.2 | 377.4 | Cyclic 338.4 ms |

The three-of-four claim depends on the comparison set. WDC ×10 is essentially a tie with block placement, and cyclic was clearly faster on the original 72M heterogeneous input. On the additional h = 0.5 input cyclic also performed well. Preserve the method, candidate schedules and aggregation with any claim about the earlier generation.

Sources are [E14](results/multinode_20261219_162435.csv), [E14b](results/multinode_profiled_20261219_163948.csv) and [E14c plus follow-up](results/multinode_oos_20261219_170714.csv). Earlier wall times have different boundaries from the assignment-inclusive CAPE-MPI timings. The new study kept the idea of workload profiling but changed the implementation, calibration protocol, inputs and controls.

## 6. Moving from WDC Products to PDC2020-C

### 6.1 Acquisition and why the size reports differed

The aim was to stress the same blocking rules on organic product records. The [WDC product corpus](https://webdatacommons.org/largescaleproductcorpus/wdc-products/index.html) supplied offers and clusters. The [WDC-24 categorization resource](https://webdatacommons.org/largescaleproductcorpus/wdc-products/categorization/) supplied predicted categories. The raw gzip files, a separate exact-size subset utility and the actual CAPE runner inputs are three different inventories. A roughly 3 GB transfer can therefore be correct even when the larger source corpus exists.

| Local object under `PDC2020-C/` | Bytes | Integrity or purpose |
| --- | ---: | --- |
| `raw/wdcproducts_corpus_with_url.json.gz` | 5,114,012,098 | SHA-256 `a31c97371b06a61213dd3fb1b4dbcf39aaf52e861c7893545ced9dfdc16b76a9` |
| `raw/WDC_Corpus_LargeScaleExperiment_WithoutMajorityVoting.json.gz` | 84,836,884 | SHA-256 `9e7546142a1bde411da39d3a926b2c67eae67046b2c9f0ac77a17a7ff44ceaf3` |
| `subsets/` | 2,342,672,885 | Alternative category and currency subsets plus membership sidecar. These were outside the benchmark runner. |
| `runner/` | 3,273,254,338 | Prepared inputs and metadata for the experiments. The laptop verified 17/17 listed runner files. |

The source verification recorded 21,929,210 parsed offers, zero parse errors and 20,585,241 distinct clusters. These are corpus-wide values. The largest measured brand input contains 1,999,801 records. The full corpus was neither a 2M-row source nor a 21.9M-row timing run. Local source records include `manifest.json`, `verified_source.json`, `statistics.json`, the category mapping and verification logs. The repo preserves the compact [input inventory](results/pdc2020c-inputs.csv).

### 6.2 Building the inputs

1. Read the compressed source, retain the cluster identifier and derive a stable uniform value with the SplitMix64 finalizer. Threshold by cluster for nested target sizes. A cluster selected at 100K remains at larger targets. Whole clusters explain why actual row counts differ slightly from the target names.
2. Join the predicted category mapping, normalize text, form a brand token and use the first suitable title token for a missing **key** brand. The evaluator’s missing-brand field is handled separately. A model proxy uses a sufficiently long alphanumeric title token, falling back to a missing value. Titles are capped at 180 characters and descriptions at 50 words.
3. Construct `brand`, `catbrand` (predicted category plus brand key) and `catprice` (predicted category plus a logarithmic base-2 price band). Low prices use a fallback band. There is no exchange-rate normalization. Category predictions, missing values, title proxies and mixed currencies affect selectivity.
4. Write CAPE TSVs with partition ID, brand, category, price, model, title, description and entity. Compute block counts, pair counts, links in the key and links overall. Verify the manifest and stage selected TSVs into Linux scratch storage before timing.
5. Preserve all 15 inputs for reproducibility. The benchmark’s four-billion-pair ceiling skips 1M and 2M category + price. A generated input is not evidence that it was timed. See [pdc_build.py](gen/pdc_build.py) and [run_pdc.sh](scripts/run_pdc.sh).

### 6.3 Exact runner inventory

Active means a block contains at least one pair. Largest is the maximum number of offers in a block. Retained is key retention before rule evaluation.

| Target | Records | Clusters | Key | Blocks | Active | Largest | Pairs | Within / all links | Retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100k | 100,012 | 93,930 | brand | 37,037 | 11,789 | 917 | 2,548,425 | 4340 / 10616 | 40.88% |
| 100k | 100,012 | 93,930 | catbrand | 55,549 | 12,785 | 353 | 673,511 | 3645 / 10616 | 34.33% |
| 100k | 100,012 | 93,930 | catprice | 517 | 459 | 4,765 | 49,633,267 | 4558 / 10616 | 42.94% |
| 250k | 250,224 | 234,801 | brand | 68,616 | 24,976 | 2,368 | 16,059,380 | 11227 / 27947 | 40.17% |
| 250k | 250,224 | 234,801 | catbrand | 111,698 | 31,317 | 892 | 4,230,435 | 9453 / 27947 | 33.82% |
| 250k | 250,224 | 234,801 | catprice | 564 | 512 | 11,909 | 309,028,239 | 11774 / 27947 | 42.13% |
| 500k | 501,078 | 470,383 | brand | 106,253 | 41,862 | 4,641 | 63,859,163 | 22205 / 56399 | 39.37% |
| 500k | 501,078 | 470,383 | catbrand | 183,017 | 58,102 | 1,698 | 16,748,978 | 18727 / 56399 | 33.20% |
| 500k | 501,078 | 470,383 | catprice | 595 | 553 | 23,750 | 1,234,478,939 | 23647 / 56399 | 41.93% |
| 1m | 1,000,238 | 939,252 | brand | 160,947 | 67,562 | 9,334 | 254,021,292 | 44371 / 111251 | 39.88% |
| 1m | 1,000,238 | 939,252 | catbrand | 291,398 | 102,997 | 3,351 | 66,356,815 | 37432 / 111251 | 33.65% |
| 1m | 1,000,238 | 939,252 | catprice | 620 | 574 | 47,300 | 4,920,588,404 | 45788 / 111251 | 41.16% |
| 2m | 1,999,801 | 1,877,694 | brand | 240,090 | 105,677 | 18,423 | 1,009,781,232 | 88971 / 222125 | 40.05% |
| 2m | 1,999,801 | 1,877,694 | catbrand | 453,615 | 175,264 | 6,618 | 264,020,851 | 74840 / 222125 | 33.69% |
| 2m | 1,999,801 | 1,877,694 | catprice | 660 | 605 | 95,049 | 19,711,364,146 | 92145 / 222125 | 41.48% |

At 500K, category + brand generated about 16.75 million comparisons while category + price generated 1.234 billion. The second key preserved a larger fraction of the links at considerable extra cost. At 2M, brand preserved about 40.05% of all links before W2. In the final distributed run W2 retained 40,647 of 88,971 within-key links, or about 45.69% conditionally and 18.30% of all 222,125. The paper should never imply that identical output means perfect recall.

### 6.4 The transfer interruption

The two systems first had to share the same data and reproduction kit over the same network. Desktop work was paused so the copy would not compete with measurements. The laptop’s phase-A terminal ended with an overall pass and also printed a warning that 11 listed files could not be read. The later explicit filename check resolved this apparent contradiction. All 11 were from the excluded `subsets/` area, ten category/currency files and `membership.tsv.gz`. The relevant runner passed 17/17 and the HyperBlocker kit passed 21/21.

The two copies also agreed on revision `e7ccde6` and `src/cape.cpp` SHA-256 `07f6747b9d326e693903d2485f6fee6039c22b00ea98eb558dd8a8ddab8069af`. Once these checks passed, independent device experiments could proceed without the LAN. Shared connectivity became necessary again for the later MPI smoke and benchmark stages. The earlier transfer warning should remain in the operational record, with its resolution. It is not a failed benchmark.

## 7. HyperBlocker baseline and integration

### 7.1 Why the external study was necessary

The original experiments implemented a global baseline inside CAPE-ER. They had not run HyperBlocker itself. That distinction mattered because the proposal cited a published external system. The audit pinned [the released source at 8f50c31](https://github.com/SICS-Fundamental-Research-Center/HyperBlocker/tree/8f50c31e0a5b796624b9c709e623e503c8aee968) and distinguished its executable path from the published scored plan. The public example’s default serialized plan runs equality first. It does not execute all of the paper’s scored-tree planning logic.

The isolated audit used CMake 3.31.6, gflags 2.2.2 and yaml-cpp, with compatibility work including an explicit integer-type header. Small functional checks produced two candidates on a tiny fixture, 125 on a sample and 2,470 on the length-bounded reference. The initial study checked the 77 previously existing CAPE-ER files for changes, including reproduction outputs. These were unchanged. Adapter work stayed in the sibling `HyperBlocker-audit/dblp-study` folder.

### 7.2 Controlled versions and safety changes

| Version | What changed | What it establishes |
| --- | --- | --- |
| Upstream-CLI | Literal public executable on the bounded subset only | A separate stock sanity check under the original string limit. |
| HB-Original | The common study harness retains equality, then title, then authors | The released default order with the common fixes applied. |
| HB-Global | Original CAPE optimizer selects one suffix order across tasks | Effect of choosing a different common order. |
| HB-CAPE | Same global seed plus the original partition gate | Incremental local specialization relative to HB-Global. This predates CAPE-Cost. |

The integrated harness reuses the release’s YAML parser, data manager, year hashing, single-GPU CHBL scheduler, asynchronous submission, blocking kernel and output writer. It extracts the original optimizer, sampling cost and decision logic from the pinned CAPE source generation at `4b374a3`. All three integrated arms initialize offsets and padding, expand the 256-entry matching array to 512 with bounds checks, use the device-equivalent similarity formula for host sampling, and wait for submitted work before reducing outputs. These common changes matter to comparability. The untouched CLI and the adapted HB-Original are separate arms.

The input contains 2,616 DBLP records and 2,294 ACM records. Header rows were removed and original bytes were preserved through Latin-1 mapping. The bounded check removes six records from the left and seven from the right because titles or authors exceed 256 bytes. Equal year is always tested first. Title similarity must reach 0.81 and author similarity 0.79. Order changes move each threshold with its predicate. Buckets and thresholds stay fixed within a paired comparison.

The adapter samples with replacement from each task’s left × right product. Year mismatches have zero variable suffix cost. For shorter and longer lengths n and m, the similarity work proxy is `1 + n + m + n × min(m, n + ceil(n/2))`. Shared calibration sampled 1,024 left × 64 right rows with seed 910729. The GPU used nine timed passes after two warm-ups and the CPU three timed passes. Calibration used the same full data and cost approximately 1,140.5 ms on D and 1,277 ms on L. It was outside the run timer. That one-off expense can exceed the saving from a single run.

### 7.3 Results on both GPUs

The primary comparison used eight requested year buckets, six active tasks, three fixed seeds and all six arm orders, yielding 18 paired blocks. One and 32 buckets and a bounded eight-bucket comparison had six blocks each. The 36 integrated blocks × three arms plus six bounded stock invocations give 114 runs per GPU, 90 full and 24 bounded. Values below are median **run** milliseconds. Percentages are medians of within-block ratios. Task kernel event durations can overlap and must not be added to infer wall time.

| Host | Input | Buckets | Trials | Tasks | Pairs | Original | Global | CAPE | G vs O | C vs G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D | full | 8 | 18 | 6 | 1,190,415 | 619.77 | 483.04 | 478.67 | +23.09% | +0.05% |
| D | full | 1 | 6 | 1 | 6,001,104 | 361.25 | 256.9 | 255.34 | +28.08% | -0.51% |
| D | full | 32 | 6 | 9 | 714,114 | 711.25 | 560.41 | 565.62 | +22.46% | -1.22% |
| D | bounded | 8 | 6 | 6 | 1,184,141 | 610.83 | 449.76 | 450.09 | +26.33% | -0.01% |
| L | full | 8 | 18 | 6 | 1,190,415 | 683.14 | 504.37 | 506.45 | +26.14% | -0.19% |
| L | full | 1 | 6 | 1 | 6,001,104 | 573.64 | 379.41 | 378.3 | +34.10% | +0.42% |
| L | full | 32 | 6 | 9 | 714,114 | 824.99 | 605.26 | 605.84 | +26.66% | -0.17% |
| L | bounded | 8 | 6 | 6 | 1,184,141 | 674.07 | 488.25 | 486.85 | +27.75% | +0.04% |

Changing bucket count changes the number of comparisons and task launches. The one-bucket case examined more pairs but could run faster. This is another reason to measure wall time. The common year test preserves output membership despite different collision patterns. Across the adapted configurations HB-Global selected authors before title. HB-CAPE retained that common order. A distinct synthetic adapter check exercised opposite local choices, verifying the decision path without counting it as real DBLP evidence. In the separate [synthetic integration test](results/hyperblocker-dblp/local-test.log), all three arms verified 256 pairs. The gate selected one override across two tasks.

The following medians distinguish the cost of launching the process from the primary run timer. The six CLI checks per machine used the bounded input. The other rows use full data at eight buckets and 18 paired blocks. Extra planner time is the adapter’s selection hook, excluding the release’s original plan generation.

| Host | Arm | Process wall ms | Run ms | Extra planner ms |
| --- | --- | ---: | ---: | ---: |
| D | HB-Original | 915.71 | 619.77 | 0.00 |
| D | HB-Global | 778.83 | 483.04 | 4.69 |
| D | HB-CAPE | 775.38 | 478.67 | 5.81 |
| D | Upstream-CLI bounded | 892.93 | 584.74 | — |
| L | HB-Original | 972.42 | 683.14 | 0.00 |
| L | HB-Global | 789.41 | 504.37 | 7.73 |
| L | HB-CAPE | 880.76 | 506.45 | 8.87 |
| L | Upstream-CLI bounded | 919.89 | 658.43 | — |

The laptop’s HB-CAPE process median differs visibly from HB-Global despite close run times. This is a reminder to state the timer. The [partner comparison](https://github.com/Fazi5/cape-er/blob/2e8d21a/results/laptop-20261220/hyperblocker-dblp/results-Fazi-run-20261219-193216/analysis/COMPARISON.md) records source and script agreement and locally compiled binaries.

| HB input | Candidates | Sorted output SHA-256 |
| --- | ---: | ---: |
| full | 2476 | `3125ca4ba3548fa2c94026f27aa70f55061648b9364ab257df931fcb2fc56cdb` |
| bounded | 2470 | `f118cc27d4b78246311ddf0cc1c372f31bfada7411ca01890c182f2fb5a1ac3a` |

Reference evaluation retained 2,099 of 2,224 full gold links and 2,094 of 2,217 bounded gold links. Exact sorted output IDs with multiplicities matched the independent rule reference. Gold links and rule-reference equality answer different questions. The evidence supports a faster **global suffix order** within this adapter. There is no measured DBLP gain from local overrides and no claim against the publication’s full implementation.

Sources include the [desktop design](results/hyperblocker-dblp/design.json), [metadata](results/hyperblocker-dblp/meta.json), [timings](results/hyperblocker-dblp/timings.csv), [paired results](results/hyperblocker-dblp/paired.csv), [task log](results/hyperblocker-dblp/tasks.csv) and [laptop package](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/hyperblocker-dblp). The external `AUDIT.md`, `dblp-study/METHOD.md` and `dblp-study/RESULTS.md` preserve setup details. The third-party source overlay and binaries are outside the public results archive. Keep the private kit and overlay checksum for rebuilding.

## 8. Original PDC queue and planning failures

### 8.1 Attempts, recovery and the 500K stop

| Desktop record, 19 December | Outcome |
| --- | --- |
| `pilot-20261219-191502-1xq5` | First attempt overlapped transfer activity. Excluded from the accepted series. |
| `queue-20261219-191731-MItu` | Queue syntax failure. Retained locally for diagnosis. |
| `queue-20261219-192259-aUfF` | Corrected queue. Ran accepted 100K, 250K and 500K stages sequentially. |
| [pilot-20261219-192324-ZmLw](results/desktop-20261219/pilot-20261219-192324-ZmLw/) | Validated 100K pilot after the transfer checks. |
| [250k-20261219-193108-vX5O](results/desktop-20261219/250k-20261219-193108-vX5O/) | Added longer CPU cases and the decision audit. |
| [500k-20261219-200316-p1Ig](results/desktop-20261219/500k-20261219-200316-p1Ig/) | Verified at 21:16:16. The queue stopped at the requested cap by 21:16:25 before starting 1M. |

The cap was a time-allocation decision. The original dense planner had already exposed the mechanism, and the all-method queue was expensive. Its 1M and 2M stages were never claimed as complete. The later standalone CAPE-Cost and distributed scale checks used separate executables and directories. Distinguish the legacy PDC phases P1–P3 from partner staging and from the later A/B/C replay cases.

### 8.2 P1 — original CPU comparisons

Three repetitions per setting and seven strategies. Total time includes planning. Global ms is the reference median. CAPE plan ms and Locals are medians for original CAPE. All percentage columns compare their named strategy to Global. The full [summary](results/desktop-20261219/queue/summary.csv) and [report](results/desktop-20261219/queue/report.md) include the other timing, candidate and recall fields.

| Setting | Global ms | CAPE plan ms | Locals | Fixed | PerPart | Pilot | Size | CAPE | CAPE-H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| pdc_100k_brand W1 | 48.781 | 27.692 | 0 | -36.74% | -23391.84% | -1468.64% | -138.10% | -5.55% | +0.33% |
| pdc_100k_brand W2 | 240.059 | 32.723 | 67 | +4.92% | -3914.44% | -244.78% | -91.08% | -5.43% | -5.65% |
| pdc_100k_brand W3 | 42.003 | 25.759 | 7 | -20.46% | -22524.55% | -1417.54% | -148.11% | -20.16% | -6.77% |
| pdc_100k_catbrand W1 | 36.111 | 19.063 | 0 | +13.51% | -37184.13% | -2411.71% | -33.41% | +23.53% | +19.57% |
| pdc_100k_catbrand W2 | 73.667 | 21.084 | 0 | +11.17% | -14863.98% | -945.38% | -148.24% | -5.13% | -5.06% |
| pdc_100k_catbrand W3 | 28.838 | 19.324 | 0 | +19.24% | -41578.36% | -2837.92% | -114.59% | -12.65% | -2.61% |
| pdc_100k_catprice W1 | 498.286 | 52.155 | 9 | -117.65% | -103.74% | -6.96% | -43.77% | -7.50% | -3.09% |
| pdc_100k_catprice W2 | 4365.932 | 87.29 | 105 | -2.87% | -9.07% | -2.44% | -6.54% | +0.63% | -5.75% |
| pdc_100k_catprice W3 | 533.204 | 29.387 | 2 | -68.14% | -82.39% | -4.26% | -38.35% | -2.43% | -13.22% |
| pdc_250k_brand W1 | 166.701 | 36.286 | 0 | -123.47% | -14294.74% | -907.68% | -141.64% | -5.12% | -2.46% |
| pdc_250k_brand W2 | 1402.997 | 70.512 | 214 | +2.15% | -1424.35% | -86.78% | -43.84% | -2.71% | -2.62% |
| pdc_250k_brand W3 | 161.576 | 37.852 | 18 | -69.27% | -12230.59% | -768.87% | -137.41% | -7.10% | -7.01% |
| pdc_250k_catbrand W1 | 60.105 | 27.42 | 0 | -148.14% | -50285.55% | -3220.88% | -210.29% | +1.29% | -8.31% |
| pdc_250k_catbrand W2 | 357.005 | 49.439 | 0 | -0.41% | -7102.85% | -449.34% | -118.11% | -5.80% | -5.53% |
| pdc_250k_catbrand W3 | 74.602 | 27.146 | 2 | -35.11% | -35145.49% | -2205.13% | -236.05% | -2.61% | +0.48% |
| pdc_250k_catprice W1 | 3104.849 | 109.064 | 17 | -121.39% | -18.74% | +5.07% | -8.38% | -2.12% | +0.77% |
| pdc_250k_catprice W2 | 27420.024 | 126.2 | 126 | +4.94% | -0.94% | -5.64% | +3.24% | +3.73% | +2.38% |
| pdc_250k_catprice W3 | 3348.846 | 40.251 | 2 | -73.15% | -21.04% | -0.79% | -6.76% | -1.16% | -1.26% |
| pdc_500k_brand W1 | 612.681 | 71.297 | 0 | -148.93% | -6789.96% | -433.63% | -96.21% | -4.17% | -7.60% |
| pdc_500k_brand W2 | 5603.035 | 146.812 | 940 | -0.54% | -616.05% | -38.37% | -27.99% | -3.83% | -3.23% |
| pdc_500k_brand W3 | 632.063 | 71.719 | 33 | -86.94% | -5799.20% | -329.25% | -79.15% | -3.66% | -2.49% |
| pdc_500k_catbrand W1 | 187.936 | 46.033 | 0 | -213.47% | -31356.28% | -1988.70% | -181.27% | +2.02% | +7.54% |
| pdc_500k_catbrand W2 | 1376.57 | 92.336 | 0 | -6.67% | -3453.18% | -213.74% | -95.27% | -5.82% | -16.75% |
| pdc_500k_catbrand W3 | 229.847 | 42.041 | 8 | -52.53% | -21327.70% | -1338.61% | -148.17% | +2.38% | +1.61% |
| pdc_500k_catprice W1 | 11633.19 | 108.901 | 11 | -129.48% | -3.79% | -0.32% | -2.71% | -0.83% | -0.30% |
| pdc_500k_catprice W2 | 107796.651 | 152.152 | 166 | -0.36% | +0.05% | +0.17% | +0.28% | -0.03% | +0.07% |
| pdc_500k_catprice W3 | 13404.713 | 66.852 | 3 | -63.06% | +0.64% | +2.27% | +0.40% | -0.05% | +2.44% |

Original CAPE won 6/27 settings against Global, with a median saving of **−2.71%**. Very large PerPart penalties on fine-grained keys came from optimizing many small blocks. They cannot establish that adaptive orders beat the common order. The apparent +23.5% win for 100K category + brand W1 occurred with zero median local plans. Check the adoption counts before assigning a mechanism to any small timing win.

### 8.3 P2 and P3 — model audit and device check

P2 focused on 250K. Six strategies were audited separately from primary timing. Below is original CAPE from [audit.csv](results/desktop-20261219/queue/audit.csv). Worth applies a modeled threshold. Modeled positive counts any positive modeled effect of adopted plans. An adoption can be positive yet too small to clear the worthwhile threshold. The final column divides modeled realized gain by modeled global work.

| Setting | Worth | Adopted | Modeled positive | Missed | Modeled saving |
| --- | ---: | ---: | ---: | ---: | ---: |
| pdc_250k_brand W1 | 0 | 0 | 0 | 0 | +0.00% |
| pdc_250k_brand W2 | 55 | 319 | 317 | 2 | +1.28% |
| pdc_250k_brand W3 | 10 | 18 | 18 | 2 | +3.48% |
| pdc_250k_catbrand W1 | 0 | 0 | 0 | 0 | +0.00% |
| pdc_250k_catbrand W2 | 0 | 0 | 0 | 0 | +0.00% |
| pdc_250k_catbrand W3 | 0 | 4 | 4 | 0 | +0.12% |
| pdc_250k_catprice W1 | 14 | 10 | 10 | 5 | +0.47% |
| pdc_250k_catprice W2 | 90 | 126 | 126 | 7 | +0.40% |
| pdc_250k_catprice W3 | 2 | 2 | 2 | 0 | +0.03% |

P3 covered category + brand on the GPU. The display uses recorded total ms. Many attractive percentages coincide with zero local plans. Differences in plan construction, upload, measurement order or ordinary timing variation remain possible. These rows cannot demonstrate that a different local order helped.

| Setting | Global ms | CAPE ms | Local plans | CAPE saving |
| --- | ---: | ---: | ---: | ---: |
| pdc_100k_catbrand W1 | 21.415 | 18.664 | 0 | +12.85% |
| pdc_100k_catbrand W2 | 23.201 | 22.855 | 1 | +1.49% |
| pdc_100k_catbrand W3 | 34.906 | 24.701 | 0 | +29.24% |
| pdc_250k_catbrand W1 | 28.875 | 22.134 | 0 | +23.34% |
| pdc_250k_catbrand W2 | 59.908 | 54.745 | 4 | +8.62% |
| pdc_250k_catbrand W3 | 24.426 | 20.144 | 0 | +17.53% |
| pdc_500k_catbrand W1 | 40.045 | 30.423 | 0 | +24.03% |
| pdc_500k_catbrand W2 | 177.484 | 182.303 | 21 | -2.71% |
| pdc_500k_catbrand W3 | 38.295 | 31.652 | 0 | +17.35% |

### 8.4 Diagnosing the failure to recover search cost

The first 18 CPU settings, before 500K, showed an execution improvement in 13/18 settings but a net improvement in only 4/18. Of 54 paired repetitions, 20 execution gains disappeared after charging planning. Twenty observations adopted zero local plans and nine of those still appeared faster. This was the point at which the research question changed from “how often does the gate adopt?” to “what is the value of searching for an override?”

One 250K brand W2 repetition makes the problem concrete. Original CAPE sampled 745 partitions and rejected 536. Extra planning cost 46.14 ms and the execution saved 8.13 ms. The one-use result was **−38.01 ms**. Predicate evaluations fell about 3.44% while some expensive edit comparisons increased. The separate model audit estimated only 1.28% saving in the workload. A decision can be locally reasonable and too small to fund its discovery.

| 250K brand W2 repeat | Local plans | Extra planning ms | Execution saved ms | Net saved ms |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 216 | 44.52 | 0.05 | −44.47 |
| 2 | 209 | 46.14 | 8.13 | −38.01 |
| 3 | 214 | 50.16 | 39.94 | −10.22 |

In repeat 2, the extra 125,568 sampled pairs meant another 878,976 predicate evaluations outside the execution counter. Execution saved 0.59% when about 3.35% was needed. Title edit calls increased from 2,915,370 to 2,917,091 and model edit calls from 3,885,836 to 4,518,852. The evaluator can avoid many cheap tests while doing slightly more expensive work.

In 250K category + brand W2, every original run sampled 451 blocks and adopted none. Median extra planning was 21.77 ms against 1.22 ms of execution saving. In 250K category + price W2 the three paired changes were +4.72%, −6.14% and +3.73%. In the initial 18 settings original CAPE beat Size in all 18, Pilot in 14 and the held-out method in only five. Each control spent a different amount of work.

The legacy search examined 24 rule permutations in W1 and six in W2/W3 at each look. Extending the sample revisited earlier draws. The old screening proxy omitted search, scoring, allocation and dispatch. Global copied plans serially while CAPE copied plans under dynamic OpenMP scheduling before skipping singleton blocks. Consequently even a run with no overrides could have different overhead.

The original gate checked whether an optimistic fraction of the work might cover a pilot. It did not fully price optimization, rescoring, rejected draws, storage, the remaining parallel execution time or competition between many small searches. Search could become especially expensive with tens of thousands of tiny partitions. Better validation could reduce false deployment and still leave a substantial search bill. The response was to limit **which searches start and continue**, retain all original measurements and add a shared-plan control.

## 9. Design of CAPE-Cost

### 9.1 Why the baseline changed

The new work began in a separate folder while the original queue ran. The revision preserved the old algorithms as controls and added a shared host representation. **GlobalSparse** keeps a common plan and no effective local override. CAPE-Cost uses the same fallback with optional overrides. Empty slots still exist per partition. This removes much of the eager plan-copying cost, without claiming constant total storage. The device path still materializes a dense plan table for execution.

The first laptop pilot supplied a decisive check. CAPE-Cost won 6/9 settings against the original Global in that comparison, yet five of those winning settings used no local overrides. GlobalSparse itself beat Global in 8/9 settings. In the 37K–55K partition cases the full table could add roughly 5–8 ms. The 517-block category + price case largely removed that particular difference. A method that merely stores the same common order more cheaply has a useful engineering improvement, but the improvement cannot be attributed to local optimization.

Consequently the primary comparison became **CAPE-Cost vs GlobalSparse**. CAPE-Cost vs Global answers a migration question. CAPE-Cost vs original CAPE measures the combined change of policy and representation. CAPE-Cost vs costPoint is the narrower check on the deployment margin. Recompute all four in one build. The old queue and the new runner use different timing instrumentation and order.

### 9.2 What a search pays for

The [design notes](CAPE-Cost/README.md), [cost arithmetic](CAPE-Cost/src/cost.hpp) and [discovery code](CAPE-Cost/src/discovery.hpp) describe the revised sequence.

1. **Learn one shared plan.** Measure the global draw including the partition scan. Estimate global work per pair and the cost of search and scoring. Floor estimated draw cost at the modeled CPU cost of all predicates.
2. **Estimate time available to save.** Multiply owned pairs by global cost per pair. CPU estimates account for effective execution lanes. GPU coefficients already represent throughput. Default CPU estimates assume the OpenMP team is available. This can be optimistic when only a few partitions remain active.
3. **Screen before drawing.** Assume 10% of modeled global work might be avoidable. Admit a block only if this allowance covers the forecast pilot share and switch cost. Ten percent is a design assumption, independent of the later 5% adoption threshold.
4. **Spend a soft budget.** Prioritize large eligible blocks. Reserve pilot waves against 3% of predicted global execution time. Charge elapsed discovery including screening and rejected work against subsequent waves. Dispatch and the final wave can exceed the budget. Zero budget disables local draws in budgeted policies but screening still has a cost.
5. **Separate search and validation.** Draw unique local pairs, alternating between training the candidate and validating it. On validation pairs calculate the paired modeled difference d = global cost − candidate cost. The global training sample may still overlap local validation.
6. **Adopt or continue.** Compare the mean difference minus a one-sided, repeated-look-adjusted normal margin with the minimum gain and remaining switch cost. A qualifying proposal becomes an override. Otherwise the upper estimate must justify another draw and a full re-search within quota. Earlier discovery costs are sunk at this point. Default extra switch cost is zero. The measured total still charges prior work.
7. **Execute and check.** Fall back to the shared order wherever there is no accepted override. Record sampled and adopted counts, total planning, elapsed discovery, execution, uploads where applicable, candidate counts and agreement checks. A worker-time sum can exceed elapsed time and must not be added to wall time.

The confidence rule is a model-based heuristic. A correction for planned repeated looks does not provide simultaneous coverage over all partitions, eliminate selection effects in the global sample, or guarantee that modeled work savings become elapsed-time savings.

### 9.3 The control matrix

| Strategy in CSV | Reason it exists |
| --- | --- |
| `fixed` | Declared order without optimization. Can be competitive on W2. |
| `global` | Original common order with original materialization. |
| `globalSparse` | Common order with the shared host representation. Main reference. |
| `cape` | Original adaptive gate in the same instrumented build. |
| `capeH` | Original held-out variation. |
| `capePoint` | Original policy with margin removed at all looks. |
| `capeMatched` | Sparse representation and separated local samples, legacy screen and stopping. |
| `capeAdmission` | Cost-aware initial screen with legacy stopping. |
| `capeBudget` | Legacy screen with budget, prioritization and incremental continuation. |
| `costPoint` | Cost-aware policy with the mean at final deployment. Shares earlier stopping logic with CAPE-Cost. |
| `capeCost` | Cost-aware initial screen, budgeted discovery, incremental continuation and lower estimate at deployment. |

The last five use a common representation and local sampling design. Budgeting also changes priority and stopping. Elapsed-time budgets can change coverage with identical seeds. Treat apparent differences as evidence about policies in this implementation. A fixed one-look or matched-candidate follow-up would be cleaner for isolating the margin. Pilot, Size and PerPart remain optional slow controls. The main 11-strategy sweep does not measure a direct final CAPE-Cost versus PerPart effect.

## 10. CAPE-Cost results on both machines

### 10.1 Protocol and exact run inventory

The [runner](CAPE-Cost/bench.py) supports preview before execution. The team prepared the benchmarks first, then launched individual commands in terminals so progress and the final marker were visible. Each accepted run has a manifest, command and build records, per-block outputs, summaries and a `COMPLETE` marker. The source version and preparation paths should be read from that run’s metadata. The archive is a curated copy, not necessarily every file of the scratch directory.

The pilot ran nine 100K settings for five repeats each. The synthetic suite used 1,000 partitions, maximum size 8,000, h ∈ {0, 0.5, 1}, data seeds 4–6 and W1–W3. Real scale stages added 250K and 500K, then separate desktop brand W2 checks at 1M and 2M. Diagnostic cases used one instrumented pass each. The GPU suite included CPU reference rows. Planner seed 1 was the primary setting. Methods in a timing block shared the input and calibration and ran in shuffled order.

| Host | Run ID | Suite | Inputs | Blocks | Rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| D | diagnostic-20261219-230013-kj9q1ffn | diagnostic | 1 | 1 | 11 |
| D | diagnostic-20261219-230058-2ln70cys | diagnostic | 1 | 1 | 11 |
| D | diagnostic-20261219-230307-86h8jaxi | diagnostic | 1 | 1 | 11 |
| D | gpu-20261219-230912-m2b015_f | gpu | 3 | 45 | 990 |
| D | pilot-20261219-212606-426addxp | pilot | 3 | 45 | 495 |
| D | scale-20261219-220814-2619q4k5 | scale | 4 | 60 | 660 |
| D | scale-20261219-222414-7zgar2t1 | scale | 1 | 15 | 165 |
| D | synthetic-20261219-213315-9e9gfnu4 | synthetic | 9 | 135 | 1485 |
| D | scale-20261220-011056-_kj3urz3 | scale | 2 | 10 | 110 |
| D | scale-20261220-061823-lt4gnbzk | scale | 1 | 15 | 165 |
| L | pilot-20261219-203044-6_382df0 | pilot | 3 | 45 | 495 |
| L | diagnostic-20261219-212755-yu3j0yn1 | diagnostic | 1 | 1 | 11 |
| L | diagnostic-20261219-212807-wwhfwzrs | diagnostic | 1 | 1 | 11 |
| L | diagnostic-20261219-212912-43682jgu | diagnostic | 1 | 1 | 11 |
| L | synthetic-20261219-213333-_4__d4rj | synthetic | 9 | 135 | 1485 |
| L | scale-20261219-215329-iw6oml5g | scale | 4 | 60 | 660 |
| L | scale-20261219-220450-2ce5c535 | scale | 1 | 15 | 165 |
| L | scale-20261219-223519-4p336r9e | scale | 1 | 15 | 165 |
| L | gpu-20261219-223159-amvofoyn | gpu | 2 | 30 | 660 |

D’s first eight folders are in [desktop cost](results/desktop-20261219/cost/), the other two in [overnight cost](results/overnight-20261220/cost/). L’s nine folders are in [laptop cost](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/cape-cost). The GPU block count is multiplied by 22 rows, 11 CPU and 11 GPU. CPU-only blocks have 11 rows. The CPU rows in GPU suites are controls and are excluded from the primary CPU grids.

The timing tables below were reconciled with the archived per-block files. Within each non-diagnostic block, candidate counts, hashes and recorded pair completeness agreed. Savings use the per-device sum of planning, execution and any measured plan upload. In the detailed grids, **wins** are positive repetitions out of five, **sample / local** gives separate medians of sampled partitions and adopted overrides, and **zero** counts repetitions with no adopted override. A median local count of zero can hide occasional adoptions. Zero = 5 is the strongest evidence that the order never changed.

### 10.2 The 100K pilot and choice of next steps

Faizan’s pilot supplied 45 blocks and 495 strategy measurements. Against GlobalSparse, CAPE-Cost won only two of the nine setting medians. Some 30–75 ms cases appeared about 8–9% faster with no local search at all. A short measurement can be sensitive to fixed costs and scheduling even when both methods execute the same order.

- In category + price W1 and W3 the laptop sampled a median 81 and 100 partitions respectively. Both had a median of zero overrides. W1 actually had no overrides in three of five repetitions and W3 in all five. A median alone cannot establish that the gate never acted.
- In category + price W2 it adopted 48. The early accounting showed about 25 ms of execution saved against about 43 ms extra planning. The net paired percentage was slightly negative.
- In brand W2 the laptop adopted five, yet execution was about 195.5 vs 189.3 ms. That observation motivated a targeted check for a plan that appeared profitable in modeled work while failing to save time.
- The pilot showed enough improvement over the original CAPE gate to continue, alongside a clear reason to keep GlobalSparse as the reference. Longer workloads, diagnostic traces, the synthetic positive control and later frozen replay were the next discriminating tests.

### 10.3 Synthetic heterogeneity sweep

The [generator](CAPE-Cost/gen/gen_synth.py) shuffles skewed, approximately Zipf-sized blocks. The parameter h is the probability a partition receives a non-base archetype. The archetypes change title vocabulary, description templating, brand and category diversity, price dispersion, or model-family similarity. Even at h = 0, sizes and realized values vary. At h = 1 every partition selects an archetype, with different archetypes across the population. There is no claim that h is an empirical measure of all real-world heterogeneity.

| Setting | D saving | D wins | D sample / local | D zero | L saving | L wins | L sample / local | L zero |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| h0_s4 W1 | +6.74% | 4/5 | 43/0 | 5 | -2.01% | 2/5 | 42/0 | 5 |
| h0_s4 W2 | -0.24% | 2/5 | 46/0 | 5 | -4.13% | 2/5 | 42/0 | 5 |
| h0_s4 W3 | -0.34% | 2/5 | 25/0 | 5 | -6.07% | 0/5 | 22/0 | 5 |
| h0_s5 W1 | -3.45% | 1/5 | 44/0 | 5 | -3.79% | 1/5 | 43/0 | 5 |
| h0_s5 W2 | +0.06% | 3/5 | 46/0 | 5 | -2.13% | 2/5 | 48/0 | 5 |
| h0_s5 W3 | +0.44% | 3/5 | 26/0 | 5 | -5.25% | 2/5 | 24/0 | 5 |
| h0_s6 W1 | -2.06% | 0/5 | 42/0 | 5 | -1.68% | 0/5 | 45/0 | 5 |
| h0_s6 W2 | -0.97% | 2/5 | 47/0 | 5 | -3.74% | 1/5 | 47/0 | 5 |
| h0_s6 W3 | +0.16% | 3/5 | 23/0 | 5 | -4.81% | 0/5 | 20/0 | 5 |
| h0.5_s4 W1 | +4.17% | 5/5 | 51/6 | 0 | +5.75% | 5/5 | 55/6 | 0 |
| h0.5_s4 W2 | +18.61% | 5/5 | 77/18 | 0 | +16.16% | 5/5 | 77/18 | 0 |
| h0.5_s4 W3 | +1.57% | 4/5 | 44/8 | 0 | +0.50% | 4/5 | 42/5 | 0 |
| h0.5_s5 W1 | +8.49% | 4/5 | 71/7 | 0 | +9.20% | 5/5 | 72/7 | 0 |
| h0.5_s5 W2 | +28.42% | 5/5 | 60/53 | 0 | +22.59% | 4/5 | 48/43 | 0 |
| h0.5_s5 W3 | -1.43% | 1/5 | 46/5 | 0 | -2.33% | 2/5 | 44/2 | 0 |
| h0.5_s6 W1 | +2.28% | 4/5 | 47/4 | 0 | +1.58% | 5/5 | 49/4 | 0 |
| h0.5_s6 W2 | +3.71% | 5/5 | 57/13 | 0 | +4.15% | 5/5 | 58/13 | 0 |
| h0.5_s6 W3 | -1.16% | 2/5 | 31/4 | 0 | -1.30% | 1/5 | 31/3 | 0 |
| h1_s4 W1 | +11.96% | 5/5 | 73/13 | 0 | +12.12% | 5/5 | 67/11 | 0 |
| h1_s4 W2 | +15.46% | 5/5 | 74/24 | 0 | +22.73% | 5/5 | 66/54 | 0 |
| h1_s4 W3 | -1.26% | 1/5 | 52/12 | 0 | -2.33% | 0/5 | 45/5 | 0 |
| h1_s5 W1 | +9.89% | 5/5 | 73/16 | 0 | +10.18% | 5/5 | 76/17 | 0 |
| h1_s5 W2 | +14.77% | 5/5 | 69/28 | 0 | +24.31% | 5/5 | 65/52 | 0 |
| h1_s5 W3 | -0.77% | 0/5 | 49/14 | 0 | -2.02% | 0/5 | 42/10 | 0 |
| h1_s6 W1 | +3.46% | 5/5 | 54/14 | 0 | +5.49% | 5/5 | 55/15 | 0 |
| h1_s6 W2 | +14.49% | 5/5 | 79/27 | 0 | +13.42% | 5/5 | 71/27 | 0 |
| h1_s6 W3 | +3.57% | 4/5 | 46/12 | 0 | +2.56% | 4/5 | 38/7 | 0 |

| h | D median across nine cells | L median across nine cells |
| ---: | ---: | ---: |
| 0 | −0.24% | −3.79% |
| 0.5 | +3.71% | +4.15% |
| 1 | +9.89% | +10.18% |

Both machines show increasing median savings. The low-h penalties differ considerably. At h = 1, W1 and W2 gained on all three data seeds on each machine. W3 lost on two seeds and won on one on each. The headline is a median across workloads that respond differently. W2 became the main mechanism test in replay and MPI, so neither of those experiments independently generalizes to every workload.

### 10.4 Real product CPU grid

The same three keys, three workloads and three sizes now form comparable grids on both machines.

| Setting | D saving | D wins | D sample / local | D zero | L saving | L wins | L sample / local | L zero |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100k_brand W1 | -1.02% | 2/5 | 10/0 | 5 | -0.54% | 2/5 | 0/0 | 5 |
| 100k_brand W2 | -2.59% | 1/5 | 43/5 | 1 | -9.22% | 1/5 | 40/5 | 0 |
| 100k_brand W3 | -1.56% | 0/5 | 12/1 | 0 | +8.76% | 4/5 | 0/0 | 5 |
| 100k_catbrand W1 | +2.44% | 3/5 | 0/0 | 5 | +8.45% | 5/5 | 0/0 | 5 |
| 100k_catbrand W2 | -1.62% | 1/5 | 12/0 | 5 | -4.63% | 2/5 | 14/0 | 5 |
| 100k_catbrand W3 | -5.73% | 1/5 | 0/0 | 5 | -7.33% | 1/5 | 0/0 | 5 |
| 100k_catprice W1 | -5.59% | 1/5 | 84/1 | 1 | -1.24% | 1/5 | 81/0 | 3 |
| 100k_catprice W2 | -0.75% | 2/5 | 177/50 | 0 | -0.33% | 2/5 | 177/48 | 0 |
| 100k_catprice W3 | -4.00% | 0/5 | 98/0 | 5 | -4.60% | 0/5 | 100/0 | 5 |
| 250k_brand W1 | -5.77% | 0/5 | 40/0 | 5 | -5.49% | 0/5 | 40/0 | 5 |
| 250k_brand W2 | -1.45% | 1/5 | 162/20 | 0 | -1.72% | 0/5 | 138/26 | 0 |
| 250k_brand W3 | -2.41% | 2/5 | 46/4 | 0 | -4.47% | 0/5 | 40/4 | 0 |
| 250k_catbrand W1 | +0.14% | 3/5 | 0/0 | 5 | +0.73% | 3/5 | 0/0 | 5 |
| 250k_catbrand W2 | -0.18% | 1/5 | 36/0 | 5 | -3.01% | 2/5 | 20/0 | 5 |
| 250k_catbrand W3 | -2.19% | 1/5 | 12/0 | 5 | -7.50% | 1/5 | 20/0 | 5 |
| 250k_catprice W1 | -3.14% | 0/5 | 164/2 | 0 | -1.62% | 0/5 | 160/6 | 0 |
| 250k_catprice W2 | -3.05% | 2/5 | 252/78 | 0 | -0.67% | 1/5 | 252/86 | 0 |
| 250k_catprice W3 | -0.08% | 2/5 | 180/1 | 1 | -1.36% | 0/5 | 181/0 | 5 |
| 500k_brand W1 | +4.64% | 3/5 | 101/0 | 5 | -2.47% | 2/5 | 120/0 | 5 |
| 500k_brand W2 | +3.44% | 3/5 | 352/65 | 0 | -1.02% | 1/5 | 352/96 | 0 |
| 500k_brand W3 | -3.03% | 1/5 | 117/6 | 0 | -5.08% | 0/5 | 125/14 | 0 |
| 500k_catbrand W1 | -5.59% | 1/5 | 35/0 | 5 | -8.59% | 0/5 | 20/0 | 5 |
| 500k_catbrand W2 | -9.57% | 2/5 | 168/0 | 5 | -1.86% | 1/5 | 200/0 | 5 |
| 500k_catbrand W3 | +3.64% | 3/5 | 60/1 | 2 | -10.88% | 0/5 | 20/0 | 5 |
| 500k_catprice W1 | -0.97% | 0/5 | 215/4 | 0 | -1.54% | 0/5 | 214/8 | 0 |
| 500k_catprice W2 | -0.21% | 0/5 | 295/94 | 0 | +0.47% | 4/5 | 295/105 | 0 |
| 500k_catprice W3 | -0.42% | 1/5 | 231/3 | 0 | -0.61% | 1/5 | 228/0 | 5 |

**How the reported desktop number changed.** The first desktop report contained 24 settings, with −1.91% vs GlobalSparse, 5/24 positive settings and 20/24 wins over original CAPE. At that point laptop coverage was already 27. The desktop overnight 500K category + price stage added W1 −0.97%, W2 −0.21% and W3 −0.42%, with one positive repetition out of 15. The complete result is −1.56% with 5/27 wins on D and −1.72% with 4/27 on L. The median changes when observations are added, even when none of the added cell medians are positive.

The computer-specific outcomes can differ. At 500K category + price W2, the laptop recorded +0.47% and four wins while the desktop recorded −0.21% and zero wins. The sizes are nested and the keys reuse offers. The unit here is a configuration of one corpus. The 27 outcomes are not 27 independent real datasets.

### 10.5 All primary comparisons and ablations

Each cell below is CAPE-Cost’s median saving relative to the named comparator, followed by the number of positive **setting medians**. Synthetic combines all 27 h, workload and data-seed cells. PDC CPU excludes the two larger desktop scale checks. GPU coverage differs between machines.

| Comparator | Host | Synthetic | PDC CPU | PDC GPU |
| --- | ---: | ---: | ---: | ---: |
| cape | D | +1.39% (21/27) | +4.60% (20/27) | +5.55% (9/9) |
| cape | L | +0.52% (17/27) | +5.76% (22/27) | +8.78% (6/6) |
| global | D | +1.73% (17/27) | -0.10% (13/27) | +21.81% (9/9) |
| global | L | +1.39% (15/27) | +0.28% (16/27) | +23.63% (6/6) |
| costPoint | D | -0.15% (10/27) | -0.25% (12/27) | +1.20% (6/9) |
| costPoint | L | -0.72% (5/27) | +0.37% (15/27) | -1.01% (2/6) |
| globalSparse | D | +2.28% (18/27) | -1.56% (5/27) | -2.20% (1/9) |
| globalSparse | L | +0.50% (14/27) | -1.72% (4/27) | -3.70% (0/6) |

The next table changes direction of comparison deliberately. Each row is the named method’s own median saving against **GlobalSparse**. Differences between these medians are not paired method-to-method estimates.

| Method | Synthetic D | Synthetic L | PDC D | PDC L | GPU D | GPU L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fixed | -143.74% | -164.05% | -61.13% | -47.74% | +14.36% | +29.82% |
| global | +0.10% | +0.38% | -2.30% | -2.22% | -26.34% | -33.06% |
| cape | +1.60% | -0.42% | -8.55% | -7.60% | -8.52% | -14.73% |
| capeH | +0.78% | -0.16% | -7.73% | -6.64% | -8.17% | -15.82% |
| capePoint | +0.50% | +0.07% | -5.65% | -7.68% | -10.40% | -14.85% |
| capeMatched | -3.23% | -5.08% | -15.23% | -21.44% | -2.38% | -3.54% |
| capeAdmission | +1.08% | -0.95% | -3.86% | -6.68% | -3.59% | -10.54% |
| capeBudget | +0.48% | +0.21% | -1.39% | -1.54% | -2.24% | -4.17% |
| costPoint | +3.42% | +0.62% | -1.36% | -1.88% | -1.89% | -2.90% |
| capeCost | +2.28% | +0.50% | -1.56% | -1.72% | -2.20% | -3.70% |

CAPE-Cost beat the original gate in 20/27 desktop and 22/27 laptop real settings. Both revised and original methods still trailed GlobalSparse at the median. Budgeted variants were substantially less costly than capeMatched on real data. Neither the advantage over the old gate nor the improvement over sparse matched search proves the extra confidence margin earned its cost. Against costPoint, the direction changes across devices and datasets. The strong Fixed GPU results also argue against treating optimization as obligatory.

### 10.6 Discovery costs and modeled opportunity

The next table isolates W2 across the real grid and the other two workloads for the final costly 500K category + price case. All values are ms. **Extra plan** = CAPE-Cost planning − GlobalSparse planning. **Exec saved** = GlobalSparse execution − CAPE-Cost execution. **Net saved** is computed per repetition from the two totals, then reduced. Discovery is already part of planning. The soft budget is a forecast, not a second charge.

| Input | Host | Extra plan | Exec saved | Net saved | Discovery | Soft budget |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100k_brand W2 | D | 4.21 | -2.27 | -6.32 | 4.14 | 4.16 |
| 100k_brand W2 | L | 2.75 | -1.23 | -19.14 | 3.65 | 3.52 |
| 100k_catbrand W2 | D | 1.52 | 0.79 | -1.04 | 1.22 | 0.99 |
| 100k_catbrand W2 | L | 2.21 | -0.91 | -3.12 | 1.52 | 0.88 |
| 100k_catprice W2 | D | 47.89 | 14.31 | -33.55 | 49.4 | 76.43 |
| 100k_catprice W2 | L | 43.43 | 24.71 | -11.87 | 43.14 | 62.94 |
| 1m_brand W2 | D | 149.04 | 1146.92 | 975.83 | 142.5 | 418.58 |
| 250k_brand W2 | D | 16.27 | -3.96 | -20.22 | 16.67 | 26.73 |
| 250k_brand W2 | L | 15.52 | -3.53 | -20.46 | 15.89 | 22.64 |
| 250k_catbrand W2 | D | 6.4 | 5.79 | -0.67 | 6.81 | 6.99 |
| 250k_catbrand W2 | L | 11.29 | -2.79 | -9.17 | 11.12 | 5.89 |
| 250k_catprice W2 | D | 133.4 | -669.5 | -802.9 | 134.68 | 493.74 |
| 250k_catprice W2 | L | 135.43 | -26.12 | -153.62 | 132.5 | 413.95 |
| 2m_brand W2 | D | 454.55 | -1401.23 | -1855.77 | 454.76 | 1759.8 |
| 500k_brand W2 | D | 74.55 | 294.69 | 216.82 | 74.75 | 112.22 |
| 500k_brand W2 | L | 61.13 | 12.42 | -47.73 | 55.67 | 95.37 |
| 500k_catbrand W2 | D | 29.75 | -88.79 | -137.92 | 31.61 | 28.46 |
| 500k_catbrand W2 | L | 23.58 | 2.22 | -21.38 | 23.65 | 22.91 |
| 500k_catprice W1 | D | 92.45 | 10.79 | -110.26 | 90.23 | 243.27 |
| 500k_catprice W1 | L | 145.46 | -21.42 | -158.07 | 153.41 | 214.45 |
| 500k_catprice W2 | D | 168.94 | -52.27 | -221.21 | 167.15 | 1969.35 |
| 500k_catprice W2 | L | 173.75 | 597.38 | 431.9 | 180.66 | 1656.54 |
| 500k_catprice W3 | D | 76.39 | 21.93 | -54.47 | 78.0 | 316.03 |
| 500k_catprice W3 | L | 60.51 | -8.82 | -70.11 | 59.87 | 279.36 |

Independent component medians can differ sharply from the median net. A negative execution saving means the selected implementation actually took longer during execution. The large 500K category + price W2 workload allowed a large budget, but the estimate of total work says little about how much of that work is avoidable by changing predicate order.

Three W2 diagnostic cases were chosen deliberately. A tests fallback on fine blocks, B examines the apparent modeled benefit on brand, and C examines an execution regression with many pairs. The audit uses a separate sample to estimate work. “Positive” counts adoptions with positive modeled savings. “In worth set” counts those also passing the audit’s worthwhile criterion. “Selected work saved” divides realized modeled gain by global modeled work. “Audit search” reoptimizes on the audit sample and is an optimistic diagnostic.

| W2 input | Host | Worth | Adopted | Positive | In worth set | Missed | Selected work saved | Audit search |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 250k_catbrand | D | 0 | 0 | 0 | 0 | 0 | +0.00% | +0.04% |
| 250k_catbrand | L | 0 | 0 | 0 | 0 | 0 | +0.00% | +0.05% |
| 250k_catprice | D | 90 | 80 | 80 | 75 | 15 | +0.45% | +3.04% |
| 250k_catprice | L | 98 | 79 | 79 | 76 | 22 | +0.49% | +2.87% |
| 500k_brand | D | 102 | 86 | 86 | 75 | 27 | +0.65% | +1.87% |
| 500k_brand | L | 144 | 105 | 105 | 94 | 50 | +1.03% | +3.21% |

Across these six rows all 350 adopted plans showed positive modeled gains. In the four nonzero rows those gains amounted to only 0.45–1.03% of modeled global work. The optimistic search estimates were also modest. The audit cannot observe a rejected plan’s counterfactual wall time and cannot prove every chosen order was faster. This was the reason for measuring frozen execution directly.

### 10.7 CUDA priority checks

| Setting | D saving | D wins | D sample / local | D zero | L saving | L wins | L sample / local | L zero |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100k_catbrand W1 | +0.46% | 3/5 | 0/0 | 5 | -0.49% | 2/5 | 0/0 | 5 |
| 100k_catbrand W2 | -0.79% | 2/5 | 0/0 | 5 | -0.55% | 2/5 | 0/0 | 5 |
| 100k_catbrand W3 | -2.53% | 0/5 | 0/0 | 5 | -1.61% | 2/5 | 0/0 | 5 |
| 250k_catbrand W1 | -0.12% | 2/5 | 0/0 | 5 | -8.80% | 1/5 | 0/0 | 5 |
| 250k_catbrand W2 | -5.12% | 0/5 | 12/3 | 0 | -5.80% | 0/5 | 20/6 | 0 |
| 250k_catbrand W3 | -2.20% | 1/5 | 0/0 | 5 | -5.84% | 2/5 | 0/0 | 5 |
| 500k_catbrand W1 | -0.07% | 2/5 | 0/0 | 5 | - | - | - | - |
| 500k_catbrand W2 | -4.09% | 0/5 | 36/15 | 0 | - | - | - | - |
| 500k_catbrand W3 | -3.86% | 2/5 | 0/0 | 5 | - | - | - | - |

All GPU rows are category + brand. D covers nine settings, L six. A strictly matched comparison restricts both to 100K and 250K. D recorded one positive median out of nine, in a case with zero local plans in all five repeats. L recorded zero out of six. The 250K W2 cases did adopt overrides and lost about 5–6% on both devices. The measured GPU control includes plan upload and uses the fastest of five timed kernels. Avoid extrapolating to an entire ingestion-to-output pipeline, or to a different GPU benchmark such as HyperBlocker.

### 10.8 Larger scale on the desktop

| Setting | D saving | Wins | Sampled / adopted | Zero |
| --- | ---: | ---: | ---: | ---: |
| 1m_brand W2 | +4.07% | 4/5 | 785/195 | 0 |
| 2m_brand W2 | -1.93% | 2/5 | 2008/780 | 0 |

The [1M/2M brand W2 run](results/overnight-20261220/cost/scale-20261220-011056-_kj3urz3/) processed ten blocks, five per size, with 11 strategies each. The progress labels `pdc_2m_brand_W2_s1_r3` and similar identify a block being processed. Printing a label only marks progress, while the final validation marker establishes completion. Temporary low utilization can arise during serial staging, calibration, skewed tails, I/O and phase changes. Utilization alone cannot diagnose a stalled run.

The 1M benefit did not persist at 2M despite more overrides. At 2M GlobalSparse itself trailed the original Global by 3.49% in median paired time and won only two of five comparisons. Storage and lookup differ. This gap remains unexplained variation that may include representation effects. These standalone checks are separate from the MPI solo layouts, which use their own rank initialization, sampling and timing.

## 11. Frozen-plan replay

### 11.1 Why another experiment was needed

A negative planning-inclusive result has multiple explanations. A good plan may be too costly to discover, the chosen order may not save execution, or the difference may be indistinguishable from normal fluctuations. The earlier diagnostics had not retained reusable executable plans. [CAPE-Replay](CAPE-Replay/README.md) therefore builds fresh plans and freezes them. It does not reconstruct the exact adaptive choices in any previous time-budgeted run.

The CPU-only harness uses CAPE-Cost’s W2 rules, hot loop and chunk construction from the `41b5fce` generation. Each input is calibrated once per planning instance. Plans are built once, recorded in `plans.tsv` and reused. Each policy runs a checked warm-up and then six timed rounds. A seeded order and cyclic rotations give each policy every position once. Loading, calibration, chunk construction, validation, logging and discovery are outside replay execution time.

| Frozen arm | Purpose |
| --- | --- |
| GlobalSparse | Optimized common plan, reference for percentages |
| globalReplay | Exactly the same table as GlobalSparse, repeated as a noise control. Account for equal planning cost despite its zero raw build time. |
| Fixed | Declared order, to test whether GlobalSparse was an unusually weak comparator |
| CAPE-Cost | Selective overrides from one frozen search |
| costPoint | Related point-deployment policy. Time budgets can still produce different coverage. |
| AuditSelected | Expensive exploratory search. For blocks with at least four pairs, draw up to 20,000 unique pairs, use half for search and the other half to accept any modeled improvement. |

AuditSelected can overfit sampled data and spends far more time planning. The final executor processes the whole input including sampled pairs. This arm provides a useful reference for a much broader search. It is neither an oracle nor an independent held-out workload.

| Case | Input | Question |
| --- | --- | --- |
| A | 250K category + brand W2 | Does the revised method fall back when no useful override is found? |
| H0 | Synthetic h = 0, data seeds 4–6 | Can a common profile produce a spurious apparent timing gain? |
| H1 | Synthetic h = 1, data seeds 4–6 | Does meaningful execution improvement survive fresh planning and balanced order? |
| B | 500K brand W2 | Can a drop in predicate counts translate into time saved? |
| C | 250K category + price W2 | Does a costly real workload with many comparisons benefit when planning is removed? |

### 11.2 Replication and checks

The first desktop and laptop series each had five run folders covering nine inputs, 324 timed measurements and 54 warm-ups. Faizan’s reported replication took about 24 minutes. The laptop used the same nine inputs and planner seed 1, giving another machine but no extra planner seeds. Overnight the desktop added h = 0 and 1 for planner seeds 2 and 3, another 12 input/seed cells. Final coverage is **21 desktop and 9 laptop cells**, 1,080 timed measurements and 180 warm-ups. There are only nine distinct input files.

| Host | Seed | Replay directory |
| --- | ---: | ---: |
| D | 1 | A-20261219-235132-v235pizl |
| D | 1 | B-20261220-003314-vpa_ots2 |
| D | 1 | C-20261220-003901-r2mb4t3h |
| D | 1 | H0-20261220-000636-r35yda9y |
| D | 1 | H1-20261220-002102-_5qw4kyg |
| D | 2 | H0-20261220-061558-e0r020bh |
| D | 2 | H1-20261220-061039-7q8__upd |
| D | 3 | H0-20261220-061711-9fh9uus5 |
| D | 3 | H1-20261220-061325-sgy945uk |
| L | 1 | A-20261220-012046-2lq1vp9s |
| L | 1 | B-20261220-012106-l0s3a5ya |
| L | 1 | C-20261220-012439-cllmh2nb |
| L | 1 | H0-20261220-011934-q4ksw_0l |
| L | 1 | H1-20261220-011709-yksem3oa |

Directories are in [desktop seed 1](results/replay-desktop/), [additional desktop seeds](results/overnight-20261220/replay/) and [laptop replay](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/replay). Use the nested `timings.csv` for raw rounds and the input’s `input.sha256` for the full digest. The following signatures agreed across the applicable hosts and seeds. The shorter input digest is an identifier here, not the verification procedure.

| Frozen input | Candidates | TP | Hash | Input SHA-256 prefix |
| --- | ---: | ---: | ---: | ---: |
| pdc_250k_catbrand | 182620 | 4710 | `1322157393101466657` | `26f9a6c59caf9e92` |
| pdc_250k_catprice | 3386934 | 6214 | `9356982100155204171` | `1a91020691bbf65b` |
| pdc_500k_brand | 734389 | 10199 | `13401684596112743341` | `f912bc9ec83f5b41` |
| synthetic_h0_s4 | 75715 | 75715 | `18022460590430332310` | `65c18ae5308305b4` |
| synthetic_h0_s5 | 76830 | 76830 | `16878907570923074197` | `7c2a4b86b6ff4952` |
| synthetic_h0_s6 | 76228 | 76228 | `16190836027665564590` | `115e40444ebea5e9` |
| synthetic_h1_s4 | 134133 | 76296 | `3699673595405353337` | `e50c5c4650f05f52` |
| synthetic_h1_s5 | 251737 | 76841 | `1495338878155193574` | `3d7aec7542225499` |
| synthetic_h1_s6 | 106655 | 76483 | `1367623092366341926` | `9288f3e7b2f52d79` |

Across these 30 cells each timing file has 42 rows including warm-ups. The recorded hash, candidates and true positives agree for each input. Each strategy occupied all six positions and its predicate counts stayed stable across timed rotations. Identical-table control counts matched GlobalSparse. Positive and negative percentages can arise even for identical executed plans.

### 11.3 All frozen-plan measurements by cell

Seed means **planner seed**. The `s4`, `s5` and `s6` suffixes identify **data seeds**. Local is CAPE-Cost’s override count. Control, CAPE-Cost, Point and Audit are median paired execution savings vs GlobalSparse. Wins counts CAPE-Cost rounds faster than GlobalSparse. Both counts rounds faster than whichever of Fixed and GlobalSparse was faster in that same round. Net 1 is projected one-use CAPE-Cost saving in milliseconds.

| Host | Input | Seed | Local | Control | CAPE-Cost | Wins | Both | Point | Audit | Net 1 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 250k_catbrand | 1 | 0 | +1.21% | +0.53% | 4/6 | 4/6 | +0.40% | +0.11% | -5.25 |
| D | 250k_catprice | 1 | 74 | -2.77% | +1.11% | 3/6 | 3/6 | +0.62% | -1.56% | 169.67 |
| D | 500k_brand | 1 | 71 | +1.72% | -0.99% | 2/6 | 1/6 | +0.33% | +1.13% | -168.95 |
| D | h0_s4 | 1 | 0 | +0.19% | +0.31% | 3/6 | 3/6 | -1.04% | -0.16% | -6.7 |
| D | h0_s4 | 2 | 0 | -0.07% | +0.08% | 4/6 | 1/6 | +0.07% | -1.33% | -3.87 |
| D | h0_s4 | 3 | 0 | -0.51% | +0.55% | 6/6 | 1/6 | -0.06% | +1.20% | -2.0 |
| D | h0_s5 | 1 | 0 | -2.78% | +0.11% | 4/6 | 3/6 | -0.56% | -2.37% | -5.66 |
| D | h0_s5 | 2 | 0 | +0.25% | +0.32% | 5/6 | 2/6 | +0.39% | +1.07% | -2.91 |
| D | h0_s5 | 3 | 0 | +0.18% | +0.05% | 4/6 | 3/6 | +0.18% | -0.62% | -13.02 |
| D | h0_s6 | 1 | 0 | -2.79% | +0.07% | 3/6 | 3/6 | +0.03% | -4.30% | -12.24 |
| D | h0_s6 | 2 | 0 | +0.36% | -0.14% | 3/6 | 3/6 | +0.19% | +0.48% | -5.89 |
| D | h0_s6 | 3 | 0 | +0.15% | +0.02% | 3/6 | 1/6 | +0.10% | +0.88% | -10.1 |
| D | h1_s4 | 1 | 25 | +3.36% | +19.40% | 6/6 | 6/6 | +16.11% | +20.35% | 255.69 |
| D | h1_s4 | 2 | 23 | -0.14% | +14.98% | 6/6 | 6/6 | +14.26% | +12.08% | 189.92 |
| D | h1_s4 | 3 | 23 | +0.07% | +14.95% | 6/6 | 6/6 | +14.96% | +14.84% | 174.05 |
| D | h1_s5 | 1 | 58 | -0.89% | +28.84% | 6/6 | 6/6 | +28.23% | +31.52% | 387.94 |
| D | h1_s5 | 2 | 21 | -2.05% | +16.06% | 6/6 | 6/6 | +16.71% | +16.59% | 158.46 |
| D | h1_s5 | 3 | 34 | +0.08% | +15.48% | 6/6 | 6/6 | +15.49% | +16.19% | 158.63 |
| D | h1_s6 | 1 | 30 | +1.19% | +18.37% | 6/6 | 6/6 | +14.94% | +16.39% | 230.69 |
| D | h1_s6 | 2 | 21 | +0.51% | +17.17% | 6/6 | 6/6 | +17.04% | +17.46% | 196.1 |
| D | h1_s6 | 3 | 33 | +0.15% | +17.10% | 6/6 | 6/6 | +16.87% | +17.50% | 208.02 |
| L | 250k_catbrand | 1 | 0 | -0.80% | -0.64% | 3/6 | 3/6 | +0.26% | -2.83% | -50.75 |
| L | 250k_catprice | 1 | 104 | +0.90% | +1.01% | 6/6 | 5/6 | +0.82% | +2.38% | 73.37 |
| L | 500k_brand | 1 | 101 | -0.54% | -0.17% | 3/6 | 3/6 | -0.07% | -0.90% | -100.3 |
| L | h0_s4 | 1 | 0 | +0.48% | -0.13% | 2/6 | 2/6 | -0.53% | -0.52% | -20.35 |
| L | h0_s5 | 1 | 0 | -1.45% | -0.11% | 3/6 | 2/6 | +1.21% | -1.46% | -27.47 |
| L | h0_s6 | 1 | 0 | -0.17% | +0.31% | 4/6 | 2/6 | +0.47% | -1.76% | -55.17 |
| L | h1_s4 | 1 | 22 | -0.75% | +20.83% | 6/6 | 6/6 | +25.25% | +28.69% | 222.24 |
| L | h1_s5 | 1 | 15 | -0.52% | +22.63% | 6/6 | 6/6 | +25.52% | +26.43% | 192.66 |
| L | h1_s6 | 1 | 8 | +0.36% | +17.31% | 6/6 | 6/6 | +18.61% | +18.96% | 153.65 |

The next table shows the positive control and all real inputs. “vs faster” is the median paired percentage against the retrospective better baseline in each round. That is an extra robustness check, not a planner that could know both outcomes for free. Extra plan and Exec saved refer to CAPE-Cost vs GlobalSparse in ms. Audit net 1 is AuditSelected’s projected one-use saving in ms. The control extremes show observed timing variability across six rotations. They are not confidence intervals.

| Host | Input | Seed | vs faster | Extra plan | Exec saved | Audit local | Audit net 1 | Ctrl min | Ctrl max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 250k_catbrand | 1 | +0.53% | 7.03 | 1.78 | 1595 | -1021.35 | -6.46% | +6.30% |
| D | 250k_catprice | 1 | +0.88% | 137.19 | 306.86 | 449 | -2803.9 | -5.02% | +6.82% |
| D | 500k_brand | 1 | -1.76% | 112.66 | -56.29 | 18228 | -4246.7 | -2.52% | +13.46% |
| D | h1_s4 | 1 | +14.88% | 12.19 | 267.88 | 996 | -1615.23 | -7.75% | +10.47% |
| D | h1_s4 | 2 | +14.43% | 10.33 | 200.25 | 996 | -1656.16 | -8.15% | +11.55% |
| D | h1_s4 | 3 | +14.81% | 10.46 | 184.51 | 996 | -1631.94 | -0.37% | +0.49% |
| D | h1_s5 | 1 | +12.03% | 18.78 | 406.72 | 890 | -1530.23 | -3.08% | +0.77% |
| D | h1_s5 | 2 | +15.82% | 29.75 | 188.2 | 998 | -1873.68 | -6.77% | +1.72% |
| D | h1_s5 | 3 | +15.41% | 7.13 | 165.75 | 997 | -1660.41 | -0.30% | +0.29% |
| D | h1_s6 | 1 | +16.03% | 10.91 | 241.61 | 995 | -1673.16 | -12.59% | +2.43% |
| D | h1_s6 | 2 | +16.39% | 30.76 | 226.86 | 997 | -1850.55 | -4.30% | +2.94% |
| D | h1_s6 | 3 | +16.61% | 9.64 | 217.66 | 996 | -1591.23 | -3.96% | +1.00% |
| L | 250k_catbrand | 1 | -0.64% | 49.02 | -1.74 | 1590 | -886.56 | -10.40% | +3.73% |
| L | 250k_catprice | 1 | +0.35% | 164.57 | 237.94 | 452 | -1306.51 | -2.33% | +7.71% |
| L | 500k_brand | 1 | -0.59% | 92.12 | -8.17 | 18401 | -3588.48 | -3.31% | +16.10% |
| L | h1_s4 | 1 | +12.23% | 24.39 | 246.63 | 939 | -1295.87 | -15.65% | +1.27% |
| L | h1_s5 | 1 | +13.20% | 45.87 | 238.53 | 930 | -1318.37 | -15.08% | +1.45% |
| L | h1_s6 | 1 | +17.05% | 54.84 | 208.49 | 995 | -1374.85 | -3.60% | +14.60% |

### 11.4 What replay settled

1. **The positive control survives.** With planner seed 1 the desktop median across three h = 1 data seeds was +19.40%, the laptop +20.83%, 18/18 wins on each. With all nine desktop data/planner combinations the median was +17.10%. CAPE-Cost beat both comparison plans in 54/54 desktop and 18/18 laptop h = 1 rounds. The strongest evidence is repeated direction across seed combinations and hardware. Six executions of a frozen plan are correlated.
2. **Few overrides can matter.** The nine desktop h = 1 cells used 21–58 of 1,000 partitions. The laptop used 8–22. In the initial desktop series 25, 58 and 30 overrides achieved +19.40%, +28.84% and +18.37%. AuditSelected used hundreds more, often close to 1,000, without a consistent corresponding gain. Its planning expense made one-use performance negative.
3. **The homogeneous control behaved as intended.** No CAPE-Cost local plans were deployed in any H0 replay cell. The desktop median of the nine cell medians was **+0.08%**, and the laptop’s three-cell median was −0.11%. All H0 CAPE-Cost one-use estimates were negative. A small positive execution value with identical orders has no local-planning explanation.
4. **The real cases remain weak even without discovery.** A used zero overrides and yielded +0.53% D and −0.64% L. B yielded −0.99% D and −0.17% L despite roughly 3% fewer predicate evaluations. C yielded +1.11% D and +1.01% L. The laptop won 6/6 vs GlobalSparse in C, while the desktop won only 3/6. These small effects sit within observed identical-plan variability. This is evidence of no consistent demonstrated benefit, not proof of equality.
5. **A hand-written comparator strengthens the synthetic result.** Fixed sometimes beat GlobalSparse. CAPE-Cost still won every heterogeneous replay round against the per-round faster comparator. That makes a weak global choice an insufficient explanation for the h = 1 effect.
6. **Confidence is unresolved.** On the laptop costPoint had larger execution savings than CAPE-Cost on all three h = 1 data seeds. Desktop comparisons vary. The larger planning-inclusive matrix also shows small mixed differences. A positive result for the full policy cannot be assigned to the margin alone.

### 11.5 Planning payback

For N unchanged executions, projected net saving is `N × median paired execution saving in ms − extra plan ms`. If the execution saving is positive, the first strictly positive projected net is a possible break-even use count. This assumes unchanged data, rules, placement and timing behavior. Cache persistence, updating records and rebuilding invalidated plans were not benchmarked.

At h = 1 all nine desktop CAPE-Cost one-use estimates were positive, about +159 to +388 ms. The laptop estimates were also positive, about +154 to +222 ms. In the first desktop series the estimated advantage ranged from +231 to +388 ms while extensive AuditSelected lost roughly 1.5–1.7 seconds on a single use. On real C the positive estimates alone are insufficient justification for building a reusable plan library because the measured execution effect itself was small. Each strategy was built only once per input/planner instance. Independent planner seeds improved desktop coverage, with planning-time variance still incompletely characterized.

**Decision after replay.** Retain the positive mechanism and negative real result side by side. Defer plan caching, larger search and another confidence redesign. Finish the distributed question with the same revised strategy and comparable shared-plan controls.

## 12. CAPE-MPI and the overnight run

### 12.1 Why build another MPI experiment?

The earlier LAN results used the original implementation and a different selection of inputs. They could not establish that CAPE-Cost scaled on a genuinely large product workload. Conversely, repeating the older code alone would leave the final planner untested under distribution. The team kept the old experiment intact and implemented [CAPE-MPI](CAPE-MPI/README.md) with four methods in each evaluation launch, Fixed, GlobalSparse, original CAPE and CAPE-Cost.

The two-host window was limited. The team chose to run the shared work before the remaining desktop-only repetitions, then let the local queue continue after the network results were received and verified. This allowed the second machine to be released while the desktop ran the remaining full stages. The extra H0/H1 replay seeds had no technical dependency on MPI.

### 12.2 Actual implementation and deviations from the planning discussion

| Design point | What ran | Why the detail matters |
| --- | --- | --- |
| Data placement | Complete input on each host, verified and staged locally | No record redistribution over MPI. Copying, loading and duplicated memory are real costs outside the processing timer. |
| Controller | In the archived two-host job, Faizan’s laptop was rank 0, `local`, 20 threads. Muhib’s desktop was rank 1, `peer`, 12 threads. | The generic README examples can use the opposite orientation. Read the run manifest. For a single-host `peer` launch the only MPI rank is again 0. |
| Calibration and test data | Synthetic h = 1 data seed 4 → seed 6. PDC 1M brand → 2M brand. W2, planner seed 1. | The earlier PDC suggestion was 500K → 1M. Actual inputs extended scale. The nested product samples overlap. |
| Capacity estimate | Median standalone GlobalSparse execution throughput on training data, three profiles per host, fixed across methods | Hardware weight and per-partition workload estimate are different quantities. The throughput estimate does not know the cost of each assigned pair. |
| Scheduler | Weighted longest-processing-time assignment by pair count, `lpt+split`, with large partitions divided into row ranges | The earlier proposed sampled `lptcost` estimator was absent from this run. It cannot be blamed for this result. |
| Predicate costs | Each rank calibrates locally and samples the full input for its global order | Earlier discussion contemplated one calibration broadcast. Local prices allow different common orders. |
| Adaptive planning | Search and budget refer to rank-owned pairs and slices | One original partition may have an override on each rank. Adding rank override counts does not yield distinct original partitions. |
| Timer | One common assignment charge per strategy scenario, then synchronized planning, execution and result reduction | Broader than the early MPI timer. Excludes process launch, staging, loading, model calibration, profile training and monitoring gathers. |

The [build adapter](CAPE-MPI/build.py) constructs a temporary translation unit from checked CAPE-Cost sites and extracts the existing assignment routine from [cape_mpi.cpp](src/cape_mpi.cpp). [Slice support](CAPE-MPI/slices.hpp) and the [driver](CAPE-MPI/driver.cpp) adjust ownership, sampling and accounting. MPI calls execute on the main thread. Rank 0 checks that each row contributing pairs is assigned once before scattering ranges. Large work units are split above total pairs divided by four times the rank count. CAPE-Cost keeps its 10% opportunity assumption and 3% soft budget per rank.

### 12.3 From the fixture to an unattended queue

1. [check.py](CAPE-MPI/check.py) exercises a known fixture, including a split block, one and two ranks, and equal and unequal weights. A local smoke launch exercises the full driver and stores output.
2. The first local synthetic pass, `synthetic-local-20261220-030913-8ok_lj2b`, generated separate training and test TSVs with 123,254 records, 1,000 partitions and 72,174,951 pairs each. A 4-thread and 8-thread calibration yielded roughly 28,078 and 42,501 pairs/ms. The single repeat validated the 12-thread local and the profiled, thread and equal layouts. It was a feasibility check.
3. The remaining local PDC pilot was superseded by a complete overnight local control. [dual_night.py](CAPE-MPI/dual_night.py) coordinated the two-host stages. The desktop waited for the partner, collected files and verified them. [overnight.py](CAPE-MPI/overnight.py) ran seven local stages only after that handoff.
4. The scripts use staged inputs, queue locks, independent logs and validation markers. Only the controller needs to show the experiment progress stream. The remote host can be working without a matching interactive terminal. For future launches inspect controller logs and rank placement, not the appearance of a window.

### 12.4 Timeline on 20 December, PKT

| Time | Recorded event |
| --- | --- |
| 03:31:47 | Desktop gate ready, `night-20261220-033147` |
| 03:36:11 | Laptop connected |
| 03:36:26 | Distributed smoke received |
| 03:38:16 | Distributed synthetic received |
| 04:44:57 | Distributed PDC received. All three stages verified. Local overnight driver started. |
| 04:45:03 | Desktop-only queue entered its first stage after the handoff |
| 06:08:50 | Desktop-only MPI PDC control passed |
| 06:10:38 | Desktop-only MPI synthetic control passed |
| 06:13:25 | H1 replay planner seed 2 passed |
| 06:15:58 | H1 replay planner seed 3 passed |
| 06:17:10 | H0 replay planner seed 2 passed |
| 06:18:23 | H0 replay planner seed 3 passed, 500K category + price started |
| 08:19:42 | Remaining 15 CAPE-Cost blocks verified. All seven local and three distributed stages complete. |

See the [desktop event log](results/overnight-20261220/mpi/desktop-20261220-033146.log), [local progress log](results/overnight-20261220/mpi/overnight/progress.log), [distributed run folder](results/overnight-20261220/mpi/night-20261220-033147/) and [corrected findings](results/overnight-20261220/README.md). Three sequential distributed stages plus seven local stages explain the ten-stage statement. The earlier single-repeat pilots and 1M/2M standalone check are archived alongside this work, outside those ten stages.

### 12.5 Counting and validating distributed results

In each full scientific suite, three repetitions × five layouts × four strategies produce 60 evaluation strategy measurements. The two suites together give 120. The two solo layouts each emit one row per strategy and the three combined layouts each emit two, for 96 evaluation rank rows per suite. Add six calibration rows to get 102. Smoke has 34 rank rows. The two desktop-only full controls each have 90 rank rows. Global wall times and signatures repeat on rank rows. Count them once per launch and strategy.

| W2 evaluation input | Pairs | Candidates | Reference matches | Output checksum |
| --- | ---: | ---: | ---: | --- |
| h = 1, seed 6 | 72,174,951 | 106,655 | 76,483 | `1367623092366341926` |
| PDC 2M brand | 1,009,781,232 | 11,623,155 | 40,647 | `13773266286261049776` |

The archived validation checked the expected input and output signatures, rank placement, assignment coverage, result consistency and regenerated summaries. No missing scheduled stage or output mismatch was found. The two-host folders preserve [synthetic raw](results/overnight-20261220/mpi/night-20261220-033147/synthetic/raw.csv) and [PDC raw](results/overnight-20261220/mpi/night-20261220-033147/pdc/raw.csv) as well as weights, manifests, paired rows and logs.

### 12.6 How to read the two-host results

For a single evaluation, total = `assign_ms + wall_ms`. The second term runs from synchronized start through planning, execution and result reduction. Each strategy is charged the common assignment once as if run separately. Strategy order was shuffled in common within a repeat and layout order was shuffled. The following definitions use the medians for the **same strategy** on laptop, desktop and combined layout.

- Speedup = `min(T_L, T_D) / T_dual`. The laptop was faster standalone for CAPE-Cost on both tests.
- Ideal combined time = `1 / (1/T_L + 1/T_D)`, assuming the measured standalone rates add without loss.
- Capacity efficiency = `ideal combined time / T_dual`. This differs from speedup divided by two for unequal machines.
- Planner effect = paired CAPE-Cost saving vs GlobalSparse in the same layout and repetition. It can be negative while speedup is positive.
- Execution imbalance = maximum rank execution time divided by mean rank execution time. It is 1 for a solo and approaches 2 for an extreme imbalance on two ranks.

### 12.7 All layouts and strategies

Times are median total ms. GS means GlobalSparse, CAPE means original CAPE, and Cost means CAPE-Cost. The final four columns refer to CAPE-Cost. Speedups are dimensionless and shown at three decimals. Headline rounding uses unrounded times.

| Suite | Layout | Fixed | GS | CAPE | Cost | Cost vs GS | Wins of 3 | Speedup | Efficiency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| synthetic | local | 1207.53 | 1212.95 | 1023.17 | 1023.4 | +15.63% | 3 | - | - |
| synthetic | peer | 1469.14 | 1378.58 | 1169.27 | 1187.48 | +12.94% | 3 | - | - |
| synthetic | equal | 660.76 | 701.42 | 590.42 | 591.62 | +14.33% | 3 | 1.73 | 92.91% |
| synthetic | threads | 792.15 | 814.27 | 657.88 | 650.55 | +19.32% | 3 | 1.573 | 84.49% |
| synthetic | profiled | 646.57 | 666.99 | 586.14 | 563.8 | +14.29% | 3 | 1.815 | 97.50% |
| pdc | local | 73884.58 | 73704.36 | 74485.8 | 74110.24 | -0.51% | 0 | - | - |
| pdc | peer | 88362.21 | 87849.92 | 88560.09 | 88665.3 | -0.91% | 0 | - | - |
| pdc | equal | 41502.35 | 41644.78 | 42854.69 | 42388.5 | -1.11% | 1 | 1.748 | 95.23% |
| pdc | threads | 52429.06 | 52439.66 | 52820.07 | 52681.0 | -0.28% | 1 | 1.407 | 76.63% |
| pdc | profiled | 48744.67 | 48809.67 | 48921.57 | 48928.81 | -0.08% | 1 | 1.515 | 82.50% |

**Primary policy.** Profiled CAPE-Cost reached 1,023.40 / 563.80 = **1.82×** on synthetic and 74,110.24 / 48,928.81 = **1.51×** on PDC. The corresponding capacity efficiencies were about 97.5% and 82.5%. Equal weights yielded **1.75×** and 95.23% on PDC, the best PDC CAPE-Cost result observed. Report this explicitly as a policy comparison. Do not combine the best policy for each dataset into a single claimed primary method.

On the two-host synthetic runs CAPE-Cost beat GlobalSparse by 14.29–19.32% across the three policies. On PDC the corresponding paired values ranged from −1.11% to −0.08%. In the equal PDC layout, Fixed itself had a median of 41.502 s and GlobalSparse 41.645 s, both below CAPE-Cost’s 42.389 s. Distribution accelerated the workload. Changing the planner did not deliver a further consistent gain there.

### 12.8 Every CAPE-Cost repetition and phase medians

Times in ms. Assign, maximum plan and maximum execution are separately reduced phase medians. They should not be summed to reconstruct the synchronized total. Different ranks can determine each maximum.

| Input | Layout | Rep 1 | Rep 2 | Rep 3 | Assign | Max plan | Max exec | Imbalance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| synthetic | local | 1021.64 | 1030.06 | 1023.4 | 0.32 | 37.08 | 983.99 | 1.0 |
| synthetic | peer | 1138.32 | 1187.48 | 1257.02 | 0.19 | 21.31 | 1165.79 | 1.0 |
| synthetic | equal | 591.62 | 578.13 | 600.89 | 5.83 | 29.9 | 567.1 | 1.065 |
| synthetic | threads | 647.2 | 650.55 | 656.98 | 3.35 | 31.91 | 615.64 | 1.153 |
| synthetic | profiled | 563.65 | 563.8 | 737.94 | 4.34 | 36.14 | 539.98 | 1.036 |
| pdc | local | 73944.12 | 74303.72 | 74110.24 | 17.29 | 474.26 | 73556.84 | 1.0 |
| pdc | peer | 88665.3 | 89873.57 | 88649.55 | 19.0 | 384.76 | 88298.25 | 1.0 |
| pdc | equal | 42388.5 | 42774.22 | 41986.61 | 95.34 | 294.65 | 42061.96 | 1.041 |
| pdc | threads | 52734.9 | 52587.4 | 52681.0 | 125.29 | 300.05 | 52199.72 | 1.343 |
| pdc | profiled | 48936.93 | 48849.07 | 48928.81 | 93.49 | 306.49 | 48490.29 | 1.232 |

The third profiled synthetic total reached 737.94 ms after two near 564 ms. It remains in the results. Profiled weighting beat thread-count weighting by the median on both inputs in this run. Three repeats and two workloads cannot establish general superiority. Equal weights won all three PDC repetitions, about 13.4% lower in median time than profiled and 19.5% lower than thread weighting.

### 12.9 Rank-level evidence

Owned pairs are the assigned workload, not emitted candidates. Execution, override and load columns are medians for CAPE-Cost. Load is recorded separately from the processing timer. Checks/pair is based on logged predicate evaluations. The per-pair unit is ns.

| Input | Layout | Host | Owned pairs | Share | Exec ms | ns/pair | Checks/pair | Overrides | Load ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| synthetic | equal | L | 36,087,475 | 50.00% | 499.59 | 13.84 | 2.432 | 12 | 396.73 |
| synthetic | equal | D | 36,087,476 | 50.00% | 567.1 | 15.71 | 2.812 | 18 | 305.76 |
| synthetic | threads | L | 45,109,416 | 62.50% | 615.64 | 13.65 | 2.311 | 17 | 396.15 |
| synthetic | threads | D | 27,065,535 | 37.50% | 449.04 | 16.59 | 3.123 | 13 | 304.73 |
| synthetic | profiled | L | 36,962,043 | 51.21% | 502.34 | 13.59 | 2.594 | 16 | 394.51 |
| synthetic | profiled | D | 35,212,908 | 48.79% | 539.98 | 15.33 | 2.641 | 13 | 319.96 |
| pdc | equal | L | 504,890,616 | 50.00% | 38888.02 | 77.02 | 4.434 | 400 | 8063.08 |
| pdc | equal | D | 504,890,616 | 50.00% | 42061.96 | 83.31 | 4.582 | 245 | 6513.54 |
| pdc | threads | L | 631,113,270 | 62.50% | 52199.72 | 82.71 | 4.48 | 496 | 8000.08 |
| pdc | threads | D | 378,667,962 | 37.50% | 25580.15 | 67.55 | 4.549 | 177 | 7187.67 |
| pdc | profiled | L | 548,947,898 | 54.36% | 48490.29 | 88.33 | 4.564 | 433 | 8140.44 |
| pdc | profiled | D | 460,833,334 | 45.64% | 30221.17 | 65.58 | 4.431 | 220 | 6627.6 |

Under PDC profiling the laptop worked for about 48.49 s and the desktop 30.22 s. Under equal weights they took 38.89 and 42.06 s. Moving roughly 4.36 percentage points of the total pair count off the laptop changed much more than the fraction of work implied by that count. The numbers pointed toward differences in the work assigned. Equal PDC loading alone took 8.06 and 6.51 s, potentially in parallel. A full deployment cost would also need startup, transfer and calibration accounting. A verified transfer volume cannot stand in for a measured transfer duration.

### 12.10 Desktop-only controls

The local driver compares one 12-thread rank with two unbound ranks sharing that CPU in a 4 + 8 split. It profiles those teams separately before running them together. Times are median total ms. `local` here is the desktop alone. The two-host rank orientation above does not apply.

| Suite | Layout | Fixed | GlobalSparse | CAPE | CAPE-Cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| synthetic | local | 1480.31 | 1459.59 | 1270.45 | 1319.85 |
| synthetic | equal | 1884.36 | 1855.37 | 1512.03 | 1533.88 |
| synthetic | threads | 1512.41 | 1473.69 | 1304.28 | 1208.26 |
| synthetic | profiled | 1521.85 | 1470.73 | 1367.8 | 1302.15 |
| pdc | local | 87185.27 | 88995.42 | 87677.05 | 87794.96 |
| pdc | equal | 113292.33 | 112585.83 | 115083.49 | 113598.35 |
| pdc | threads | 99126.24 | 98119.45 | 98495.13 | 98652.91 |
| pdc | profiled | 90434.2 | 90364.27 | 90759.51 | 89417.29 |

The local PDC single rank was faster than each two-rank alternative for CAPE-Cost. The synthetic thread split was faster in this run. The two-rank layouts share caches, memory bandwidth and physical cores. These are checks on partitioning and contention. The runs do not measure additional machine capacity and are excluded from the two-host speedup calculation.

## 13. Resolving the scheduling discrepancy

### 13.1 Three explanations considered

**First explanation — profile transfer.** The initial report inferred that rates measured on 1M brand failed to transfer to 2M. This was testable. Use the stored GlobalSparse training rates to predict standalone evaluation execution time as test pairs / training pairs per ms, then compare with the same strategy’s standalone execution. A planning-inclusive time or CAPE-Cost time would mix different effects into this check.

| Input | Host | Training pairs/ms | Forecast ms | Observed ms | Signed error |
| --- | ---: | ---: | ---: | ---: | ---: |
| synthetic | L | 60257.43 | 1197.78 | 1192.78 | +0.42% |
| synthetic | D | 57405.35 | 1257.29 | 1363.41 | -7.78% |
| pdc | L | 13689.36 | 73763.96 | 73646.29 | +0.16% |
| pdc | D | 11492.01 | 87868.14 | 87806.2 | +0.07% |

The PDC forecasts were within 0.2% on both machines. Predicted laptop capacity share was 54.36%, compared with about 54.39% from 2M standalone GlobalSparse execution. The original transfer explanation was withdrawn. The synthetic desktop estimate was less accurate. The PDC finding should remain specific to this workload.

**Second explanation — noisy sampled partition costs.** An independent review initially suspected the 32-pair `lptcost` estimate. Inspection of the actual adapter and assigned counts corrected this. The final scheduler balanced **pair counts**, with row splitting and machine weights. It made no sampled partition-cost forecast. The old experiment did contain a cost-based scheduling option, a source of confusion between generations.

**Third explanation — different work per assigned pair.** Under profiled PDC, CAPE-Cost desktop time per pair was 65.58 ns, versus 83.31 ns with equal weights. The laptop moved from 77.02 ns under equal to 88.33 ns under profiled. Both CPU frequency and work composition can change rates. Aggregate rank times alone do not identify the cause.

### 13.2 The normalized-time consistency check

For each PDC policy and strategy, divide each host’s median assigned execution time by its own standalone median execution time for that strategy. Add the two ratios. This is algebraically equivalent to weighting each host’s relative per-pair time by its assigned pair share. Retain ratios of medians over three repetitions.

| Policy | Fixed | GlobalSparse | CAPE | CAPE-Cost |
| --- | ---: | ---: | ---: | ---: |
| equal | 0.996894 | 1.001259 | 1.009242 | 1.005042 |
| threads | 0.99855 | 1.004159 | 1.000215 | 0.999353 |
| profiled | 1.007366 | 1.007533 | 1.001894 | 1.001484 |

All 12 sums lie near 1, about 0.997–1.009. This is consistent with a similar total amount of normalized work redistributed between hosts. It weakens an explanation based on both machines moving substantially in the same direction. Opposing changes in performance can cancel. A near-unit sum alone cannot rule out cache effects, locality, clock variation or different work mixes. The review therefore sought independent evidence of what the ranks were actually asked to compute.

### 13.3 Post-hoc Fixed W2 workload reconstruction

[Commit 85be317](https://github.com/Fazi5/cape-er/commit/85be317) added [work_mix.py](results/overnight-20261220/diagnostic/work_mix.py) and [work_mix.csv](results/overnight-20261220/diagnostic/work_mix.csv). The diagnostic reconstructed the assignments with archived weights and matched the per-rank pair counts to the logs. It used **Fixed** to remove per-rank plan choice as an explanation of differences. It collected no new runtime measurements.

For each rank and each of three policies, sample 300,000 assigned pairs uniformly with replacement, 1.8 million draws total, seed 426. Re-evaluate W2 in the declared order. If title edit distance is reached, count the product of the two title byte lengths. Otherwise count zero. This is the number of inner dynamic-programming cells for that predicate. Multiply the sample mean per pair by the owned-pair count to estimate total cells for the rank. Divide by the two-rank estimated total for cell share.

| Layout | Host | Sample checks | Log checks | Desc. tokens | Title ED reached | Cells/pair | SE | Pair share | Cell share | Time / solo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| equal | L | 4.64 | 4.639 | 9.56 | 18.97% | 628.33 | 2.96 | 50.00% | 53.82% | 52.89% |
| equal | D | 4.703 | 4.704 | 14.98 | 17.36% | 539.24 | 2.71 | 50.00% | 46.18% | 46.80% |
| threads | L | 4.7 | 4.697 | 10.54 | 20.89% | 673.15 | 3.01 | 62.50% | 71.90% | 70.81% |
| threads | D | 4.626 | 4.629 | 15.15 | 13.80% | 438.5 | 2.5 | 37.50% | 28.10% | 29.04% |
| profiled | L | 4.785 | 4.786 | 12.35 | 22.34% | 717.27 | 3.09 | 54.36% | 66.74% | 65.82% |
| profiled | D | 4.534 | 4.535 | 12.23 | 13.12% | 425.87 | 2.49 | 45.64% | 33.26% | 34.91% |

Sample checks and Log checks are predicate evaluations per pair. SE is the sampling standard error of average title cells per pair, not uncertainty on the timing. Time / solo is the Fixed rank’s median execution divided by its own Fixed standalone median. Use these columns with the Fixed denominator. Section 12.9 reports CAPE-Cost and cannot be substituted directly.

Under profiling the laptop received 54.36% of pairs yet an estimated 66.74% of title edit-distance cells. It spent 65.82% of its own standalone Fixed execution time. The laptop reached the predicate on 22.34% of draws versus 13.12% on the desktop. Its mean work was about 717 vs 426 cells per assigned pair. Under equal weights the laptop received 50% of pairs but an estimated 53.82% of cells. That allocation happened to approach its measured capacity share. Thread weights assigned it an estimated 71.90% of cells.

The archived laptop report records byte-for-byte reproduction of the six-row diagnostic. That checks the deterministic reconstruction on the partner system. It is not a second independent timing study. The sample establishes heterogeneous work per assigned pair for one expensive predicate. It supports the explanation that balancing counts left the critical rank with disproportionately heavy work. It cannot determine what fraction of the elapsed gap came from that predicate, and there were no per-partition timers. Description length, other tests, memory behavior and frequency remain possible contributors.

### 13.4 A single global-order exception

A further review compared Fixed and GlobalSparse predicate counts across 24 rank observations per dataset. Two solo layouts contribute six observations and the three two-rank layouts contribute 18 over three repetitions. Counts agreed in all 24 synthetic comparisons and in 23 of 24 PDC comparisons. On the desktop, equal-weight PDC repeat 2, Fixed recorded **2,375,072,604** predicate evaluations in about 41.226 s and GlobalSparse **2,013,981,053** in 43.288 s. The global plan did depart from the declared order in that case, made fewer checks and took longer. Matching totals elsewhere alone cannot prove every serialized order was identical.

Rank-local calibration can make this possible. Noise in the local costs is a plausible cause of the change, with no controlled intervention isolating it. The example reinforces two lessons. A lower predicate count is insufficient evidence of a faster plan. A rank’s local global order need not match that on the partner computer.

**Final scheduling interpretation.** Workload profiling predicted host capacity accurately on the real test. The pair-count schedule assigned uneven expensive work. A future comparison should measure the cost of estimating work as well as any reduction in imbalance. No new cost-aware MPI scheduler was implemented or evaluated in this final round.

## 14. Corrections and limits of the evidence

### 14.1 Decision and correction log

| Earlier interpretation or practical question | Evidence that changed the answer | Conclusion to carry forward |
| --- | --- | --- |
| Recreate every old experiment before using the LAN? | A common signature plus selected cross-machine repetitions tested correctness and the principal comparisons. Several old batches had different timers or anomalies. | Reproduce the relevant baselines first. Preserve the old evidence and explicitly quarantine suspect timings. |
| The draft’s throughput and peak speedups establish a general benefit | Gains changed with h, W1–W3, block size, baseline, aggregation and timer. | Name the workload, reference and timing scope beside each result. |
| The existing Global implementation represents a measured HyperBlocker baseline | It was an internal CAPE control. The external example used a different plan path. | Only the isolated DBLP-ACM adapter is a measured external integration. |
| Expand WDC ×10 for the main realistic result | Perturbing offers grows the workload and changes the distribution. | Use natural PDC subsets as the main product evidence, with WDC expansion in the supplement. |
| A 3 GB replica indicates a truncated source | The prepared runner alone was 3.273 GB, with a distinct 5.114 GB compressed corpus and additional files. | Name the artifact and verify its own manifest. The excluded 11 subset files were accounted for. |
| Possible CUDA install overlap invalidated the whole first LAN study | Outputs were intact. A tail timing could still have been affected. Separate additional observations exist. | Preserve both series. No claim that overlap was harmless or that it actually caused a particular slowdown. |
| End the original PDC study at 500K or wait for all 2M combinations? | The mechanism was already visible. Later checks could target the large brand W2 case without paying for every legacy strategy. | The legacy queue was intentionally capped. The later scale work is a separate study. |
| A winning CAPE row proves specialization | Some apparent wins had no overrides. The storage-matched baseline removed much of the advantage. | Inspect zero-local repetitions. GlobalSparse is the primary revised reference. |
| Fix confidence alone to recover planning | Search and rejection cost were large relative to estimated avoidable work. | Admission and budgeting reduced waste. The final margin lacks a consistent separate benefit. |
| Larger product workloads should make local planning pay | The standalone desktop 1M gain reversed at 2M. The complete PDC grid and MPI comparisons remained weak. | More work does not imply more avoidable work. |
| The first desktop 24 settings and laptop 27 were directly comparable | 500K category + price was initially absent from D. | Use matched 27-setting CPU grids. Keep the original dated summary for provenance. |
| Replay proves a reusable plan library would help | Frozen plans kept the h = 1 effect but the three real tests gave weak evidence even before planning. | Payback estimates are projections. No plan cache or production reuse trial was built. |
| A one-seed replay might be a lucky planning draw | The desktop added planner seeds 2 and 3 across three data seeds. All 54 h = 1 rounds beat both baselines. | Report +17.10% across nine desktop cells. Label +19.40% as the initial seed-1 comparison. The laptop has one planner seed. |
| H0 has a measurable small saving | The corrected desktop median is +0.08%, with zero overrides in every cell. | Treat it as a fallback and timing control. |
| Report 1.82× and 1.75× as one scheduler’s results | Those numbers select different policies. | Profiled is primary at 1.82× and 1.51×. Equal achieved 1.75× on PDC. |
| The 1M machine profile failed on 2M | Standalone GlobalSparse execution predictions on PDC were within 0.2%. | Distinguish aggregate machine capacity from the work assigned. |
| A 32-pair cost estimator made bad assignments | The final scheduler was pair-count LPT with splitting. | A sampled work estimator is a future comparison. It did not run here. |
| The normalized-time sum proves the cause | Opposing changes can cancel. A later Fixed diagnostic independently observed unequal work composition. | Report both checks and their limits. Quantifying the causal time contribution requires more instrumentation. |
| Fixed and GlobalSparse always used the same order | One PDC desktop rank showed fewer checks and slower execution with GlobalSparse. | Rank-local prices can change the plan. Exact coefficients and order traces were absent from the MPI log. |
| A small GPU or two-PC result transfers to the entire application | Timers exclude some combination of preparation, transfer, startup, calibration or loading. | Use explicit timer names. Do not manufacture an ingestion-to-results duration from nonconcurrent medians. |

### 14.2 Threats to validity

- **Coverage.** Synthetic archetypes deliberately create different opportunities. W2 was chosen as a mechanism test after inspecting results. DBLP-ACM is a small two-similarity suffix problem. PDC uses one corpus and related keys. These tests cover specific workloads.
- **Reference quality.** Product clusters, predicted categories and proxy fields are imperfect. Missing brands, unmatched currencies and truncated attributes can change predicate behavior. Equality across plans says nothing about links lost by blocking or downstream resolution quality.
- **Sampling and model uncertainty.** Calibration varies with the system, local validation can overlap the global sample, and repeated decisions are correlated. A positive model audit is weaker evidence than a measured speedup.
- **Time and hardware.** WSL scheduling, hybrid cores, power limits, caching, initialization, memory bandwidth and frequency can vary between runs. Thermal state and the effect of every background process were not independently measured. Short timings and best-kernel selection are particularly sensitive.
- **Experimental units.** Five repeats improve timing estimates. Six rotations improve position balance. Neither adds independent data populations. The same plans recur across replay rounds, PDC subsets are nested and each host contributes observations from one physical system.
- **External implementation.** Common safety fixes were necessary for the full-length DBLP test. Only the bounded stock executable was checked independently. The repository cannot by itself reproduce a private third-party overlay.
- **Distribution.** One two-host network, replicated data and one main rule workload limit extrapolation. Rank-local global orders and split ownership differ from centralized planning. The work-mix diagnostic was proposed after examining results and examines one expensive operation under Fixed.
- **Change history.** The project accumulated hypotheses and controls as evidence arrived. Describe pilot choices, extensions, and post-hoc checks. Do not present them as a fully prespecified validation plan.

### 14.3 What was intentionally left for later

A coordinator sending partitions on demand, work-predictive split scheduling, broader external workloads, a reusable plan library, larger distributed clusters and standalone confidence-theory claims were not completed. More legacy parameter sweeps and expanding every real workload to 2M were deprioritized. No result should imply that these lines of work failed experimentally. They were outside the final tested scope.

## 15. Evidence inventory and reproduction notes

### 15.1 Finding the source of a number

The versioned [evidence tree](https://github.com/Fazi5/cape-er/tree/2e8d21a/results) provides the common baseline even when the laptop directory is absent from a working copy. Repository-relative links resolve in a checkout containing the referenced desktop files. Local-only files are named separately below. The earlier working draft and review notes contain superseded interpretations. Use the checks and denominators in this record when reconciling them.

| Claim family | Primary evidence and reading rule |
| --- | --- |
| Legacy performance and warnings | [results/findings.md](results/findings.md), original `batch*.csv` and [historical plots](results/figures/). Inspect exact variant, aggregation and timer before reusing a number. |
| Original reproduction | [results/repro](results/repro/). Use R0 signature, R1 paired comparison, R2 thread totals, R2b serial model vs execution, R3 audit and R4 GPU records. |
| Early two-host policy history | `results/multinode_20261219_162435.*`, `multinode_profiled_20261219_163948.*` and `multinode_oos_20261219_170714.*`. Split by strategy, layout, input and repeat. |
| Product inputs | [pdc2020c-inputs.csv](results/pdc2020c-inputs.csv) for counts, local runner manifest for full input SHA-256. |
| Desktop legacy PDC | [queue](results/desktop-20261219/queue/) summary, report and audit, then the raw size directories. Distinguish P1 CPU, P2 diagnostics and P3 devices. |
| Desktop CAPE-Cost | [December 19](results/desktop-20261219/README.md) plus [December 20 extension](results/overnight-20261220/cost/). The original partial summary remains historically correct for its scope. |
| Laptop CAPE-Cost | [Stages and scripts](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/cape-cost) and [analysis report](https://github.com/Fazi5/cape-er/blob/2e8d21a/results/laptop-20261220/cape-cost/analysis/REPORT.md). Stage A pilot, B1–B3 diagnostics, C synthetic, D1–D3 scale, E GPU. |
| Desktop replay | [Initial results](results/replay-desktop/README.md), [additional planner seeds](results/overnight-20261220/replay/). Group by input and planner seed, exclude repeat zero. |
| Laptop replay | [Report](https://github.com/Fazi5/cape-er/blob/2e8d21a/results/laptop-20261220/replay/REPORT.md), [45 cross-machine comparisons](https://github.com/Fazi5/cape-er/blob/2e8d21a/results/laptop-20261220/replay/cross_machine_comparison.csv), input integrity, raw rounds and plotting code. |
| External GPU study | [Desktop](results/hyperblocker-dblp/) and [laptop](https://github.com/Fazi5/cape-er/tree/2e8d21a/results/laptop-20261220/hyperblocker-dblp). Use the same bucket count, dataset, seed and block before comparing variants. |
| CAPE-MPI | [Full night](results/overnight-20261220/mpi/night-20261220-033147/), [all local controls](results/overnight-20261220/mpi/) and [diagnostic](results/overnight-20261220/diagnostic/). Use rank zero once for a global total. Use both ranks for work distribution. |

The 19 CAPE-Cost directories in section 10 contain 328 planned blocks on D and 303 on L, corresponding to 4,103 and 3,663 strategy rows with the diagnostic and additional GPU reference rows counted. These are inventory counts, not independent evidence counts. The replay, external GPU and MPI archives use different row units and must not be added to manufacture one sample size.

### 15.2 Integrity checks

For this compilation the three stored checksum lists below were checked against the file contents in the Git tree at `2e8d21a`. The SHA-256 column fingerprints the **list itself**. The entry count excludes that list. Together 910 listed files matched. This checks archive integrity against the recorded digests. It cannot retrospectively verify the machine state while a timing was recorded.

| Under results/ | Entries verified | SHA-256 of list |
| --- | ---: | ---: |
| laptop-20261220/SHA256SUMS | 690 | `892edd69444c2fc8494352f7e83f740ca96c5d22b8424a53242a74a9c4fc9b1c` |
| overnight-20261220/SHA256SUMS | 169 | `f2b017d4909f568af28e5618a8998ad1e0bf1c4166759ff247c6d888fa9ca3e1` |
| replay-desktop/SHA256SUMS | 51 | `5853edf2b41311789723ed346d4aff47cea270449892787a4246fc7a31e02f66` |

The overnight list grew from 167 entries at the first archive to 169 with the diagnostic script and six-row CSV. The corrected README supersedes earlier explanatory wording. The [laptop package README](https://github.com/Fazi5/cape-er/blob/2e8d21a/results/laptop-20261220/README.md) describes the excluded datasets, binaries, kit and overlay. The overlay SHA-256 recorded by the partner is `790b851c5bd1d86a763551401d46d25547bc17cdf086fa4bc4eff6ebaa280635`. The laptop package was roughly 13 MB and its 690 files plus list were added in a separate results commit.

To check a clean Linux or WSL checkout containing all three folders, run these read-only checks from the repository root. A missing laptop directory on the older desktop revision is a checkout difference. The frozen tree can be inspected directly if it is already present as a Git object.

```bash
git log -1 --format="%h %s" 2e8d21a
git diff --stat 85be317 2e8d21a
git ls-tree --name-only 2e8d21a:results/laptop-20261220
(cd results/replay-desktop && sha256sum -c SHA256SUMS)
(cd results/overnight-20261220 && sha256sum -c SHA256SUMS)
(cd results/laptop-20261220 && sha256sum -c SHA256SUMS)
```

On the Windows desktop checkout, the native Git client showed no tracked modifications during this review. WSL Git reported differences in 47 tracked paths. Comparing the bytes of those files against HEAD after normalizing CRLF to LF removed all 47 differences. Avoid staging unrelated line-ending changes during analysis. For checksum work, prefer the actual Git object bytes or a checkout retaining the recorded endings.

For an existing checkout with the commit in Git but the laptop directory absent on disk, the following Python 3 check reads the archived bytes without changing branches, staging files or overwriting local work. It verifies only the three named lists. Missing entries or digest discrepancies cause an error.

```bash
python3 -B - <<'PY'
import hashlib
import io
import subprocess
import tarfile

rev = "2e8d21a2bc549511b6a9392d7c2e3f1425c3dff5"
for folder in ("replay-desktop", "overnight-20261220", "laptop-20261220"):
    base = "results/" + folder + "/"
    buf = subprocess.check_output(["git", "archive", rev, base])
    with tarfile.open(fileobj=io.BytesIO(buf)) as archive:
        manifest = archive.extractfile(base + "SHA256SUMS").read().decode("utf-8-sig")
        count = 0
        for line in manifest.splitlines():
            if not line.strip():
                continue
            expected, name = line.split(maxsplit=1)
            name = name.removeprefix("*").removeprefix("./")
            payload = archive.extractfile(base + name).read()
            if hashlib.sha256(payload).hexdigest() != expected:
                raise ValueError(base + name)
            count += 1
        print(folder, count, "verified")
PY
```

### 15.3 Reading raw files without repeating past mistakes

1. Identify the revision, host, run directory, suite, device, dataset, key, workload, data seed, planner seed, repeat, strategy and baseline. Missing values can be structural. A laptop GPU 500K result is absent, not zero.
2. Verify completion and the input digest first. Check the expected number of per-block rows and candidate signatures. Keep startup tests, smoke data, warm-ups, diagnostics, training and timing separate.
3. Parse the original unquoted multi-field labels with care. Later manifests list expected labels. Match rows within the same block instead of pairing adjacent rows, because policy order is shuffled.
4. Compute a paired contrast before group medians. For a cell win inspect the sign of the unrounded median. Keep absolute reference times, elapsed discovery and count of no-override repeats. Avoid ratios of medians when quoting median paired savings.
5. For replay, compare the control and GlobalSparse predicate counts, check unique positions 1–6 or the equivalent stored indexing, omit repeat zero and group by plan build. For MPI, exclude calibration layouts from evaluation and avoid summing repeated global timings. Check host labels before assigning CPU names.
6. For HyperBlocker, split stock from integrated arms. Group full and bounded inputs separately. The primary metric is `run_ms`. Process wall, planner and overlapping kernel event durations are alternative diagnostics.
7. Attach source path, digest, filter and unit to paper figures. Keep the raw decimal values until the last formatting step. For example, PDC profiled speedup is about 1.51465×. Rounding a displayed 1.515× again would give an incorrect 1.52× headline.

### 15.4 Reproduction entry points

These commands describe the experimental path for future use. They are not a request to restart the old queues. The following are **previews** from the repository root in an Ubuntu staging checkout. They omit execution flags. Use a valid runner path and a fresh output area before launching new research measurements.

```bash
export CAPE_PDC_DIR=/mnt/c/Work/PDC/PDC2020-C/runner
(cd CAPE-Cost && python3 -B bench.py --suite pilot --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite synthetic --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite diagnostic --sizes 250k --keys catbrand --workloads W2 --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite scale --sizes 250k 500k --keys brand catbrand --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite scale --sizes 250k 500k --keys catprice --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite scale --sizes 1m 2m --keys brand --workloads W2 --threads 12)
(cd CAPE-Cost && python3 -B bench.py --suite gpu --sizes 100k 250k 500k --keys catbrand --threads 12)
(cd CAPE-Replay && python3 -B run.py A --threads 12)
(cd CAPE-Replay && python3 -B run.py H1 --threads 12 --seed 2)
(cd CAPE-MPI && python3 -B bench.py synthetic --threads 12 --profiles 3 --repeats 3)
```

Use each saved manifest and command log for an exact historical invocation. The grouped previews can combine stages that were run separately. The [CAPE-Cost guide](CAPE-Cost/README.md), [replay guide](CAPE-Replay/README.md) and [MPI guide](CAPE-MPI/README.md) explain explicit execution, dependencies, locking and remote configuration. A local MPI preview does not configure a remote host. Replicating the night requires mutually reachable WSL machines, compatible Open MPI, the correct interface and subnet, working SSH configuration, verified source and input paths on each host, and the actual host orientation. The recorded setup and cleanup scripts are historical operational aids. No network credential, private key or live address is needed in the paper. Completion of any machine-specific cleanup should be verified separately.

To regenerate only the work-mix diagnostic with the original input and compatible compiler, use the check below. This performs sampling and compiles a temporary helper, outside the measured benchmark series. A matching run emits no diff. Random draws can vary between standard library implementations.

```bash
export CAPE_PDC_DIR=/mnt/c/Work/PDC/PDC2020-C/runner
archive=results/overnight-20261220
python3 -B "$archive/diagnostic/work_mix.py" | diff -u "$archive/diagnostic/work_mix.csv" -
```

### 15.5 Material to retain outside the repository

| Location or artifact | Why it matters |
| --- | --- |
| `C:\Users\PC\Downloads\CAPE-ER_Research_Project_Proposal.pdf` | Original research objectives and title. Identify it by the digest in section 1. |
| `C:\Work\PDC\CAPE-ER-pre-run-audit.md` and `CAPE-ER-proposal-review.md` | Pre-run checks and the first proposal-based research plan. |
| `C:\Work\PDC\PDC2020-C\` | Raw compressed sources, category files, manifests, preparation utilities, alternative subsets and actual runner TSVs. |
| `C:\Work\PDC\PDC-desktop\` | Interrupted attempts, queue scripts, startup errors, verification and `confidence-gate-review.md`. |
| `C:\Work\PDC\HyperBlocker-audit\` and `HB-replica.tar.gz` | Pinned external checkout, method notes, data checks, private integration code and replication kit. |
| `C:\Work\PDC\CAPE-overnight-analysis-20261220.md` and local diagnostic copies | Historical reasoning. Prefer the corrected version in `results/overnight-20261220/` for claims. |
| Partner `C:\programs\PDC\` | Original laptop result folders, driver logs and archives. Use the checked-in laptop package as the shared reference. |
| `paper/revision/README.md` and `paper/revision/outline.tex` | Local proposal review, updated paper plan and editable figure placeholders. These working files are separate from the frozen evidence commit. |

An archive of notes does not preserve the omitted datasets or third-party patch itself. The external assets and their permissions must accompany any future full reproduction. No publication of those materials follows from recording their checksums.

## 16. Paper structure and handoff

### 16.1 Working title and argument

**When Does Partition-Specific Planning Pay Off in Parallel Entity Blocking?**

The manuscript should start with two questions that the proposal already made important. Can a local plan save enough work to justify its discovery? Can the confidence decision improve over simpler rules? The distributed result adds a related systems question. Can machines with different capacities share this workload, and what prevents an apparently sensible assignment from balancing execution? The connection is that a partition’s execution cost and its opportunity for reordering are different properties.

A compact statement of the finding follows.

> Selective partition planning recovered its overhead on strongly heterogeneous synthetic workloads, with median time savings near 10% on each of two machines. Across three blocking keys, three rule workloads and three sizes of real product data, the shared plan remained competitive. Frozen replay preserved a substantial synthetic gain and showed no consistent real execution advantage. The confidence margin did not consistently improve on a point estimate. Profiling enabled two-host speedups of 1.82× on synthetic and 1.51× on product data. A workload reconstruction showed that balancing pair counts could leave one rank with a disproportionate share of expensive edit-distance work.

### 16.2 Section order

| Manuscript section | Approximate main-text share | Evidence and purpose |
| --- | ---: | --- |
| 1. Introduction | 10% | Motivate the common-plan assumption, ask RQ1–RQ3 and state the negative product result in the abstract. |
| 2. Background and formulation | 10% | Short-circuit Boolean plans, reuse, cost of planning and the earlier [adaptive filter ordering literature](https://doi.org/10.1145/1007568.1007615). Distinguish published HyperBlocker from its released example. |
| 3. Selective planning | 15% | Original gate, sparse control, admission, budgeting, paired decision, confidence limits and fallback. |
| 4. Implementation and protocol | 15% | Inputs, exact rules, hosts, device-specific timing, MPI ownership, seeds, repetitions, correctness checks and aggregation. |
| 5. RQ1 and RQ2 | 22% | Primary planning-inclusive comparison first, simpler original controls, ablations, real grid and frozen replay. |
| 6. Mechanism and RQ3 | 15% | Planning overhead and limited avoidable work. Separate CPU scaling from two-PC policy comparisons and the post-hoc work sample. |
| 7. External evaluation and threats | 10% | DBLP-ACM, GPU findings, proxy fields, correlated trials, calibration, excluded phases and scope. |
| 8. Conclusion | 3% | Answer the three questions concisely. State the most informative next experiment. |

### 16.3 Consolidated results and figures

The agreed division of work was for Faizan’s side to consolidate measurements, figures and a master claim table. Muhib’s side would prepare methods, structure and an independent numerical cross-check. The following is the **handoff specification**. The archived laptop results, earlier plots and draft outline do not establish delivery or approval of the final consolidated figure package.

| Intended file under `paper/revision/figures/` | What to show | Validation |
| --- | --- | --- |
| `01-heterogeneity.pdf` | CAPE-Cost, original CAPE and ablations against GlobalSparse by h, workload and host | Nine cells per h and host. Preserve the W3 exceptions and zero line. |
| `02-replay.pdf` | Six execution rotations, identical-plan control, synthetic and A/B/C cases | Nine desktop vs three laptop seed cells per synthetic level. No warm-ups. |
| `03-real-grid.pdf` | Two complete CPU grids, 27 settings per host | Mark all-zero, mixed and nonzero adoption separately. Exclude the standalone 1M and 2M checks. |
| `04-planning.pdf` | Extra planning and execution saving in ms, paired net | Include rejected work, avoid adding overlapping worker time and state whether medians are paired. |
| `05-scaling.pdf` | Both standalone hosts and equal, thread and profiled layouts | Three repetitions, faster same-policy standalone baseline, primary profiled result and equal PDC result. |
| `06-work-mix.pdf` | Pair share, title-cell share and normalized execution | Fixed W2 only. Label the post-hoc 300K draws per rank and policy. |
| `07-hyperblocker.pdf` | Paired run times on two GPUs | Full eight-bucket comparison primary. One and 32 as sensitivity, bounded stock check separate. |
| Master claim table | One line per numerical claim and figure panel | Commit, path, file SHA-256, filter, metric, strategy, baseline, pairing, aggregation, unit and sample count. |

### 16.4 Final review checklist

- [x] Match the research questions to the original proposal and distinguish work completed from optional extensions.
- [x] Preserve historical negative results, failed attempts, partial summaries and the reasons they changed.
- [x] Separate timing definitions, input size, output quality, workload assignment and planner improvement.
- [x] Reconcile both 27-setting grids, the two larger desktop checks, replay seed coverage, both HyperBlocker replications, and the overnight MPI archives.
- [x] Preserve the correction on profile transfer and the independent fixed-order diagnostic.
- [ ] Reconcile the incoming consolidated figures and master claim table against the sources in section 15. Flag a changed denominator or timer before revising the prose.
- [ ] Complete the literature comparison, citation checks, author review, venue format and final manuscript. The previous seven-page paper, original writing notes and historical figures are reference material.
- [ ] Confirm that the private input manifests, original preparation assets, external adapter and local working manuscript are backed up wherever full future reproduction is required.

**Recommended stopping point.** Freeze the tested implementation and use the existing evidence to write the paper. If a further experiment becomes possible, compare pair-count scheduling with an inexpensive estimate of actual work on held-out inputs. Charge its preprocessing time, collect per-partition or per-slice timings and compare all policies under the same data, order and host conditions. That would address a measured limitation directly. A further planner revision should first demonstrate a real workload where an alternative order has enough measured execution value to fund the added search.
