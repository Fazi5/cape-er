# Desktop experiments, 19 December 2026

[Original PDC report](queue/report.md) covers the three verified sizes through 500K at e7ccde6. The queue was intentionally capped. Only completed stages are included.

The cost directory holds eight validated runs of CAPE-Cost at 41b5fce. Each contains raw CSVs, command log, manifest and completion marker. The archives omit binaries and duplicate source snapshots. Use the manifest source hashes and recorded revision. Data files are external.

- 24 CPU PDC configurations across pilot and scale. CAPE-Cost won 20 against cape and 5 against globalSparse by median paired time.
- Synthetic median savings against globalSparse across nine seed/workload settings per heterogeneity level were -0.24%, +3.71% and +9.89% at h=0, 0.5 and 1.
- GPU CatBrand runs include 495 GPU measurements and 495 CPU references. CAPE-Cost beat globalSparse in one of nine settings. Paired savings charge plan upload.
- Three single-block W2 diagnostics report modeled work. Keep them separate from timing comparisons. Model savings do not establish measured execution savings.

Use paired.csv for within-block differences and summary.csv for medians by configuration. Positive savings indicate faster execution including planning. PDC sizes overlap. Repeats measure timing variation on the same data.
