#!/usr/bin/env bash
# CAPE-ER batch 6: real data (WDC Products, Peeters et al., EDBT 2024).
# Downloads the multi-class splits (~11 MB), converts them (brand blocking),
# and runs CPU / MPI / GPU experiments on the raw data and on x5, x10 noisy expansions.
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch6.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK
export PATH=/usr/local/cuda/bin:$PATH
g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape
mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi
[ -x cape_gpu ] || nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu \
  || nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -allow-unsupported-compiler -Xcompiler -fopenmp,-march=native -lgomp src/cape_gpu.cu -o cape_gpu
mkdir -p data/wdc results; OUT=results/batch6_$(date +%Y%m%d_%H%M).csv; GOUT=results/batch6gpu_$(date +%Y%m%d_%H%M).csv; MOUT=results/batch6mpi_$(date +%Y%m%d_%H%M).csv
BASE=https://data.dws.informatik.uni-mannheim.de/largescaleproductcorpus/data/wdc-products
for z in 80multi 50multi 20multi val_multi; do [ -s data/wdc/$z.zip ] || curl -fL --retry 3 -o data/wdc/$z.zip $BASE/$z.zip; done
ls -la data/wdc
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
for k in 1 5 10; do python3 gen/wdc_convert.py data/wdc/*.zip --scale $k --out data/wdc_x$k.tsv | tee -a results/wdc_convert_log.txt; done

echo ">>> E11: CPU, real data, 3 workloads x 3 seeds"
for k in 1 5 10; do for w in W1 W2 W3; do for seed in 1 2 3; do
  ./cape --data data/wdc_x$k.tsv --rules "${!w}" --threads 20 --seed $seed --csv $OUT --label "E11,$w,wdc=x$k,seed=$seed" | tail -4; done; done; done
echo ">>> E12: GPU (GPU cost model), real data x10"
for w in W1 W2 W3; do ./cape_gpu --gpu-cost --data data/wdc_x10.tsv --rules "${!w}" --threads 20 --csv $GOUT --label "E12,$w,wdc=x10,gpu"; done
echo ">>> E13: MPI 4x5 and 10x2, real data x10"
for cfg in "4:5,5,5,5" "10:2,2,2,2,2,2,2,2,2,2"; do n=${cfg%%:*}; rts=${cfg#*:}
  for a in lptcost lptcost+split; do mpirun --bind-to none --oversubscribe -np $n ./cape_mpi --data data/wdc_x10.tsv --rank-threads $rts --assign $a --csv $MOUT --label "E13,W2,wdc=x10,np=$n" | tail -5; done; done
cp $OUT $GOUT $MOUT results/wdc_convert_log.txt $SRC/results/
echo ">>> done: results copied to C:\\programs\\PDC\\cape-er\\results\\"
