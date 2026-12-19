#!/usr/bin/env bash
# Install the CUDA toolkit inside WSL Ubuntu (WSL-Ubuntu repo: no Linux driver; the Windows
# NVIDIA driver provides GPU access).  Run:  bash scripts/install_cuda_wsl.sh
set -e
nvidia-smi >/dev/null || { echo "nvidia-smi not working in WSL - update the Windows NVIDIA driver first"; exit 1; }
if ! command -v nvcc >/dev/null && [ ! -x /usr/local/cuda/bin/nvcc ]; then
  cd /tmp && wget -q https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb
  sudo dpkg -i cuda-keyring_1.1-1_all.deb && sudo apt-get update -y && sudo apt-get install -y cuda-toolkit
fi
grep -q '/usr/local/cuda/bin' ~/.bashrc || echo 'export PATH=/usr/local/cuda/bin:$PATH' >> ~/.bashrc
export PATH=/usr/local/cuda/bin:$PATH; nvcc --version | tail -1
echo "Done. Open a new terminal (or: source ~/.bashrc) so nvcc is on PATH."
