# PDC2020-C desktop experiments

Only completed sizes that passed verification are listed. Each size uses the unmodified CAPE runner and the original TSVs. The first transfer-overlapped GPU attempt is excluded.

Source revision e7ccde670a2d2939bab2e174c2c18da6f9271973.

The [summary CSV](summary.csv) includes all strategies. Positive savings mean less time than global. Paired percentage changes are computed before aggregating. A negative value means slower. Total time includes planning. Model calibration and data loading are separate.

The inputs are nested samples. Timings at each size reuse one data sample and planner seed. Do not interpret repetitions as independent datasets.

[pilot-20261219-192324-ZmLw](../pilot-20261219-192324-ZmLw/summary.csv)

[250k-20261219-193108-vX5O](../250k-20261219-193108-vX5O/summary.csv)

[500k-20261219-200316-p1Ig](../500k-20261219-200316-p1Ig/summary.csv)

## CPU comparisons

Three paired repetitions through 500K and two for 1M and 2M. Category plus price inputs over four billion pairs are skipped by the runner.

| Input | Workload | Global ms | CAPE ms | CAPE planning ms | CAPE savings | Local plans | Candidates | Within-block recall | Est. overall recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100k_brand | W1 | 48.78 | 50.28 | 27.69 | -5.55% | 0 | 135,881 | 72.42% | 29.61% |
| 100k_brand | W2 | 240.06 | 255.24 | 32.72 | -5.43% | 67 | 30,766 | 48.13% | 19.68% |
| 100k_brand | W3 | 42.00 | 50.47 | 25.76 | -20.16% | 7 | 15,485 | 52.26% | 21.36% |
| 100k_catbrand | W1 | 36.11 | 25.03 | 19.06 | +23.53% | 0 | 132,123 | 74.62% | 25.62% |
| 100k_catbrand | W2 | 73.67 | 75.27 | 21.08 | -5.13% | 0 | 29,569 | 51.72% | 17.76% |
| 100k_catbrand | W3 | 28.84 | 30.49 | 19.32 | -12.65% | 0 | 13,219 | 57.86% | 19.87% |
| 100k_catprice | W1 | 498.29 | 555.68 | 52.16 | -7.50% | 9 | 11,431,819 | 74.73% | 32.08% |
| 100k_catprice | W2 | 4365.93 | 4380.91 | 87.29 | +0.63% | 105 | 536,547 | 54.34% | 23.33% |
| 100k_catprice | W3 | 533.20 | 544.25 | 29.39 | -2.43% | 2 | 240,297 | 56.91% | 24.43% |
| 250k_brand | W1 | 166.70 | 173.29 | 36.29 | -5.12% | 0 | 849,719 | 71.44% | 28.70% |
| 250k_brand | W2 | 1403.00 | 1440.19 | 70.51 | -2.71% | 214 | 189,183 | 46.49% | 18.68% |
| 250k_brand | W3 | 161.58 | 173.05 | 37.85 | -7.10% | 18 | 90,556 | 50.83% | 20.42% |
| 250k_catbrand | W1 | 60.10 | 62.64 | 27.42 | +1.29% | 0 | 825,885 | 73.49% | 24.86% |
| 250k_catbrand | W2 | 357.00 | 377.71 | 49.44 | -5.80% | 0 | 182,620 | 49.83% | 16.85% |
| 250k_catbrand | W3 | 74.60 | 77.13 | 27.15 | -2.61% | 2 | 76,950 | 56.14% | 18.99% |
| 250k_catprice | W1 | 3104.85 | 3109.00 | 109.06 | -2.12% | 17 | 71,294,076 | 72.99% | 30.75% |
| 250k_catprice | W2 | 27420.02 | 27696.64 | 126.20 | +3.73% | 126 | 3,386,934 | 52.78% | 22.23% |
| 250k_catprice | W3 | 3348.85 | 3478.34 | 40.25 | -1.16% | 2 | 1,499,272 | 55.39% | 23.34% |
| 500k_brand | W1 | 612.68 | 638.15 | 71.30 | -4.17% | 0 | 3,345,797 | 72.09% | 28.38% |
| 500k_brand | W2 | 5603.03 | 5806.72 | 146.81 | -3.83% | 940 | 734,389 | 45.93% | 18.08% |
| 500k_brand | W3 | 632.06 | 655.19 | 71.72 | -3.66% | 33 | 347,999 | 50.94% | 20.06% |
| 500k_catbrand | W1 | 187.94 | 184.14 | 46.03 | +2.02% | 0 | 3,262,003 | 74.10% | 24.60% |
| 500k_catbrand | W2 | 1376.57 | 1506.40 | 92.34 | -5.82% | 0 | 708,705 | 48.96% | 16.26% |
| 500k_catbrand | W3 | 229.85 | 226.04 | 42.04 | +2.38% | 8 | 291,477 | 56.08% | 18.62% |
| 500k_catprice | W1 | 11633.19 | 11729.43 | 108.90 | -0.83% | 11 | 285,155,888 | 73.25% | 30.71% |
| 500k_catprice | W2 | 107796.65 | 107827.55 | 152.15 | -0.03% | 166 | 13,390,238 | 52.85% | 22.16% |
| 500k_catprice | W3 | 13404.71 | 13388.13 | 66.85 | -0.05% | 3 | 5,833,149 | 55.77% | 23.38% |

## GPU comparisons

One launch of the GPU driver per workload and size uses the fastest of five timed kernels after warmup. GPU total adds CPU planning and excludes transfers. The CPU reference rows in the CSV belong to this GPU phase and are distinct from the P1 CPU trials.

| Input | Workload | Global ms | CAPE ms | CAPE planning ms | CAPE savings | Local plans | Candidates | Within-block recall | Est. overall recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100k_catbrand | W1 | 21.41 | 18.66 | 17.38 | +12.85% | 0 | 132,123 | 74.62% | 25.62% |
| 100k_catbrand | W2 | 23.20 | 22.86 | 16.01 | +1.49% | 1 | 29,569 | 51.72% | 17.76% |
| 100k_catbrand | W3 | 34.91 | 24.70 | 14.50 | +29.24% | 0 | 13,219 | 57.86% | 19.87% |
| 250k_catbrand | W1 | 28.88 | 22.13 | 19.24 | +23.34% | 0 | 825,885 | 73.49% | 24.86% |
| 250k_catbrand | W2 | 59.91 | 54.74 | 17.45 | +8.62% | 4 | 182,620 | 49.83% | 16.85% |
| 250k_catbrand | W3 | 24.43 | 20.14 | 16.36 | +17.53% | 0 | 76,950 | 56.14% | 18.99% |
| 500k_catbrand | W1 | 40.05 | 30.42 | 21.78 | +24.03% | 0 | 3,262,003 | 74.10% | 24.60% |
| 500k_catbrand | W2 | 177.48 | 182.30 | 21.41 | -2.71% | 21 | 708,705 | 48.96% | 16.26% |
| 500k_catbrand | W3 | 38.30 | 31.65 | 18.16 | +17.35% | 0 | 291,477 | 56.08% | 18.62% |

## Reading recall

Within-block recall uses only reference links inside the blocks. Overall recall multiplies this rounded value by blocking recall from the input manifest. The approximation accounts for links dropped before evaluation. Cluster IDs serve as noisy reference labels.

## Decision audit

The [P2 audit](audit.csv) uses model estimates on separately evaluated pairs. It does not measure the wall-clock gain from a local decision.
