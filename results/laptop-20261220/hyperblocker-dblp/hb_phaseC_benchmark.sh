#!/usr/bin/env bash
# HyperBlocker replication, Phase C (laptop only): the timed benchmark (114 runs), verification,
# paired analysis and the synthetic local-plan check. Follows LAPTOP-RUNBOOK.md section 4.
# benchmark.py, analyse.py and local-test.py run unchanged. plot.py is not run because its
# title says "RTX 4070" and its axis limits are fixed; the laptop figure is made separately.
#
#   bash /mnt/c/programs/PDC/hb-replica/hb_phaseC_benchmark.sh
set -uo pipefail
ROOT=${ROOT:-$HOME/hb-replica}
S=$ROOT/HyperBlocker-audit/dblp-study
OUT=/mnt/c/programs/PDC/hb-replica
LOG=$OUT/phaseC_$(date +%Y%m%d_%H%M%S).log
exec > >(tee -a "$LOG") 2>&1
die(){ echo "STOP: $*"; echo "Log: $LOG"; exit 1; }
cd "$S" || die "no study directory"
[ -x hb-study ] && [ -x ../upstream/bin/run_hyperblocker_exec ] || die "run phase B first"

echo "== C0 conditions ($(date))"
PSF=$OUT/power-status.ps1
cat > "$PSF" <<'PSEOF'
$b = Get-CimInstance Win32_Battery
Write-Output ("battery_status=" + $b.BatteryStatus + " charge=" + $b.EstimatedChargeRemaining + "%")
powercfg /getactivescheme
$k = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes' -ErrorAction SilentlyContinue
Write-Output ("power_mode_overlay=" + $k.ActiveOverlayAcPowerScheme)
PSEOF
POWER=$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PSF")" 2>/dev/null | tr -d '\r')
echo "$POWER"
echo "$POWER" | grep -q 'battery_status=2' || die "laptop is not on AC power (BatteryStatus must be 2)"
echo "$POWER" | grep -qi 'ded574b5-45a0-4f42-8737-46345c09c238' && echo "power mode: Best performance" \
  || echo "WARNING: Power mode is not 'Best performance' (Settings > System > Power). Ctrl+C within 20 s to change it."
sleep 20
if pgrep -af 'mpirun|cape_mpi|cape_gpu|run_pdc|benchmark[.]py|rsync|apt-get|dpkg|nvcc|cmake' | grep -v pgrep; then die "other work is running"; fi
echo "load average: $(cut -d' ' -f1-3 /proc/loadavg)"
for i in $(seq 1 12); do
  T=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader | tr -d ' ')
  [ "$T" -le 55 ] && break; echo "GPU ${T} C, waiting to settle"; sleep 10
done
nvidia-smi --query-gpu=name,temperature.gpu,memory.used,memory.total,utilization.gpu,clocks.gr,power.draw --format=csv,noheader

echo "== C1 benchmark (unchanged benchmark.py)"
BLOG=laptop-$(date +%Y%m%d-%H%M%S).log
python3 -B -u benchmark.py 2>&1 | tee "$BLOG"
RC=${PIPESTATUS[0]}
RUN=$(head -n 1 "$BLOG")
[ -d "$RUN" ] || die "benchmark did not create its run directory"
cp "$BLOG" "$RUN/"
DEST=$OUT/results-$(hostname)-$(basename "$RUN")
if [ "$RC" != 0 ] || [ ! -f "$RUN/meta.json" ] || ! grep -q '"complete": true' "$RUN/meta.json"; then
  cp -r "$RUN" "$DEST"; die "benchmark failed (exit $RC). Failure logs preserved in $DEST"
fi

echo "== C2 analysis, verification and local-plan check"
python3 -B analyse.py "$RUN" 2>&1 | tee "$RUN/results.txt";      [ "${PIPESTATUS[0]}" = 0 ] || echo "FAIL: analyse.py"
python3 -B local-test.py "$RUN" 2>&1 | tee "$RUN/local-test.log"; [ "${PIPESTATUS[0]}" = 0 ] || echo "FAIL: local-test.py"

echo "== C3 manifest"
{
  echo "host: $(hostname)   date: $(date)"; uname -a
  lscpu | grep -E 'Model name|^CPU\(s\)|max MHz'; free -h | head -2
  nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv,noheader
  /usr/local/cuda/bin/nvcc --version | tail -1; g++ --version | head -1; python3 --version
  ../deps/local/cmake/data/bin/cmake --version | head -1
  echo "$POWER"
  echo "HyperBlocker: $(git -C ../upstream rev-parse HEAD)"; git -C ../upstream submodule status
  echo "CAPE repo:    $(git -C "$ROOT/cape-er-repo" rev-parse HEAD)"
  sha256sum "$ROOT/cape-er-repo/src/cape.cpp" hb-study ../upstream/bin/run_hyperblocker_exec *.py study.cuh overlay.diff data.sha256 ../reference-data.sha256 "$ROOT/HB-replica.tar.gz" "$ROOT/PDC2020-C/runner/SHA256SUMS"
} > "$RUN/manifest.txt" 2>&1
mkdir -p "$RUN/build-logs"
cp ../laptop-stock-build.log ../laptop-stock-check.log laptop-prepare.log laptop-integrated-build.log overlay.diff "$RUN/build-logs/" 2>/dev/null
cp -r "$RUN" "$DEST"
echo
echo "Results: $RUN"
echo "Copy for review: $DEST"
