#!/usr/bin/env bash
# CAPE-ER batch 6b: finish batch 6 (GPU + MPI on WDC x10) and copy all batch 6 results.
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch6b.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK
export PATH=/usr/local/cuda/bin:$PATH
mkdir -p $SRC/results; cp results/batch6_*.csv results/wdc_convert_log.txt $SRC/results/ 2>/dev/null || true   # CPU part from batch 6
mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi
nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu 2>build_gpu.log \
  || nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -allow-unsupported-compiler -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu
GOUT=results/batch6gpu_$(date +%Y%m%d_%H%M).csv; MOUT=results/batch6mpi_$(date +%Y%m%d_%H%M).csv
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
echo ">>> E12: GPU (GPU cost model), real data x10"
for w in W1 W2 W3; do ./cape_gpu --gpu-cost --data data/wdc_x10.tsv --rules "${!w}" --threads 20 --csv $GOUT --label "E12,$w,wdc=x10,gpu"; done
echo ">>> E13: MPI 4x5 and 10x2, real data x10"
for cfg in "4:5,5,5,5" "10:2,2,2,2,2,2,2,2,2,2"; do n=${cfg%%:*}; rts=${cfg#*:}
  for a in lptcost lptcost+split; do mpirun --bind-to none --oversubscribe -np $n ./cape_mpi --data data/wdc_x10.tsv --rank-threads $rts --assign $a --csv $MOUT --label "E13,W2,wdc=x10,np=$n" | tail -5; done; done
cp $GOUT $MOUT $SRC/results/
echo ">>> done: results copied to C:\\programs\\PDC\\cape-er\\results\\"
