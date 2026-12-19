#!/usr/bin/env bash
# CAPE-ER batch 3b: MPI with partition splitting (lpt+split, lptcost+split).
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch3b.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK
g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape
mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi
mkdir -p data results; OUT=results/batch3b_$(date +%Y%m%d_%H%M).csv
MPI="mpirun --bind-to none --oversubscribe"

echo ">>> E6b: ranks x threads with splitting, h=1"
for seed in 1 2; do f=data/syn_h1_s${seed}.tsv
  for cfg in "1:20" "2:10" "4:5" "5:4" "10:2" "20:1"; do n=${cfg%%:*}; t=${cfg##*:}
    rts=$(printf "$t,%.0s" $(seq $n)); rts=${rts%,}
    for a in lptcost+split; do
      $MPI -np $n ./cape_mpi --data $f --seed $seed --rank-threads $rts --assign $a --csv $OUT --label "E6,W2,h=1,cfg=${n}x${t}" | tail -5; done; done; done

echo ">>> E7b: split policies x rank capacities, h=1"
for seed in 1 2; do f=data/syn_h1_s${seed}.tsv
  for rts in "5,5,5,5" "12,4,2,2" "8,8,2,2"; do
    for a in lpt+split lptcost+split; do
      $MPI -np 4 ./cape_mpi --data $f --seed $seed --rank-threads $rts --assign $a --csv $OUT --label "E7,W2,h=1,cap=${rts//,/:}" | tail -5; done; done; done

mkdir -p $SRC/results && cp $OUT $SRC/results/
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
