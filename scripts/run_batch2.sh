#!/usr/bin/env bash
# CAPE-ER batch 2: E4 scale + E5 sensitivity.  Run from WSL:
#   bash /mnt/c/programs/PDC/cape-er/scripts/run_batch2.sh
set -e
SRC=/mnt/c/programs/PDC/cape-er; WORK=~/cape-er
mkdir -p $WORK && cp -r $SRC/src $SRC/gen $WORK/ && cd $WORK && g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape
mkdir -p data results; OUT=results/batch2_$(date +%Y%m%d_%H%M).csv
W2="3,4,5;0,1,4;2,5,6"
gen(){ [ -f "$1" ] || python3 gen/gen_synth.py --parts $2 --max-size $3 --h $4 --seed $5 --out "$1"; }

echo ">>> E4a: bigger partitions (max-size x1,x2,x4), h=0.5 and h=1"
for h in 0.5 1; do for m in 8000 16000 32000; do for seed in 1 2; do
  f=data/scale_m${m}_h${h}_s${seed}.tsv; gen $f 1000 $m $h $seed
  ./cape --data $f --rules "$W2" --threads 20 --seed $seed --csv $OUT --label "E4a,W2,h=$h,max=$m" | tail -4; done; done; done

echo ">>> E4b: more partitions (count x1,x2,x4), h=0.5 and h=1"
for h in 0.5 1; do for p in 1000 2000 4000; do for seed in 1 2; do
  f=data/scale_p${p}_h${h}_s${seed}.tsv; gen $f $p 8000 $h $seed
  ./cape --data $f --rules "$W2" --threads 20 --seed $seed --csv $OUT --label "E4b,W2,h=$h,parts=$p" | tail -4; done; done; done

echo ">>> E5: CAPE parameter sensitivity (W2, h=0 and h=1, 3 seeds)"
for h in 0 1; do for seed in 1 2 3; do
  f=data/syn_h${h}_s${seed}.tsv; gen $f 1000 8000 $h $seed
  ./cape --data $f --rules "$W2" --threads 20 --seed $seed --strategy global --csv $OUT --label "E5,W2,h=$h,base=global" | tail -1
  for v in 32 64 128 256 512; do ./cape --data $f --rules "$W2" --threads 20 --seed $seed --strategy cape --s0 $v --csv $OUT --label "E5,W2,h=$h,s0=$v" | tail -1; done
  for v in 1.0 1.645 2.326 3.0; do ./cape --data $f --rules "$W2" --threads 20 --seed $seed --strategy cape --z $v --csv $OUT --label "E5,W2,h=$h,z=$v" | tail -1; done
  for v in 0 0.02 0.05 0.1 0.2; do ./cape --data $f --rules "$W2" --threads 20 --seed $seed --strategy cape --min-gain $v --csv $OUT --label "E5,W2,h=$h,mg=$v" | tail -1; done
  for v in 512 1024 2048 4096; do ./cape --data $f --rules "$W2" --threads 20 --seed $seed --strategy cape --smax $v --csv $OUT --label "E5,W2,h=$h,smax=$v" | tail -1; done
done; done
mkdir -p $SRC/results && cp $OUT $SRC/results/
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
