#!/usr/bin/env bash
# CAPE-ER batch 4: GPU executor (RTX 4050) vs CPU OpenMP, every strategy.
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch4.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK
export PATH=/usr/local/cuda/bin:$PATH
NVFLAGS="-O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp"
nvcc $NVFLAGS src/cape_gpu.cu -o cape_gpu 2>build_gpu.log || nvcc $NVFLAGS -allow-unsupported-compiler src/cape_gpu.cu -o cape_gpu 2>>build_gpu.log \
  || { echo "GPU build failed - see ~/cape-er/build_gpu.log"; cp build_gpu.log $SRC/results/; exit 1; }
mkdir -p data results; OUT=results/batch4_$(date +%Y%m%d_%H%M).csv
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
gen(){ [ -f "$1" ] || python3 gen/gen_synth.py --parts $2 --max-size $3 --h $4 --seed $5 --out "$1"; }

echo ">>> E8: GPU vs CPU, W2, h = 0 / 0.5 / 1"
for h in 0 0.5 1; do f=data/syn_h${h}_s1.tsv; gen $f 1000 8000 $h 1
  ./cape_gpu --data $f --rules "$W2" --threads 20 --csv $OUT --label "E8,W2,h=$h,size=72M"; done
echo ">>> E8b: GPU vs CPU, W1 and W3, h=1"
for w in W1 W3; do ./cape_gpu --data data/syn_h1_s1.tsv --rules "${!w}" --threads 20 --csv $OUT --label "E8,$w,h=1,size=72M"; done
echo ">>> E9: GPU vs CPU at scale, W2, h=1"
for m in 16000 32000; do f=data/scale_m${m}_h1_s1.tsv; gen $f 1000 $m 1 1
  ./cape_gpu --data $f --rules "$W2" --threads 20 --reps 2 --csv $OUT --label "E9,W2,h=1,max=$m"; done
mkdir -p $SRC/results && cp $OUT $SRC/results/
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
