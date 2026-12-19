# Desktop W2 replay findings

The [replay implementation](../../CAPE-Replay/README.md) at commit 1dbd629 ran with 12 OpenMP threads, planner seed 1 and six balanced timed rounds per input. Each policy froze one newly built plan table per input. Across nine inputs, all 324 timed observations and 54 warmups agreed within input on candidate hash, candidate count and true-positive count.

Positive values indicate savings relative to frozen GlobalSparse. Execution percentages are medians of within-round percentage differences. The control reuses the exact GlobalSparse plan. One-use net subtracts the extra measured planning time from the paired execution saving. It excludes common loading and calibration. Each link opens that case's summary.

| W2 input | Identical plan control | CAPE-Cost execution | Execution wins | CAPE-Cost one-use net (ms) | AuditSelected execution |
|---|---:|---:|---:|---:|---:|
| [A · 250K CatBrand](A-20261219-235132-v235pizl/summary.csv) | +1.21% | +0.53% | 4/6 | −5.25 | +0.11% |
| [B · 500K Brand](B-20261220-003314-vpa_ots2/summary.csv) | +1.72% | −0.99% | 2/6 | −168.95 | +1.13% |
| [C · 250K CatPrice](C-20261220-003901-r2mb4t3h/summary.csv) | −2.77% | +1.11% | 3/6 | +169.67 | −1.56% |
| [H0 · seed 4](H0-20261220-000636-r35yda9y/summary.csv) | +0.19% | +0.31% | 3/6 | −6.70 | −0.16% |
| H0 · seed 5 | −2.78% | +0.11% | 4/6 | −5.66 | −2.37% |
| H0 · seed 6 | −2.79% | +0.07% | 3/6 | −12.24 | −4.30% |
| [H1 · seed 4](H1-20261220-002102-_5qw4kyg/summary.csv) | +3.36% | +19.40% | 6/6 | +255.69 | +20.35% |
| H1 · seed 5 | −0.89% | +28.84% | 6/6 | +387.94 | +31.52% |
| H1 · seed 6 | +1.19% | +18.37% | 6/6 | +230.69 | +16.39% |

CAPE-Cost used 25, 58 and 30 local plans out of 1,000 on H1 and won all 18 timed rounds. It selected zero local plans on H0 and A. Apparent gains there illustrate timing variation. The tested real workloads show no consistent execution advantage even with discovery excluded. C won only half its rounds. More extensive audit selection also gave mixed results.

AuditSelected is a heuristic reference. Scoring uses local holdout samples, while execution covers the full input. The identical-plan control illustrates variation without establishing a statistical threshold. Timed rounds reuse plans and are correlated. Projected reuse savings assume stable input and timing. Clock-based admission can change local selections between machines. These results do not isolate the confidence margin or establish general performance beyond W2.

Run `sha256sum -c SHA256SUMS` here to verify all 51 archived run files. Each run includes its manifest, completion marker and summary. Per-input folders contain the input hash, selected orders, timings and paired differences.
