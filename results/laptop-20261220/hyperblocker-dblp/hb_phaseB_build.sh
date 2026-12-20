#!/usr/bin/env bash
# HyperBlocker replication, Phase B (laptop only): sources, dependencies, stock build,
# functional checks, input preparation and the integrated build. Follows the kit's
# LAPTOP-RUNBOOK.md sections 2-3. No timing. Muhib's PC is not contacted.
#
#   bash /mnt/c/programs/PDC/hb-replica/hb_phaseB_build.sh
set -uo pipefail
ROOT=${ROOT:-$HOME/hb-replica}
A=$ROOT/HyperBlocker-audit
OUT=/mnt/c/programs/PDC/hb-replica
HB_COMMIT=8f50c31e0a5b796624b9c709e623e503c8aee968
CAPE_SHA=07f6747b9d326e693903d2485f6fee6039c22b00ea98eb558dd8a8ddab8069af
OVERLAY_SHA=790b851c5bd1d86a763551401d46d25547bc17cdf086fa4bc4eff6ebaa280635   # Muhib's overlay.diff
TS=$(date +%Y%m%d_%H%M%S)
LOG=$OUT/phaseB_$TS.log
exec > >(tee -a "$LOG") 2>&1
die(){ echo "STOP: $*"; echo "Log: $LOG"; exit 1; }
step(){ echo; echo "== $* ($(date +%H:%M:%S))"; }

step "B0 machine"
uname -a
lscpu | grep -E 'Model name|^CPU\(s\)|Thread\(s\) per core|max MHz'
free -h | head -2
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,compute_cap,temperature.gpu --format=csv
/usr/local/cuda/bin/nvcc --version | tail -2 || die "nvcc not at /usr/local/cuda/bin/nvcc"
g++ --version | head -1; python3 --version
CAP=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d ' ')
[ "$CAP" = "8.9" ] || die "compute capability $CAP; both builds target SM 89, an architecture change must be recorded first"

step "B1 sources"
cd "$A" || die "kit not found at $A (run phase A)"
(cd "$ROOT" && echo "$CAPE_SHA  cape-er-repo/src/cape.cpp" | sha256sum -c -) || die "cape.cpp digest"
if [ ! -d upstream/.git ]; then
  git -c core.autocrlf=false clone --no-checkout https://github.com/SICS-Fundamental-Research-Center/HyperBlocker.git upstream || die "clone HyperBlocker"
fi
git -C upstream -c core.autocrlf=false checkout -q --detach "$HB_COMMIT" || die "checkout $HB_COMMIT"
git -C upstream -c core.autocrlf=false submodule update --init -- third_party/yaml-cpp third_party/rapidcsv || die "submodules"
git -C upstream rev-parse HEAD; git -C upstream submodule status
[ -f reference-data.sha256 ] || cp dblp-study/data.sha256 reference-data.sha256   # keep Muhib's manifest before prepare.py rewrites it
sha256sum -c reference-data.sha256 || die "DBLP-ACM inputs or upstream data differ from Muhib's manifest"

step "B2 isolated dependencies (no sudo)"
mkdir -p deps/local && cd deps || die deps
if ! ls local/usr/lib/x86_64-linux-gnu/libgflags.a >/dev/null 2>&1; then
  apt-cache policy libgflags-dev libgflags2.2 | grep -E '^[a-z]|Candidate'
  apt-get download libgflags-dev libgflags2.2 || die "apt-get download gflags; check names with: apt-cache search gflags"
  for f in ./*.deb; do dpkg-deb -x "$f" local; done
fi
ls local/usr/lib/x86_64-linux-gnu | grep -i gflags
if [ ! -x local/cmake/data/bin/cmake ]; then
  python3 -m pip install --no-deps --no-compile --only-binary=:all: --target=local cmake==3.31.6 \
  || { echo "NOTE: pip route unavailable; using Kitware's official CMake 3.31.6 release archive (same version)"
       mkdir -p local/cmake/data
       curl -fsSL https://github.com/Kitware/CMake/releases/download/v3.31.6/cmake-3.31.6-linux-x86_64.tar.gz \
         | tar xz -C local/cmake/data --strip-components=1 || die "CMake 3.31.6"; }
fi
local/cmake/data/bin/cmake --version | head -1
cd ..

step "B3 stock HyperBlocker build and functional checks"
bash build-check.sh 2>&1 | tee laptop-stock-build.log
[ "${PIPESTATUS[0]}" = 0 ] || die "stock build (see configure-upstream.log / compile-upstream.log)"
[ -x upstream/bin/run_hyperblocker_exec ] || die "stock executable missing"
python3 -B check.py upstream/bin/run_hyperblocker_exec --large 2>&1 | tee laptop-stock-check.log
[ "${PIPESTATUS[0]}" = 0 ] || die "functional checks failed"
N=$(grep -c ' PASS ' laptop-stock-check.log)
[ "$N" = 5 ] && echo "PASS: 5/5 stock checks (tiny 2, dblp1/dblp4 125, bounded1/bounded8 2,470)" || die "only $N/5 checks passed"

step "B4 input preparation"
cd dblp-study
python3 -B prepare.py 2>&1 | tee laptop-prepare.log
[ "${PIPESTATUS[0]}" = 0 ] || die "prepare.py"
grep -q '^full 2616 2294 pairs 6001104 candidates 2476 gold 2224 retained 2099$' laptop-prepare.log || die "full input counts differ"
grep -q '^bounded 2610 2287 pairs 5969070 candidates 2470 gold 2217 retained 2094$' laptop-prepare.log || die "bounded input counts differ"
(cd .. && sha256sum -c reference-data.sha256) || die "prepared inputs differ from Muhib's manifest"
cmp -s data.sha256 ../reference-data.sha256 && echo "PASS: regenerated data.sha256 identical to Muhib's" || echo "NOTE: data.sha256 lines differ (files above still verified)"

step "B5 integrated build (HB-Original / HB-Global / HB-CAPE)"
python3 -B build.py 2>&1 | tee laptop-integrated-build.log
[ "${PIPESTATUS[0]}" = 0 ] || die "build.py"
echo "$OVERLAY_SHA  overlay.diff" | sha256sum -c - || echo "NOTE: overlay.diff differs from Muhib's; record why"
sha256sum hb-study ../upstream/bin/run_hyperblocker_exec

step "B6 save build records"
mkdir -p "$OUT/phaseB_files_$TS"
cp ../laptop-stock-build.log ../laptop-stock-check.log ../configure-upstream.log ../compile-upstream.log \
   laptop-prepare.log laptop-integrated-build.log overlay.diff data.sha256 ../reference-data.sha256 "$OUT/phaseB_files_$TS/" 2>/dev/null
echo
echo "Phase B complete. Next, with AC power and Best performance mode:"
echo "  bash /mnt/c/programs/PDC/hb-replica/hb_phaseC_benchmark.sh"
