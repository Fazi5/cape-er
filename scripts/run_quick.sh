#!/usr/bin/env bash
# CAPE-ER first experiment batch. Run from WSL:  bash /mnt/c/programs/PDC/cape-er/scripts/run_quick.sh
# Copies the code to ~/cape-er (Linux filesystem, fast I/O), builds, runs, and
# copies results back to C:\programs\PDC\cape-er\results\.
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK && g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape
mkdir -p data results; OUT=results/quick_$(date +%Y%m%d_%H%M).csv
W1="0,3;2,5,1;3,4,5;4,6,2"; W2="3,4,5;0,1,4;2,5,6"; W3="3,4,5,0;4,5,2;3,6,1"
echo ">>> generating datasets"
for h in 0 0.25 0.5 0.75 1; do for seed in 1 2 3; do
  f=data/syn_h${h}_s${seed}.tsv; [ -f $f ] || python3 gen/gen_synth.py --parts 1000 --max-size 8000 --h $h --seed $seed --out $f; done; done
echo ">>> E1/E2: strategies x heterogeneity x workload (20 threads, 3 seeds)"
for w in W1 W2 W3; do for h in 0 0.25 0.5 0.75 1; do for seed in 1 2 3; do
  ./cape --data data/syn_h${h}_s${seed}.tsv --rules "${!w}" --threads 20 --seed $seed --csv $OUT --label "E2,$w,h=$h,seed=$seed" | tail -4; done; done; done
echo ">>> E3: thread scaling (W2, h=0.5)"
for t in 1 2 4 6 8 12 14 16 20; do
  ./cape --data data/syn_h0.5_s1.tsv --threads $t --csv $OUT --label "E3,W2,h=0.5,t=$t" | tail -4; done
mkdir -p $SRC/results && cp $OUT $SRC/results/
echo ">>> done: results in C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
