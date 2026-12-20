#!/usr/bin/env bash
# CAPE-Cost experiments on the laptop (commit 41b5fce). Runs the named stages in order and
# stops at the first failure. Each stage uses bench.py unchanged; results stay in the clone's
# CAPE-Cost/runs/ and are copied to C:\programs\PDC\cape-cost-results\ for review.
#
#   bash /mnt/c/programs/PDC/cape-cost/cc_run.sh prep A      # inventory, repo, data, preflight, 100K pilot
#   bash /mnt/c/programs/PDC/cape-cost/cc_run.sh B C D E     # diagnostics, synthetic, 250K/500K scale, GPU
#   bash /mnt/c/programs/PDC/cape-cost/cc_run.sh D500cp      # 500K catprice (only after the estimate)
set -uo pipefail
COMMIT=41b5fce1459aa87ac0a8b530eb1dd5fec95674c5
PIN=eeb2ca99798c8051d3ae00d76b0f1402a8566968627bd3dfeed4663e5673d1aa
BASE=$HOME/hb-replica
REPO=$BASE/cape-er-41b5fce                       # fresh Linux-native clone at the exact commit
export CAPE_PDC_DIR=$BASE/PDC2020-C/runner
CC=$REPO/CAPE-Cost
OUT=/mnt/c/programs/PDC/cape-cost-results
mkdir -p "$OUT"
LOG=$OUT/cc_$(date +%Y%m%d_%H%M%S)_$(echo "$*" | tr ' ' '-').log
exec > >(tee -a "$LOG") 2>&1
die(){ echo "STOP: $*"; echo "Log: $LOG"; exit 1; }
busy(){ { pgrep -ax 'cape|cape_gpu|cape_mpi|cape_cost|cape_cost_gpu|hb-study|integrated|stock|rsync|scp'; pgrep -af 'benchmark[.]py|bench[.]py .*--execute|run_pdc[.]sh|run_repro_partner'; } | grep -v -e pgrep -e cc_run.sh; }

conditions(){
  local P; P=$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w /mnt/c/programs/PDC/hb-replica/power-status.ps1)" 2>/dev/null | tr -d '\r')
  echo "$P"
  echo "$P" | grep -q 'battery_status=2' || die "not on AC power"
  echo "$P" | grep -qi 'ded574b5-45a0-4f42-8737-46345c09c238' || echo "WARNING: Power mode is not Best performance"
  if busy; then die "another CPU/GPU workload is running"; fi
  echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
}

# run_bench <name> <bench.py args...>: runs one bench.py invocation and archives its run folder.
run_bench(){
  local name=$1; shift
  echo; echo "######## $name: bench.py $* ($(date +%H:%M:%S))"
  conditions
  cd "$CC" || die "no CAPE-Cost directory"
  local blog; blog=$(mktemp)
  python3 -B -u bench.py "$@" --execute 2>&1 | tee "$blog"
  local rc=${PIPESTATUS[0]}
  local run; run=$(grep -m1 '^New run in ' "$blog" | sed 's/^New run in //')
  [ -n "$run" ] && [ -d "$run" ] || die "$name: no run directory (exit $rc)"
  cp "$blog" "$run/console.log" 2>/dev/null
  mkdir -p "$OUT/$name"; cp -r "$run" "$OUT/$name/"
  [ "$rc" = 0 ] && [ -f "$run/COMPLETE" ] || die "$name failed or incomplete (exit $rc). Evidence: $OUT/$name/$(basename "$run")"
  echo "$name COMPLETE: $run  ->  $OUT/$name/$(basename "$run")"
  echo "blocks: $(ls "$run"/*.csv | grep -vcE '/(paired|summary|decisions|audit)\.csv$')"
}

stage_prep(){
  echo "== P0 machine ($(date))"
  hostname; uname -r; lscpu | grep -E 'Model name|^CPU\(s\)|Thread\(s\) per core|max MHz'
  free -h | head -2; nproc; python3 -c 'import os;print("affinity", len(os.sched_getaffinity(0)))'
  echo "-- .wslconfig"; cat "/mnt/c/Users/$(powershell.exe -NoProfile -Command '$env:USERNAME' | tr -d '\r')/.wslconfig" 2>/dev/null || echo "(none found)"
  g++ --version | head -1; python3 --version; /usr/local/cuda/bin/nvcc --version | tail -1
  nvidia-smi --query-gpu=name,compute_cap,memory.total,driver_version,temperature.gpu --format=csv,noheader
  echo "== P1 current workload"; busy && die "something is running; wait for it to finish" || echo "idle"
  echo "== P2 repositories"
  echo "-- existing checkout C:\\programs\\PDC\\cape-er (left untouched):"
  git -C /mnt/c/programs/PDC/cape-er log -1 --oneline; git -C /mnt/c/programs/PDC/cape-er status --short | head -20
  [ -d "$REPO/.git" ] || git -c core.autocrlf=false clone -q --no-checkout https://github.com/Fazi5/cape-er.git "$REPO" || die clone
  git -C "$REPO" fetch -q origin && git -C "$REPO" -c core.autocrlf=false checkout -q --detach "$COMMIT" || die "checkout $COMMIT"
  echo "clone: $REPO at $(git -C "$REPO" rev-parse HEAD)"; git -C "$REPO" log -1 --format='%s'
  for f in README.md build.sh bench.py report.py baseline.sha256 gen/gen_synth.py src/cape.cpp src/cape_gpu.cu src/cost.hpp src/discovery.hpp tests/check.py tests/policy.cpp; do
    [ -f "$CC/$f" ] || die "missing CAPE-Cost/$f"; done; echo "CAPE-Cost files: all 12 present"
  echo "== P3 dataset ($CAPE_PDC_DIR)"
  cd "$CAPE_PDC_DIR" || die "runner directory missing"
  [ "$(sha256sum SHA256SUMS | cut -d' ' -f1)" = "$PIN" ] && echo "SHA256SUMS pinned hash OK" || die "SHA256SUMS hash"
  sha256sum -c SHA256SUMS || die "runner file hash failure"
  echo "runner: $(sha256sum -c SHA256SUMS 2>/dev/null | grep -c ': OK$')/$(grep -c . SHA256SUMS) files OK"
  echo "-- the earlier '11 listed files could not be read' warning came from the PARENT manifest:"
  ( cd .. && awk '{print $2}' SHA256SUMS | while read -r f; do [ -e "$f" ] || echo "   not on laptop: $f"; done )
  echo "== P4 preflight"
  cd "$CC"
  bash -n build.sh && echo "build.sh syntax OK" || die "build.sh syntax"
  python3 -B tests/check.py || die "tests/check.py"
  g++ -std=c++17 -fopenmp tests/policy.cpp -o /tmp/cape_cost_policy_test && /tmp/cape_cost_policy_test && echo "policy tests OK" || die "policy tests"
  python3 -B bench.py --suite pilot | tail -3
  for s in diagnostic synthetic gpu; do python3 -B bench.py --suite $s | tail -1; done
  python3 -B bench.py --suite scale --sizes 250k 500k --keys brand catbrand | tail -1
  python3 -B bench.py --suite scale --sizes 250k --keys catprice | tail -1
}

for st in "$@"; do
  case $st in
    prep)   stage_prep ;;
    A)      run_bench A_pilot --suite pilot ;;
    B)      run_bench B1_diag_250k_catbrand_W2 --suite diagnostic --sizes 250k --keys catbrand --workloads W2
            run_bench B2_diag_500k_brand_W2    --suite diagnostic --sizes 500k --keys brand --workloads W2
            run_bench B3_diag_250k_catprice_W2 --suite diagnostic --sizes 250k --keys catprice --workloads W2 ;;
    C)      run_bench C_synthetic --suite synthetic ;;
    D)      run_bench D1_scale_250k500k_brand_catbrand --suite scale --sizes 250k 500k --keys brand catbrand
            run_bench D2_scale_250k_catprice --suite scale --sizes 250k --keys catprice ;;
    D500cp) run_bench D3_scale_500k_catprice --suite scale --sizes 500k --keys catprice ;;
    E)      CAP=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d ' ')
            [ "$CAP" = "8.9" ] || die "GPU compute capability $CAP is not sm_89; GPU stage skipped"
            run_bench E_gpu --suite gpu --sizes 100k 250k ;;
    *) die "unknown stage $st" ;;
  esac
done
echo; echo "Stages finished: $*   Log: $LOG"
