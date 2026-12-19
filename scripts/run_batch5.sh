#!/usr/bin/env bash
# CAPE-ER batch 5: GPU execution planned with a GPU-calibrated cost model.
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch5.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK
export PATH=/usr/local/cuda/bin:$PATH
NVFLAGS="-O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp"
nvcc $NVFLAGS src/cape_gpu.cu -o cape_gpu 2>build_gpu.log || nvcc $NVFLAGS -allow-unsupported-compiler src/cape_gpu.cu -o cape_gpu 2>>build_gpu.log \
  || { echo "GPU build failed - see ~/cape-er/build_gpu.log"; cp build_gpu.log $SRC/results/; exit 1; }
mkdir -p results; OUT=results/batch5_$(date +%Y%m%d_%H%M).csv
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
run_all(){
echo ">>> E10: GPU-calibrated cost model"
for h in 0 0.5 1; do ./cape_gpu --gpu-cost --data data/syn_h${h}_s1.tsv --rules "$W2" --threads 20 --csv $OUT --label "E10,W2,h=$h,size=72M"; done
for w in W1 W3; do ./cape_gpu --gpu-cost --data data/syn_h1_s1.tsv --rules "${!w}" --threads 20 --csv $OUT --label "E10,$w,h=1,size=72M"; done
for m in 16000 32000; do ./cape_gpu --gpu-cost --data data/scale_m${m}_h1_s1.tsv --rules "$W2" --threads 20 --reps 2 --csv $OUT --label "E10,W2,h=1,max=$m"; done
}
run_all 2>&1 | tee gpu_cost_log.txt
cp $OUT $SRC/results/; cp gpu_cost_log.txt $SRC/results/ 2>/dev/null || true
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
