#!/usr/bin/env bash
# Build only. This script never launches the resulting programs.
set -euo pipefail
cd "$(dirname "$0")"
case "$1" in
  cpu) g++ -std=c++17 -O3 -march=native -fopenmp src/cape.cpp -o cape_cost ;;
  gpu) export PATH=/usr/local/cuda/bin:$PATH
       nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native \
         -lgomp src/cape_gpu.cu -o cape_cost_gpu ;;
  *) echo "Expected cpu or gpu" >&2; exit 2 ;;
esac
