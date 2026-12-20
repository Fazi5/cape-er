#!/usr/bin/env bash
# Frozen-plan replay replication on the laptop (commit 45b80d0). Runs H1, H0, A, B, C in order,
# validates each stage independently and never reruns a stage that already passed.
#
#   bash /mnt/c/programs/PDC/cape-replay/rp_run.sh start    # launch detached (survives the terminal)
#   bash /mnt/c/programs/PDC/cape-replay/rp_run.sh status   # progress, CPU use, finished stages
set -uo pipefail
COMMIT=45b80d099c78e63ff1c0e5d5d749fdc918671057
PIN=eeb2ca99798c8051d3ae00d76b0f1402a8566968627bd3dfeed4663e5673d1aa
BASE=$HOME/hb-replica
OLD=$BASE/cape-er-41b5fce
REPO=$BASE/cape-er-45b80d0
export CAPE_PDC_DIR=$BASE/PDC2020-C/runner
RP=$REPO/CAPE-Replay
DESK=$REPO/results/replay-desktop
SCR=/mnt/c/programs/PDC/cape-replay
OUT=/mnt/c/programs/PDC/cape-replay-laptop-results
STATE=$OUT/state
mkdir -p "$OUT/runs" "$OUT/console" "$STATE"
SELF=$(readlink -f "$0")

case ${1:-} in
  start)
    if pgrep -f 'rp_run.sh run' >/dev/null; then echo "A replay driver is already running."; exit 1; fi
    LOGF=$OUT/driver_$(date +%Y%m%d_%H%M%S).log
    nohup setsid bash "$SELF" run > "$LOGF" 2>&1 < /dev/null &
    echo "Started (pid $!). Log: $LOGF"
    echo "Check progress with:  bash $SELF status"
    echo "Keep this Ubuntu window open and the laptop awake until it finishes."
    exit 0 ;;
  status)
    L=$(ls -t "$OUT"/driver_*.log 2>/dev/null | head -1); [ -n "$L" ] && tail -n 20 "$L"
    echo; echo "finished stages: $(ls "$STATE" 2>/dev/null | tr '\n' ' ')"
    pgrep -f 'rp_run.sh run' >/dev/null && echo "driver: RUNNING" || echo "driver: not running"
    ps -o pid,etime,pcpu,rss,args -C cape_replay 2>/dev/null | cut -c1-120
    echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
    exit 0 ;;
  run) ;;
  *) echo "usage: $0 start|status"; exit 2 ;;
esac

die(){ echo "STOP $(date '+%F %T'): $*"; exit 1; }
stamp(){ while IFS= read -r l; do printf '%s %s\n' "$(date +%T)" "$l"; done; }
busy(){ { pgrep -ax 'cape|cape_gpu|cape_mpi|cape_cost|cape_cost_gpu|cape_replay|hb-study|rsync|scp'
          pgrep -af 'bench[.]py .*--execute|run[.]py .*--execute|benchmark[.]py|run_pdc[.]sh|cc_run[.]sh'; } | grep -v pgrep; }
power(){ powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w /mnt/c/programs/PDC/hb-replica/power-status.ps1)" 2>/dev/null | tr -d '\r'; }
conditions(){
  local P; P=$(power); echo "$P"
  echo "$P" | grep -q 'battery_status=2' || die "not on AC power"
  echo "$P" | grep -qi 'ded574b5-45a0-4f42-8737-46345c09c238' || echo "WARNING: Power mode is not Best performance"
  if busy; then die "another workload is running"; fi
  echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
}

echo "== driver start $(date '+%F %T')"
if [ ! -f "$STATE/prep" ]; then
  echo "== environment"
  { date '+%F %T'; hostname; uname -a; lscpu; echo; free -h; echo "nproc $(nproc)"
    python3 -c 'import os;print("affinity",len(os.sched_getaffinity(0)))'
    echo "-- .wslconfig"; cat "/mnt/c/Users/$(powershell.exe -NoProfile -Command '$env:USERNAME' | tr -d '\r')/.wslconfig" 2>/dev/null
    g++ --version | head -1; python3 --version; power; } > "$OUT/environment.txt" 2>&1
  grep -E 'Model name|^CPU\(s\)|nproc|affinity|processors|memory|g\+\+|battery|overlay' "$OUT/environment.txt"
  [ "$(nproc)" = 20 ] || die "expected 20 threads, found $(nproc)"
  echo "== repository"
  git -C "$OLD" fetch -q origin || die "fetch"
  [ -d "$REPO" ] || git -C "$OLD" worktree add --detach "$REPO" "$COMMIT" || die "worktree"
  [ "$(git -C "$REPO" rev-parse HEAD)" = "$COMMIT" ] || die "worktree not at $COMMIT"
  echo "checkout $REPO at $(git -C "$REPO" rev-parse HEAD); previous clone HEAD $(git -C "$OLD" rev-parse --short HEAD) (untouched)"
  echo "== desktop archive"
  (cd "$DESK" && sha256sum -c SHA256SUMS > "$OUT/desktop_archive_check.txt" 2>&1) || die "desktop archive check failed"
  echo "desktop archive: $(grep -c ': OK$' "$OUT/desktop_archive_check.txt") files OK"
  python3 - "$REPO" <<'PY' || die "source hashes differ from desktop manifests"
import json,glob,hashlib,sys,os
os.chdir(sys.argv[1]); bad=[]
for m in glob.glob('results/replay-desktop/*/manifest.json'):
    for k,v in json.load(open(m))['sources'].items():
        if hashlib.sha256(open(k,'rb').read()).hexdigest()!=v: bad.append((m,k))
print('source hashes vs 5 desktop manifests:', 'all match' if not bad else bad); sys.exit(1 if bad else 0)
PY
  echo "== dataset"
  cd "$CAPE_PDC_DIR" || die "runner missing"
  [ "$(sha256sum SHA256SUMS | cut -d' ' -f1)" = "$PIN" ] && echo "SHA256SUMS pinned hash OK" || die "SHA256SUMS hash"
  grep -E ' (pdc_250k_catbrand|pdc_500k_brand|pdc_250k_catprice)\.tsv$' SHA256SUMS | sha256sum -c - || die "input hash"
  echo "== preflight"
  cd "$RP" || die "no CAPE-Replay"
  python3 -B check.py || die "check.py"
  for c in H1 H0 A B C; do python3 -B run.py $c --threads 20 | head -1; done
  cp "$SCR/rp_run.sh" "$SCR/validate.py" "$OUT/"
  date '+%F %T' > "$STATE/prep"
fi

for c in H1 H0 A B C; do
  if [ -f "$STATE/$c" ]; then echo "== $c already validated ($(cat "$STATE/$c")), skipping"; continue; fi
  echo; echo "######## stage $c start $(date '+%F %T')"
  conditions
  cd "$RP" || die "no CAPE-Replay"
  CON=$OUT/console/${c}_$(date +%Y%m%d_%H%M%S).log
  T0=$(date +%s)
  python3 -u -B run.py "$c" --threads 20 --execute 2>&1 | stamp | tee "$CON"
  rc=${PIPESTATUS[0]}
  echo "return code: $rc   elapsed: $(( $(date +%s) - T0 )) s" | tee -a "$CON"
  RUN=$(grep -m1 ' Output ' "$CON" | sed 's/.* Output //')
  [ -n "$RUN" ] && [ -d "$RUN" ] || die "stage $c produced no run directory (rc $rc)"
  cp -r "$RUN" "$OUT/runs/"
  [ "$rc" = 0 ] && [ -f "$RUN/COMPLETE" ] || die "stage $c failed (rc $rc); evidence kept in $OUT/runs/$(basename "$RUN")"
  python3 -B "$SCR/validate.py" "$RUN" "$DESK" "$OUT/integrity.csv" | tee -a "$CON"
  [ "${PIPESTATUS[0]}" = 0 ] || die "stage $c failed independent validation"
  echo "$(basename "$RUN") $(( $(date +%s) - T0 ))s" > "$STATE/$c"
  echo "######## stage $c PASSED $(date '+%F %T') -> $OUT/runs/$(basename "$RUN")"
done
echo; echo "== ALL FIVE STAGES VALIDATED $(date '+%F %T')"
