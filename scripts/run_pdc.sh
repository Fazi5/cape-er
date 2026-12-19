#!/usr/bin/env bash
# CAPE-ER on real WDC PDC2020-C subsets (run in Ubuntu on the PC that holds the data):
#   bash scripts/run_pdc.sh <pdc_data_dir> [pair_cap]
# PHASES="P1 P2 P3" (default) selects phases, e.g.  PHASES=P3 bash scripts/run_pdc.sh <dir>  for GPU only.
# <pdc_data_dir> = output folder of gen/pdc_build.py (TSVs + stats.json).
# P1 CPU: every subset x blocking key x workload, all 7 strategies, strategy order shuffled,
#         3 repeats up to 500K offers and 2 repeats for 1M/2M.  Subsets whose candidate pairs
#         exceed pair_cap (default 4e9) are skipped and logged, never silently dropped.
# P2 decision audit (cape vs capeH vs simple baselines) on 250K and 1M.
# P3 GPU (if nvcc): GPU cost model, 5 timed kernels, catbrand key, every size.
set -uo pipefail
PHASES=${PHASES:-P1 P2 P3}
REPO=$(cd "$(dirname "$0")/.." && pwd); PD=$(cd "${1:?usage: run_pdc.sh <pdc_data_dir> [pair_cap]}" && pwd); CAP=${2:-4000000000}
WORK=~/cape-er-pdc; mkdir -p $WORK/results; cd $WORK
TS=$(date +%Y%m%d_%H%M%S); HOST=$(hostname); T=$(nproc)
OUT=results/pdc_cpu_${HOST}_$TS.csv; AUD=results/pdc_audit_${HOST}_$TS.csv; GOUT=results/pdc_gpu_${HOST}_$TS.csv
LOG=results/pdc_${HOST}_$TS.log; MAN=results/pdc_${HOST}_$TS.manifest.txt
cp -r $REPO/src . && g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape || { echo "build failed"; exit 1; }
HAVE_GPU=0; command -v nvcc >/dev/null && nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu 2>gpu_build.log && HAVE_GPU=1
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
ALL=fixed,global,perpart,pilot,size,cape,capeH
pairs(){ python3 -c "import json,sys;s=json.load(open('$PD/stats.json'));print(s['subsets']['$1']['keys']['$2']['candidate_pairs'])"; }
TAGS=$(python3 -c "import json;print(' '.join(json.load(open('$PD/stats.json'))['subsets']))")
KEYS=$(python3 -c "import json;s=json.load(open('$PD/stats.json'));print(' '.join(next(iter(s['subsets'].values()))['keys']))")
{ echo "== CAPE-ER PDC2020-C run $TS on $HOST"; lscpu | grep 'Model name'; echo "threads=$T"; free -g | head -2
  nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null; g++ --version | head -1; echo "GPU build: $HAVE_GPU"
  echo "repo commit: $(git -C $REPO rev-parse HEAD 2>/dev/null)"; md5sum src/*; echo "pair cap: $CAP"; echo "subsets: $TAGS | keys: $KEYS"
  echo "-- data"; (cd $PD && md5sum *.tsv); echo "-- stats.json"; cat $PD/stats.json; } > $MAN 2>&1
head -12 $MAN; cp $PD/stats.json results/pdc_stats_$TS.json
FAILS=0; SKIP=0
run(){ local label=$1; shift; echo ">>> $label" | tee -a $LOG
  if ! "$@" 2>&1 | tee -a $LOG | tail -9; then echo "!!! FAILED: $label" | tee -a $LOG; FAILS=$((FAILS+1)); fi; }
shuf_s(){ echo "$ALL" | tr ',' '\n' | shuf | paste -sd, -; }
sync_out(){ mkdir -p $REPO/results/pdc && cp results/*$TS* $REPO/results/pdc/ 2>/dev/null; }

if [[ " $PHASES " == *" P1 "* ]]; then
echo "== P1: CPU" | tee -a $LOG
for tag in $TAGS; do
  case $tag in 1m|2m) REPS=2;; *) REPS=3;; esac
  for key in $KEYS; do
    f=$PD/pdc_${tag}_${key}.tsv; np=$(pairs $tag $key)
    if [ "$np" -gt "$CAP" ]; then echo "!!! SKIP $tag $key: $np pairs > cap $CAP" | tee -a $LOG; SKIP=$((SKIP+1)); continue; fi
    for rep in $(seq $REPS); do for w in W1 W2 W3; do
      run "P1 $tag $key $w rep=$rep ($np pairs)" ./cape --data $f --rules "${!w}" --threads $T --seed 1 --strategy $(shuf_s) \
          --csv $OUT --label "P1,$w,pdc_${tag}_${key},$tag;rep=$rep"
    done; done
    sync_out
  done
done
fi

if [[ " $PHASES " == *" P2 "* ]]; then
echo "== P2: decision audit" | tee -a $LOG
for tag in 250k 1m; do for key in $KEYS; do
  f=$PD/pdc_${tag}_${key}.tsv; [ -f $f ] || continue; np=$(pairs $tag $key); [ "$np" -gt "$CAP" ] && continue
  for w in W1 W2 W3; do
    run "P2 $tag $key $w" ./cape --data $f --rules "${!w}" --threads $T --seed 1 --strategy global,perpart,pilot,size,cape,capeH \
        --audit $AUD --label "P2,$w,pdc_${tag}_${key},$tag"
  done; done; done
sync_out
fi

if [[ " $PHASES " != *" P3 "* ]]; then echo "== P3 not selected" | tee -a $LOG
elif [ $HAVE_GPU = 1 ]; then
  echo "== P3: GPU" | tee -a $LOG
  for tag in $TAGS; do f=$PD/pdc_${tag}_catbrand.tsv; [ -f $f ] || continue; np=$(pairs $tag catbrand); [ "$np" -gt "$CAP" ] && continue
    for w in W1 W2 W3; do run "P3 $tag catbrand $w" ./cape_gpu --gpu-cost --data $f --rules "${!w}" --threads $T --reps 5 --csv $GOUT --label "P3,$w,pdc_${tag}_catbrand,$tag"; done
  done
else echo "== P3 skipped (no nvcc)" | tee -a $LOG; fi

echo "hash mismatches in log: $(grep -c MISMATCH $LOG)  failed: $FAILS  skipped over cap: $SKIP" | tee -a $LOG
sync_out; echo ">>> done: results in $REPO/results/pdc/  (commit + push)"
