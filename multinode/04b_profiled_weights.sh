#!/usr/bin/env bash
# CAPE-ER E14b (run on FAZI's laptop after 04): two-PC runs with PROFILED capacity weights,
# i.e. the speed ratio measured in today's laptop-only vs partner-only runs (laptop ~1.15x faster).
#   bash /mnt/c/programs/PDC/cape-er/multinode/04b_profiled_weights.sh [laptop_weight partner_weight]
set -uo pipefail
SRC=/mnt/c/programs/PDC/cape-er; D=/opt/cape-er; cd $D
WL=${1:-115}; WP=${2:-100}
PIP=$(cat partner_ip); MYIP=$(head -1 hosts | cut -d' ' -f1); SUB=$(echo $MYIP | cut -d. -f1-3).0/24
T1=$(nproc); T2=$(ssh $PIP nproc)
MPI="mpirun --bind-to none --mca btl_tcp_if_include $SUB --prtemca oob_tcp_if_include $SUB"
TS=$(date +%Y%m%d_%H%M%S); OUT=results/multinode_profiled_$TS.csv; LOG=results/multinode_profiled_$TS.log
echo "profiled weights laptop:partner = $WL:$WP (from E14 standalone runs); code md5: $(md5sum src/cape.cpp | cut -c1-12)" | tee $LOG
FAILS=0
for rep in 1 2 3; do for ds in syn_h1_s1 scale_m16000_h1_s1 syn_h0_s1 wdc_x10; do for a in lpt+split lptcost+split; do
  echo ">>> [$rep] $ds two-PC $a profiled" | tee -a $LOG
  if ! $MPI -np 2 --hostfile hosts ./cape_mpi --data data/$ds.tsv --rules "3,4,5;0,1,4;2,5,6" --strategy fixed,global,perpart,cape,capeH --seed 1 \
       --rank-threads $T1,$T2 --assign $a --rank-weights $WL,$WP --csv $OUT --label "E14b,W2,$ds,two-$a-profiled;rep=$rep" 2>&1 | tee -a $LOG | tail -7
  then echo "!!! FAILED" | tee -a $LOG; FAILS=$((FAILS+1)); fi
done; done; done
echo "hash mismatches: $(grep -c MISMATCH $LOG)  failed runs: $FAILS  rows: $(($(wc -l < $OUT)-1))" | tee -a $LOG
cp $OUT $LOG $SRC/results/ && echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
