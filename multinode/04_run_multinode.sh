#!/usr/bin/env bash
# CAPE-ER multi-node step 4 (run in Ubuntu on FAZI's laptop):
#   bash /mnt/c/programs/PDC/cape-er/multinode/04_run_multinode.sh
# E14: laptop alone vs partner alone vs both PCs, and partition-assignment policies
# across two genuinely different machines.  Every run is logged; a failed run is
# recorded and the batch continues.  A manifest records inputs, builds and hardware.
set -uo pipefail
SRC=/mnt/c/programs/PDC/cape-er; D=/opt/cape-er; cd $D
PIP=$(cat partner_ip); MYIP=$(head -1 hosts | cut -d' ' -f1); SUB=$(echo $MYIP | cut -d. -f1-3).0/24
TS=$(date +%Y%m%d_%H%M%S); OUT=results/multinode_$TS.csv; LOG=results/multinode_$TS.log; MAN=results/multinode_$TS.manifest.txt
# ---- refresh code on both PCs and rebuild (each PC compiles for its own CPU)
cp -r $SRC/src $SRC/gen $SRC/multinode $D/ && rsync -a $D/src $D/gen $D/multinode $PIP:$D/ || { echo "sync failed"; exit 1; }
BUILD="cd $D && mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi"
bash -c "$BUILD" && ssh $PIP "$BUILD" || { echo "build failed"; exit 1; }
T1=$(nproc); T2=$(ssh $PIP nproc)
V=$(mpirun --version 2>&1 | grep -o 'Open MPI) [0-9]*' | grep -o '[0-9]*$'); V=${V:-5}
if [ "$V" -ge 5 ]; then OOB="--prtemca oob_tcp_if_include $SUB"; else OOB="--mca oob_tcp_if_include $SUB"; fi
MPI="mpirun --bind-to none --mca btl_tcp_if_include $SUB $OOB"
STRATS=fixed,global,perpart,cape,capeH; W2="3,4,5;0,1,4;2,5,6"
DATASETS="syn_h1_s1 scale_m16000_h1_s1 syn_h0_s1 wdc_x10"
{ echo "== CAPE-ER E14 manifest $TS"; echo "laptop $MYIP $(hostname) threads=$T1 | partner $PIP $(ssh $PIP hostname) threads=$T2"
  lscpu | grep 'Model name'; ssh $PIP "lscpu | grep 'Model name'"; free -g | head -2; ssh $PIP "free -g | head -2"
  echo "Open MPI $(dpkg-query -W -f='${Version}' openmpi-bin) | partner $(ssh $PIP "dpkg-query -W -f='\${Version}' openmpi-bin")"
  g++ --version | head -1; echo "build: mpicxx -O3 -march=native -fopenmp -std=c++17 (built separately on each PC)"
  echo "-- source md5 (laptop | partner)"; md5sum src/*.cpp; ssh $PIP "cd $D && md5sum src/*.cpp"
  echo "-- data md5 (laptop | partner)"; for ds in $DATASETS; do [ -f data/$ds.tsv ] && md5sum data/$ds.tsv; done; ssh $PIP "cd $D && md5sum data/*.tsv"
  echo "-- network"; ping -c 20 -q $PIP | tail -2
  echo "strategies=$STRATS rules=$W2 seed=1 (fixed data; repeats rerun identical inputs)"; } > $MAN 2>&1
cat $MAN
FAILS=0
run(){ local label=$1; shift; echo ">>> $label" | tee -a $LOG
  if ! "$@" 2>&1 | tee -a $LOG | tail -7; then echo "!!! FAILED: $label" | tee -a $LOG; FAILS=$((FAILS+1)); fi; }
for rep in 1 2 3; do
 for ds in $DATASETS; do
  f=$D/data/$ds.tsv; [ -f $f ] || { echo "!!! missing $ds" | tee -a $LOG; continue; }
  COMMON="--data $f --rules $W2 --strategy $STRATS --seed 1"
  run "[$rep] $ds laptop-only" $MPI -np 1 --host $MYIP:1 ./cape_mpi $COMMON --rank-threads $T1 --assign lptcost+split --csv $OUT --label "E14,W2,$ds,laptop-only;rep=$rep"
  run "[$rep] $ds partner-only" $MPI -np 1 --host $PIP:1 ./cape_mpi $COMMON --rank-threads $T2 --assign lptcost+split --csv $D/results/partner_$TS.csv --label "E14,W2,$ds,partner-only;rep=$rep"
  for cfg in "block threads" "cyclic threads" "lpt+split threads" "lptcost+split threads" "lpt+split auto" "lptcost+split auto"; do
    set -- $cfg
    run "[$rep] $ds two-PC $1 $2" $MPI -np 2 --hostfile hosts ./cape_mpi $COMMON --rank-threads $T1,$T2 --assign $1 --rank-weights $2 --csv $OUT --label "E14,W2,$ds,two-$1-$2;rep=$rep"
  done
 done
done
rsync -a $PIP:$D/results/partner_$TS.csv results/ && tail -n +2 results/partner_$TS.csv >> $OUT || echo "!!! could not fetch partner-only results" | tee -a $LOG
grep -c MISMATCH $LOG | xargs -I{} echo "hash mismatches in log: {}" | tee -a $LOG
echo "failed runs: $FAILS" | tee -a $LOG; echo "rows: $(($(wc -l < $OUT)-1))" | tee -a $LOG
mkdir -p $SRC/results && cp $OUT $LOG $MAN $SRC/results/
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\multinode_$TS.*"
