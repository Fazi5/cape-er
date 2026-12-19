#!/usr/bin/env bash
# CAPE-ER E14c (run on FAZI's laptop, AFTER the CUDA install on the partner PC has finished):
#   bash /mnt/c/programs/PDC/cape-er/multinode/04c_out_of_sample.sh
# 1) Out-of-sample test of the profiled weights (115:100 were derived from E14's four datasets;
#    here they are applied to two datasets that were NOT used to derive them), with standalone
#    runs on both PCs so the ideal two-PC time can be computed.
# 2) One clean repeat of the E14b profiled configurations whose 3rd repetition may have
#    overlapped the partner's CUDA download.
set -uo pipefail
SRC=/mnt/c/programs/PDC/cape-er; D=/opt/cape-er; cd $D
PIP=$(cat partner_ip); MYIP=$(head -1 hosts | cut -d' ' -f1); SUB=$(echo $MYIP | cut -d. -f1-3).0/24
T1=$(nproc); T2=$(ssh $PIP nproc)
ssh $PIP "pgrep -x apt-get >/dev/null || pgrep -x dpkg >/dev/null" && { echo "partner is still installing packages - wait and rerun"; exit 1; }
MPI="mpirun --bind-to none --mca btl_tcp_if_include $SUB --prtemca oob_tcp_if_include $SUB"
TS=$(date +%Y%m%d_%H%M%S); OUT=results/multinode_oos_$TS.csv; LOG=results/multinode_oos_$TS.log
NEW="syn_h1_s2 syn_h0.5_s1"
for ds in $NEW; do [ -f data/$ds.tsv ] || cp ~/cape-er/data/$ds.tsv data/ 2>/dev/null || python3 gen/gen_synth.py --parts 1000 --max-size 8000 --h $(echo $ds | sed "s/syn_h\(.*\)_s.*/\1/") --seed ${ds##*_s} --out data/$ds.tsv; done
rsync -a data/syn_h1_s2.tsv data/syn_h0.5_s1.tsv $PIP:$D/data/ || { echo "copy failed"; exit 1; }
{ echo "E14c manifest $TS: profiled weights 115:100 (derived from syn_h1_s1, scale_m16000_h1_s1, syn_h0_s1, wdc_x10)"
  md5sum data/syn_h1_s2.tsv data/syn_h0.5_s1.tsv; ssh $PIP "cd $D && md5sum data/syn_h1_s2.tsv data/syn_h0.5_s1.tsv"; md5sum src/*.cpp; } | tee $LOG
FAILS=0
run(){ local label=$1; shift; echo ">>> $label" | tee -a $LOG
  if ! "$@" 2>&1 | tee -a $LOG | tail -7; then echo "!!! FAILED: $label" | tee -a $LOG; FAILS=$((FAILS+1)); fi; }
S="--rules 3,4,5;0,1,4;2,5,6 --strategy fixed,global,perpart,cape,capeH --seed 1"
for rep in 1 2 3; do for ds in $NEW; do
  run "[$rep] $ds laptop-only"  $MPI -np 1 --host $MYIP:1 ./cape_mpi --data data/$ds.tsv $S --rank-threads $T1 --assign lptcost+split --csv $OUT --label "E14c,W2,$ds,laptop-only;rep=$rep"
  run "[$rep] $ds partner-only" $MPI -np 1 --host $PIP:1 ./cape_mpi --data data/$ds.tsv $S --rank-threads $T2 --assign lptcost+split --csv $D/results/partner_oos_$TS.csv --label "E14c,W2,$ds,partner-only;rep=$rep"
  for cfg in "cyclic threads" "lptcost+split threads" "lpt+split 115,100" "lptcost+split 115,100"; do set -- $cfg
    run "[$rep] $ds two-$1 $2" $MPI -np 2 --hostfile hosts ./cape_mpi --data data/$ds.tsv $S --rank-threads $T1,$T2 --assign $1 --rank-weights $2 --csv $OUT --label "E14c,W2,$ds,two-$1-$([ $2 = threads ] && echo threads || echo profiled);rep=$rep"
  done
done; done
for ds in syn_h1_s1 scale_m16000_h1_s1 syn_h0_s1 wdc_x10; do for a in lpt+split lptcost+split; do
  run "[rep4] $ds two-$a profiled (clean repeat)" $MPI -np 2 --hostfile hosts ./cape_mpi --data data/$ds.tsv $S --rank-threads $T1,$T2 --assign $a --rank-weights 115,100 --csv $OUT --label "E14b,W2,$ds,two-$a-profiled;rep=4"
done; done
rsync -a $PIP:$D/results/partner_oos_$TS.csv results/ && tail -n +2 results/partner_oos_$TS.csv >> $OUT || echo "!!! could not fetch partner-only results" | tee -a $LOG
echo "hash mismatches: $(grep -c MISMATCH $LOG)  failed runs: $FAILS  rows: $(($(wc -l < $OUT)-1))" | tee -a $LOG
cp $OUT $LOG $SRC/results/ && echo ">>> done: C:\\programs\\PDC\\cape-er\\results\\$(basename $OUT)"
