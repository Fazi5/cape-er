#!/usr/bin/env bash
# CAPE-ER multi-node step 2 (run in Ubuntu on BOTH PCs):  bash 02_node_setup.sh
# Installs MPI + SSH server (port 2222, so it never clashes with Windows' own SSH),
# creates /opt/cape-er, and prints what the other PC needs to know.
set -e
sudo apt-get update -y
sudo apt-get install -y openssh-server openmpi-bin libopenmpi-dev build-essential rsync python3-numpy python3-pandas python3-matplotlib
echo "Port 2222" | sudo tee /etc/ssh/sshd_config.d/cape-er.conf >/dev/null
sudo systemctl daemon-reload 2>/dev/null || true
(sudo systemctl restart ssh.socket 2>/dev/null; sudo systemctl enable --now ssh 2>/dev/null; sudo systemctl restart ssh 2>/dev/null) || sudo service ssh restart
sleep 1
sudo mkdir -p /opt/cape-er && sudo chown "$USER" /opt/cape-er
IP=$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')
echo "=================================================="
echo " user      : $USER"
echo " hostname  : $(hostname)"
echo " IP        : ${IP:-NOT FOUND (is mirrored networking on? run 01_windows_setup.ps1 and reopen Ubuntu)}"
echo " Ubuntu    : $(lsb_release -ds)"
echo " Open MPI  : $(mpirun --version 2>&1 | grep -o 'Open MPI) [0-9.]*')"
echo " threads   : $(nproc)    RAM: $(free -g | awk '/Mem/{print $2}') GB"
echo " sshd 2222 : $(ss -ltn | grep -q ':2222 ' && echo listening || echo NOT LISTENING)"
echo "=================================================="
