#!/usr/bin/env bash
# CAPE-ER independent reproduction on a second PC (written for Muhib's Ryzen 5 5600X / RTX 4070).
# Run in Ubuntu from anywhere inside the repo:   bash scripts/run_repro_partner.sh [--no-gpu]
# Stages: R0 reference check -> R1 heterogeneity (E2) x5 repeats -> R2 thread scaling x5
#         -> R2b cost-model accuracy (1 thread) -> R3 decision audit (pilot, size, cape, capeH) -> R4 GPU (only if nvcc is installed).
# Data is regenerated from the same generator + seeds as the original runs; strategy order is
# randomised per run; every run is logged and failures are recorded, not skipped.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
WORK=~/cape-er-repro; mkdir -p $WORK/data $WORK/results; cd $WORK
TS=$(date +%Y%m%d_%H%M%S); HOST=$(hostname)
OUT=results/repro_${HOST}_$TS.csv; AUD=results/repro_audit_${HOST}_$TS.csv; GOUT=results/repro_gpu_${HOST}_$TS.csv
LOG=results/repro_${HOST}_$TS.log; MAN=results/repro_${HOST}_$TS.manifest.txt
T=$(nproc); REPS=5
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
cp -r $REPO/src $REPO/gen . || exit 1
g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape || { echo "CPU build failed"; exit 1; }
HAVE_GPU=0; [ "${1:-}" != "--no-gpu" ] && command -v nvcc >/dev/null && \
  nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu 2>gpu_build.log && HAVE_GPU=1
gen(){ [ -f data/syn_h$1_s$2.tsv ] || python3 gen/gen_synth.py --parts 1000 --max-size 8000 --h $1 --seed $2 --out data/syn_h$1_s$2.tsv >/dev/null; }
for h in 0 0.5 1; do for s in 1 2 3; do gen $h $s; done; done
{ echo "== CAPE-ER reproduction manifest $TS on $HOST"; lscpu | grep 'Model name'; echo "threads=$T"; free -g | head -2
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>/dev/null || echo "no GPU visible"
  g++ --version | head -1; command -v nvcc >/dev/null && nvcc --version | tail -1; echo "GPU build: $HAVE_GPU"
  echo "repo commit: $(git -C $REPO rev-parse HEAD 2>/dev/null)"; md5sum src/*; md5sum data/*.tsv
  echo "flags: -O3 -march=native -fopenmp -std=c++17; repeats=$REPS; strategy order randomised per run"; } > $MAN 2>&1
cat $MAN
FAILS=0
run(){ local label=$1; shift; echo ">>> $label" | tee -a $LOG
  if ! "$@" 2>&1 | tee -a $LOG | tail -6; then echo "!!! FAILED: $label" | tee -a $LOG; FAILS=$((FAILS+1)); fi; }
shuf_strats(){ echo "$1" | tr ',' '\n' | shuf | paste -sd, -; }

echo "== R0: reference check (original run: 100993 candidates, hash 9c84af82bd85da80)" | tee -a $LOG
./cape --data data/syn_h1_s1.tsv --rules "$W2" --strategy fixed --seed 1 --threads $T --csv results/r0_$TS.csv --label "R0,W2,h=1,seed=1" | tee -a $LOG
if grep -q "9c84af82bd85da80" results/r0_$TS.csv && grep -q ",100993," results/r0_$TS.csv; then echo "R0 PASS: identical to the original laptop" | tee -a $LOG
else echo "!!! R0 MISMATCH vs original laptop - stop and report" | tee -a $LOG; FAILS=$((FAILS+1)); fi

echo "== R1: heterogeneity x workloads x 3 data seeds x $REPS repeats" | tee -a $LOG
for rep in $(seq $REPS); do for w in W1 W2 W3; do for h in 0 0.5 1; do for s in 1 2 3; do
  run "R1 rep=$rep $w h=$h seed=$s" ./cape --data data/syn_h${h}_s$s.tsv --rules "${!w}" --threads $T --seed $s \
      --strategy $(shuf_strats fixed,global,perpart,pilot,size,cape,capeH) --csv $OUT --label "R1,$w,h=$h,seed=$s;rep=$rep"
done; done; done; done

echo "== R2: thread scaling (W2, h=0.5, seed 1) x $REPS repeats" | tee -a $LOG
for rep in $(seq $REPS); do for t in 1 2 4 6 8 10 12; do [ $t -le $T ] || continue
  run "R2 rep=$rep t=$t" ./cape --data data/syn_h0.5_s1.tsv --rules "$W2" --threads $t --seed 1 \
      --strategy $(shuf_strats fixed,global,perpart,cape,capeH) --csv $OUT --label "R2,W2,h=0.5,t=$t;rep=$rep"
done; done

echo "== R2b: cost-model accuracy (1 thread: predicted global-plan time vs measured)" | tee -a $LOG
for w in W1 W2 W3; do for h in 0 1; do
  run "R2b $w h=$h" ./cape --data data/syn_h${h}_s1.tsv --rules "${!w}" --threads 1 --seed 1 --strategy global,cape --csv $OUT --audit $AUD --label "R2b,$w,h=$h,t=1"
done; done
echo "== R3: decision audit, cape vs capeH (default and stress settings)" | tee -a $LOG
for w in W1 W2 W3; do for h in 0 0.5 1; do
  run "R3 $w h=$h default" ./cape --data data/syn_h${h}_s1.tsv --rules "${!w}" --threads $T --seed 1 --strategy global,perpart,pilot,size,cape,capeH --audit $AUD --label "R3,$w,h=$h,default"
  run "R3 $w h=$h stress"  ./cape --data data/syn_h${h}_s1.tsv --rules "${!w}" --threads $T --seed 1 --strategy global,perpart,pilot,size,cape,capeH --z 1.0 --min-gain 0 --audit $AUD --label "R3,$w,h=$h,stress"
done; done

if [ $HAVE_GPU = 1 ]; then
  echo "== R4: GPU (CPU cost model and GPU cost model), $REPS timed kernels each" | tee -a $LOG
  for h in 0 0.5 1; do
    run "R4 W2 h=$h cpu-model" ./cape_gpu --data data/syn_h${h}_s1.tsv --rules "$W2" --threads $T --reps $REPS --csv $GOUT --label "R4,W2,h=$h,cpu-model"
    run "R4 W2 h=$h gpu-model" ./cape_gpu --gpu-cost --data data/syn_h${h}_s1.tsv --rules "$W2" --threads $T --reps $REPS --csv $GOUT --label "R4,W2,h=$h,gpu-model"
  done
  for w in W1 W3; do run "R4 $w h=1 gpu-model" ./cape_gpu --gpu-cost --data data/syn_h1_s1.tsv --rules "${!w}" --threads $T --reps $REPS --csv $GOUT --label "R4,$w,h=1,gpu-model"; done
else echo "== R4 skipped (no nvcc; run scripts/install_cuda_wsl.sh first, or see gpu_build.log)" | tee -a $LOG; fi

echo "hash mismatches in log: $(grep -c MISMATCH $LOG)" | tee -a $LOG; echo "failed runs: $FAILS" | tee -a $LOG
mkdir -p $REPO/results/repro && cp results/*$TS* $REPO/results/repro/ 2>/dev/null
echo ">>> done: results in $REPO/results/repro/ (commit and push them, or send the folder)"
