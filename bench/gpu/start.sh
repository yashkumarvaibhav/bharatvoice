#!/bin/bash
set -eu
source "$HOME/Crypto_Paper_2/aureka/env.sh"
test ! -e server.pid
# Allow a driver-only baseline. Require consecutive quiet samples.
gpu=${1:-1}
case "$gpu" in 0|1) ;; *) exit 1;; esac
for _ in 1 2 3; do
  nvidia-smi -i "$gpu" --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits |
    awk -F, 'NR==1 && $1+0<100 && $2+0==0 {idle=1} END{exit !idle}' || exit 2
  sleep 1
done
export CUDA_VISIBLE_DEVICES="$gpu"
nohup nice -n 15 timeout -k 15s 45m python server.py </dev/null >server.log 2>&1 &
