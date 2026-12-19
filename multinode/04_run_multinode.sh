#!/usr/bin/env bash
# CAPE-ER multi-node step 4 (run in Ubuntu on FAZI's laptop):  bash /opt/cape-er/multinode/04_run_multinode.sh
# E14: one PC alone vs both PCs together, and partition-assignment policies across
# two genuinely different machines.  Results -> C:\programs\PDC\cape-er\results\
set -e
D=/opt/cape-er; cd $D
PIP=$(cat partner_ip); MYIP=$(head -1 hosts | cut -d' ' -f1); SUB=$(echo $MYIP | cut -d. -f1-3).0/24
T1=$(nproc); T2=$(ssh $PIP nproc)
V=$(mpirun --version | grep -o '[0-9]\+\.[0-9]\+' | head -1 | cut -d. -f1)
if [ "$V" -ge 5 ]; then OOB="--prtemca oob_tcp_if_include $SUB"; else OOB="--mca oob_tcp_if_include $SUB"; fi
MPI="mpirun --bind-to none --mca btl_tcp_if_include $SUB $OOB"
TS=$(date +%Y%m%d_%H%M); OUT=results/multinode_$TS.csv; LOG=results/multinode_$TS.log
STRATS=fixed,global,perpart,cape,capeH
W2="3,4,5;0,1,4;2,5,6"
{ echo "laptop $MYIP threads=$T1 | partner $PIP threads=$T2 | Open MPI $V"; lscpu | grep 'Model name'; ssh $PIP "lscpu | grep 'Model name'"; ping -c 10 -q $PIP | tail -2; } | tee $LOG
for rep in 1 2; do
 for ds in syn_h1_s1 scale_m16000_h1_s1 syn_h0_s1 wdc_x10; do
  f=$D/data/$ds.tsv; [ -f $f ] || { echo "skip $ds (missing)"; continue; }
  echo ">>> [$rep] $ds : laptop alone"
  $MPI -np 1 --host $MYIP:1 ./cape_mpi --data $f --rules "$W2" --strategy $STRATS --rank-threads $T1 --assign lptcost+split --csv $OUT --label "E14,W2,$ds,laptop-only" | tee -a $LOG | tail -6
  echo ">>> [$rep] $ds : partner alone"
  $MPI -np 1 --host $PIP:1 ./cape_mpi --data $f --rules "$W2" --strategy $STRATS --rank-threads $T2 --assign lptcost+split --csv $D/results/partner_$TS.csv --label "E14,W2,$ds,partner-only" | tee -a $LOG | tail -6
  for cfg in "block threads" "cyclic threads" "lpt+split threads" "lptcost+split threads" "lpt+split auto" "lptcost+split auto"; do
    set -- $cfg
    echo ">>> [$rep] $ds : both PCs, assign=$1 weights=$2"
    $MPI -np 2 --hostfile hosts ./cape_mpi --data $f --rules "$W2" --strategy $STRATS --rank-threads $T1,$T2 --assign $1 --rank-weights $2 --csv $OUT --label "E14,W2,$ds,two-$1-$2" | tee -a $LOG | tail -9
  done
 done
done
rsync -a $PIP:$D/results/partner_$TS.csv results/ 2>/dev/null && cat results/partner_$TS.csv | tail -n +2 >> $OUT || echo "(could not fetch partner-only results)"
mkdir -p /mnt/c/programs/PDC/cape-er/results && cp $OUT $LOG /mnt/c/programs/PDC/cape-er/results/
echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
