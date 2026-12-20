# Laptop results, 19-20 December 2026

Runs on Faizan's laptop: i7-13650HX, 20 threads, 15 GiB WSL2, RTX 4050 Laptop 6 GB, g++ 15.2.0, CUDA 13.3. AC power and Windows "Best performance" mode. Each folder holds raw outputs, logs, manifests and the driver and analysis scripts used.

| Folder | Experiment | Code |
|---|---|---|
| `hyperblocker-dblp/` | HyperBlocker DBLP-ACM replication (114 runs) | kit from Muhib's desktop, HyperBlocker 8f50c31, cape.cpp at e7ccde6 |
| `cape-cost/` | CAPE-Cost stages A-E: 100K pilot, decision diagnostics, synthetic h=0/0.5/1, 250K/500K scale incl. 500K catprice, GPU | 41b5fce |
| `replay/` | Frozen-plan replay H1, H0, A, B, C (planner seed 1) | 45b80d0 |

All stages completed with COMPLETE markers. There were no failed runs, and outputs matched across strategies and against the desktop where both ran the same input. Each folder's `REPORT.md` (`analysis/` for cape-cost and hyperblocker) gives the results and checks. These are lab records, not paper text.

**Excluded:**
- datasets and binaries
- the replication kit archive
- `overlay.diff`, which contains patched third-party HyperBlocker headers. Its SHA-256 matched the desktop's: 790b851c5bd1d86a763551401d46d25547bc17cdf086fa4bc4eff6ebaa280635.

The 1M/2M MPI work-mix diagnostic of commit 85be317 was reproduced on this laptop byte for byte, and is not duplicated here.

Verify with `sha256sum -c SHA256SUMS` from this folder.
