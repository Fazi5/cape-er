#!/usr/bin/env bash
# CAPE-ER multi-node step 3 (run in Ubuntu on FAZI's laptop only):
#   bash 03_link_nodes.sh <partner_ip> <partner_ubuntu_user>
# Passwordless SSH to the partner, copies code + data to /opt/cape-er on both PCs,
# builds there (each PC compiles for its own CPU), writes the MPI host file, and
# runs a 2-node hello test.  Asks for the partner's Ubuntu password once.
set -e
PIP=$1; PUSER=$2; [ -n "$PIP" ] && [ -n "$PUSER" ] || { echo "usage: bash 03_link_nodes.sh <partner_ip> <partner_user>"; exit 1; }
MYIP=${MYIP:-$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')}  # IP of the interface that reaches the network
echo ">>> this PC: $MYIP   partner: $PIP   (set MYIP=... before the command if this IP is wrong)"
SRC=/mnt/c/programs/PDC/cape-er; D=/opt/cape-er
mkdir -p ~/.ssh && chmod 700 ~/.ssh; [ -f ~/.ssh/id_ed25519 ] || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
for H in "$PIP" "$MYIP"; do grep -q "^Host $H\$" ~/.ssh/config 2>/dev/null || printf "Host %s\n  Port 2222\n  StrictHostKeyChecking accept-new\n" "$H" >> ~/.ssh/config; done
printf "Host %s\n  User %s\n" "$PIP" "$PUSER" >> ~/.ssh/config; chmod 600 ~/.ssh/config
echo ">>> copying SSH key to partner (enter the PARTNER's Ubuntu password once)"
ssh-copy-id -p 2222 "$PUSER@$PIP"
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys; chmod 600 ~/.ssh/authorized_keys
ssh "$PIP" true && echo ">>> SSH to partner works"
[ "$(ssh $PIP mpirun --version 2>&1 | grep -o 'Open MPI) [0-9.]*')" == "$(mpirun --version 2>&1 | grep -o 'Open MPI) [0-9.]*')" ] || { echo "!!! Open MPI versions differ:"; mpirun --version 2>&1 | grep "Open MPI"; ssh $PIP mpirun --version 2>&1 | grep "Open MPI"; exit 1; }
echo ">>> syncing code and data"
mkdir -p $D/data $D/results
cp -r $SRC/src $SRC/gen $SRC/multinode $D/
for f in syn_h1_s1 syn_h0_s1 scale_m16000_h1_s1 wdc_x10; do [ -f ~/cape-er/data/$f.tsv ] && cp -u ~/cape-er/data/$f.tsv $D/data/; done
[ -f $D/data/syn_h0_s1.tsv ] || python3 $D/gen/gen_synth.py --parts 1000 --max-size 8000 --h 0 --seed 1 --out $D/data/syn_h0_s1.tsv
ssh $PIP "mkdir -p $D/results"; rsync -a -e "ssh" $D/src $D/gen $D/multinode $D/data $PIP:$D/
echo ">>> building on both PCs"
(cd $D && mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi && g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape)
ssh $PIP "cd $D && mpicxx -O3 -march=native -fopenmp -std=c++17 src/cape_mpi.cpp -o cape_mpi && g++ -O3 -march=native -fopenmp -std=c++17 src/cape.cpp -o cape"
printf "%s slots=1\n%s slots=1\n" "$MYIP" "$PIP" > $D/hosts
echo "$PIP" > $D/partner_ip
SUB=$(echo $MYIP | cut -d. -f1-3).0/24
echo ">>> 2-node MPI test (subnet $SUB)"
mpirun --hostfile $D/hosts -np 2 --mca btl_tcp_if_include $SUB --mca oob_tcp_if_include $SUB hostname \
  || mpirun --hostfile $D/hosts -np 2 --mca btl_tcp_if_include $SUB --prtemca oob_tcp_if_include $SUB hostname
echo ">>> if you see BOTH hostnames above, the cluster works. Next: bash $D/multinode/04_run_multinode.sh"
