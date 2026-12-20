# Reproducing the laptop HyperBlocker study

The three scripts are in `C:\programs\PDC\hb-replica\`. Run them from Ubuntu WSL.

1. **Phase A (needs Muhib's PC on the same LAN, SSH on port 2222 already linked):**
   ```bash
   bash /mnt/c/programs/PDC/hb-replica/hb_phaseA_transfer.sh 192.168.100.128
   ```
   - Copies `PDC2020-C` (excluding `subsets/`) and `HB-replica.tar.gz` into `~/hb-replica`.
   - Verifies the runner `SHA256SUMS` (17/17, manifest hash `eeb2ca99…`), compares raw/metadata/tools file by file with the source, and checks the kit hash (`561c2f16…`) and `KIT.sha256` (21/21).
   - Clones cape-er at e7ccde6 (`cape.cpp` `07f6747b…`).
2. **Phase B (laptop only, about 2 minutes):**
   ```bash
   bash /mnt/c/programs/PDC/hb-replica/hb_phaseB_build.sh
   ```
   - Clones HyperBlocker at 8f50c31 with its yaml-cpp and RapidCSV submodules.
   - Installs gflags 2.2.2 (apt download, no sudo) and CMake 3.31.6 into `deps/local`.
   - Builds and checks the stock HyperBlocker (5/5 checks), runs `prepare.py` (with count and checksum checks), then `build.py` (`overlay.diff` `790b851c…`).
3. **Phase C (AC power, Windows power mode "Best performance", about 3 minutes):**
   ```bash
   bash /mnt/c/programs/PDC/hb-replica/hb_phaseC_benchmark.sh
   ```
   - Runs `benchmark.py`, `analyse.py` and `local-test.py` unchanged, writes a manifest, and copies the run folder to `C:\programs\PDC\hb-replica\results-<host>-run-<stamp>\`.

Muhib's desktop run used the same kit through `dblp-study/METHOD.md`.
