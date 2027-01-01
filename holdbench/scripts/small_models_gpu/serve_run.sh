#!/bin/bash
# usage: serve_run.sh smoke|full MODEL OUT -- <vllm args>
set -u
MODE=$1; MODEL=$2; OUT=$3; shift 4
. ~/vllm-env/bin/activate
vllm serve "$MODEL" --dtype bfloat16 --port 8000 --gpu-memory-utilization 0.90 --enable-auto-tool-choice "$@" > ~/logs/vllm-$(basename $MODEL).log 2>&1 &
VP=$!
if curl -s localhost:8000/v1/models >/dev/null; then echo "port 8000 already in use"; kill $VP; exit 1; fi
for i in $(seq 1 120); do kill -0 $VP 2>/dev/null || break; curl -s localhost:8000/v1/models >/dev/null && break; sleep 5; done
{ kill -0 $VP 2>/dev/null && curl -s localhost:8000/v1/models >/dev/null; } || { echo "$MODEL server failed"; kill $VP; exit 1; }
cd ~/holdbench; H=.venv/bin/python
if [ "$MODE" = smoke ]; then
  for s in HB-DEV-008 HB-DEV-002; do $H -m holdbench.cli run --scenario $s --condition CT,C4 --agent local:$MODEL --temperature 0.7 --seeds 1 --out runs-small-smoke --resume; done
else
  for c in C0 CT CTR+ C4; do $H -m holdbench.cli run --split test4 --condition "$c" --agent local:$MODEL --temperature 0.7 --seeds 2 --out "$OUT.parts/$c" --resume > ~/logs/$OUT.$c.log 2>&1 & PIDS="${PIDS:-} $!"; done; wait $PIDS
fi
kill $VP; for i in $(seq 1 30); do kill -0 $VP 2>/dev/null || break; sleep 2; done; kill -9 $VP 2>/dev/null; pkill -9 -f "vllm serve"; pkill -9 -f EngineCore; for i in $(seq 1 60); do [ $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) -lt 500 ] && break; sleep 5; done
