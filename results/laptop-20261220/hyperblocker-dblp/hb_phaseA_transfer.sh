#!/usr/bin/env bash
# HyperBlocker replication, Phase A: everything that needs both PCs on the same network.
# Copies PDC2020-C (raw + runner + metadata/tools, not subsets/) and HB-replica.tar.gz from
# Muhib's PC, verifies them, clones cape-er at the reference commit, and checks that no
# distributed run is outstanding. No benchmarks, no builds, no network/firewall changes.
#
#   bash /mnt/c/programs/PDC/hb-replica/hb_phaseA_transfer.sh [partner_ip]
set -uo pipefail
P=${1:-192.168.100.128}
W=${W:-$HOME/hb-replica}                      # isolated workspace on the WSL filesystem
SRC=/mnt/c/Work/PDC
OUT=/mnt/c/programs/PDC/hb-replica            # copies Claude can read from Windows
REF_COMMIT=e7ccde670a2d2939bab2e174c2c18da6f9271973
SUMS_SHA=eeb2ca99798c8051d3ae00d76b0f1402a8566968627bd3dfeed4663e5673d1aa
KIT_SHA=561c2f166c889c13597ed82fcad9e16b1235d74a0721e13fcd577e4adb9e797e
CAPE_SHA=07f6747b9d326e693903d2485f6fee6039c22b00ea98eb558dd8a8ddab8069af
mkdir -p "$W/PDC2020-C" "$OUT"
LOG=$OUT/phaseA_$(date +%Y%m%d_%H%M%S).log
exec > >(tee -a "$LOG") 2>&1
FAILS=0; ok(){ echo "PASS: $*"; }; bad(){ echo "FAIL: $*"; FAILS=$((FAILS+1)); }

echo "== A0 laptop environment ($(date))"
hostname; uname -r
lscpu | grep -E 'Model name|^CPU\(s\)'
free -g | head -2
nvidia-smi --query-gpu=name,memory.total,driver_version,temperature.gpu,power.draw --format=csv,noheader || echo "nvidia-smi unavailable"
(nvcc --version 2>/dev/null || ls /usr/local/cuda*/bin/nvcc 2>/dev/null) | tail -1
cmake --version 2>/dev/null | head -1 || echo "cmake: not installed"
g++ --version | head -1; python3 --version
powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Battery | Select -Expand BatteryStatus); powercfg /getactivescheme" 2>/dev/null | tr -d '\r'
AVAIL=$(df -BG --output=avail "$HOME" | tail -1 | tr -dc 0-9)
echo "free space in WSL home: ${AVAIL} GB"
[ "$AVAIL" -ge 15 ] || { bad "need >=15 GB free"; exit 1; }

echo "== A1 link and remote inventory"
ssh -o BatchMode=yes -o ConnectTimeout=8 "$P" hostname || { bad "cannot reach $P over SSH"; exit 1; }
ssh "$P" "cd $SRC && ls -la && echo && ls -la PDC2020-C && du -sh PDC2020-C/* 2>/dev/null"

echo "== A2 transfers (resumable; files already on the laptop are reused)"
# Reuse the runner copy and any partial raw copy already on this laptop (hard links, no extra space).
[ -d "$HOME/pdc-data" ] && [ ! -e "$W/PDC2020-C/runner" ] && cp -al "$HOME/pdc-data" "$W/PDC2020-C/runner"
[ -d "$HOME/pdc-raw" ]  && [ ! -e "$W/PDC2020-C/raw" ]    && cp -al "$HOME/pdc-raw"  "$W/PDC2020-C/raw"
rsync -a --partial --info=progress2 "$P:$SRC/HB-replica.tar.gz" "$W/" || bad "rsync kit"
rsync -a --partial --info=progress2 --exclude 'subsets/' "$P:$SRC/PDC2020-C/" "$W/PDC2020-C/" || bad "rsync PDC2020-C"

echo "== A3 runner manifest"
cd "$W/PDC2020-C/runner"
[ "$(sha256sum SHA256SUMS | cut -d' ' -f1)" = "$SUMS_SHA" ] && ok "SHA256SUMS itself" || bad "SHA256SUMS hash differs"
N=$(sha256sum -c SHA256SUMS 2>&1 | grep -c ': OK$'); T=$(grep -c . SHA256SUMS)
[ "$N" = "$T" ] && ok "runner: $N/$T files" || { bad "runner: $N/$T files OK"; sha256sum -c SHA256SUMS 2>&1 | grep -v ': OK$'; }

echo "== A4 raw, metadata and tools: file-by-file against Muhib's PC"
LIST='find . -path ./subsets -prune -o -path ./runner -prune -o -type f -print0 | sort -z | xargs -0 sha256sum'
ssh "$P" "cd $SRC/PDC2020-C && $LIST" > "$W/remote.sha" &
( cd "$W/PDC2020-C" && eval "$LIST" ) > "$W/local.sha"; wait
if diff "$W/remote.sha" "$W/local.sha" > "$W/sha.diff"; then ok "$(wc -l < "$W/local.sha") files identical to the source"
else bad "differences:"; cat "$W/sha.diff"; fi
for m in $(cd "$W/PDC2020-C" && find . -path ./subsets -prune -o -path ./runner -prune -o -type f \( -name 'SHA256SUMS*' -o -name '*.sha256' \) -print); do
  echo "-- manifest $m"; ( cd "$W/PDC2020-C/$(dirname "$m")" && sha256sum -c "$(basename "$m")" 2>&1 | tail -3 )
done
ls -l "$W/PDC2020-C/raw"

echo "== A5 replication kit"
cd "$W"
[ "$(sha256sum HB-replica.tar.gz | cut -d' ' -f1)" = "$KIT_SHA" ] && ok "kit archive hash" || { bad "kit archive hash"; exit 1; }
if tar tzf HB-replica.tar.gz | grep -qE '^/|(^|/)\.\.(/|$)'; then bad "unsafe paths in archive"; exit 1; fi
echo "top-level entries: $(tar tzf HB-replica.tar.gz | cut -d/ -f1 | sort -u | tr '\n' ' ')"
tar xzf HB-replica.tar.gz --no-same-owner
N=$(cd HyperBlocker-audit && sha256sum -c KIT.sha256 2>&1 | grep -c ': OK$')
[ "$N" = 21 ] && ok "KIT.sha256: 21/21" || { bad "KIT.sha256: $N/21"; (cd HyperBlocker-audit && sha256sum -c KIT.sha256 2>&1 | grep -v ': OK$'); }
cp HB-replica.tar.gz "$OUT/"                   # so Claude can read the runbook and scripts
for f in LAPTOP-RUNBOOK.md dblp-study/METHOD.md dblp-study/build.py dblp-study/prepare.py dblp-study/benchmark.py build-check.sh check.py; do
  [ -f "HyperBlocker-audit/$f" ] && ok "present: $f" || bad "missing: $f"
done

echo "== A6 CAPE source revision on both PCs"
[ -d cape-er-repo/.git ] || git clone -q https://github.com/Fazi5/cape-er cape-er-repo
git -C cape-er-repo fetch -q origin && git -C cape-er-repo checkout -q "$REF_COMMIT" && ok "laptop clone at $REF_COMMIT" || bad "checkout $REF_COMMIT"
[ "$(sha256sum cape-er-repo/src/cape.cpp | cut -d' ' -f1)" = "$CAPE_SHA" ] && ok "cape.cpp sha256" || bad "cape.cpp sha256"
ssh "$P" "cd $SRC/cape-er-repo && git rev-parse HEAD && sha256sum src/cape.cpp"

echo "== A7 outstanding distributed work"
pgrep -af 'mpirun|cape_mpi|run_pdc|benchmark.py' || echo "laptop: nothing running"
ssh "$P" "pgrep -af 'mpirun|cape_mpi|run_pdc|benchmark.py' || echo 'partner: nothing running'"

echo "== Phase A finished with $FAILS failure(s). Log: $LOG"
if [ "$FAILS" = 0 ]; then
  echo "All required files have been transferred and verified."
  echo "The two computers can now disconnect. Remaining experiments are independent."
fi
