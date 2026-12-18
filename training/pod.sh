#!/bin/bash
# on the rented machine: install, fetch the open data in the background, test the fast kernels. Needs /w/own (this repository) and /w/up (dev tasks, thumbnails of the test pictures)
set -x; cd /w; export HF_HUB_DISABLE_TELEMETRY=1
pip install --break-system-packages -q "transformers>=5.6" flash-linear-attention safetensors tokenizers requests pillow einops 2>&1 | grep -i "error" 
mkdir -p m/holo d; for f in config.json tokenizer.json model-00001-of-00001.safetensors README.md; do [ -f m/holo/$f ] || curl -s -L --retry 9 -o m/holo/$f https://huggingface.co/Hcompany/Holo-3.1-0.8B/resolve/main/$f; done
cd d; export PROCS=${PROCS:-8} THREADS=64
nohup python3 ../own/training/fetch.py gcua gcua 51014 3000 > gcua.log 2>&1 </dev/null &
nohup sh -c "python3 ../own/training/fetch.py windows win 45000 3000 > win.log 2>&1; python3 ../own/training/fetch.py ariadesk adesk 7000 3000 > adesk.log 2>&1" </dev/null >/dev/null 2>&1 &
nohup python3 ../own/training/fetch.py aria aria 100000 4000 > aria.log 2>&1 </dev/null &
sleep 1; echo started
