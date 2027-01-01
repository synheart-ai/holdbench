#!/bin/bash
S=~/serve_run.sh
$S full google/gemma-4-E2B-it runs-small-gemma4-e2b -- --tool-call-parser gemma4 --max-model-len 65536
$S full Qwen/Qwen3-1.7B runs-small-qwen3-1.7b -- --tool-call-parser hermes --reasoning-parser qwen3 --max-model-len 32768
$S full meta-llama/Llama-3.2-3B-Instruct runs-small-llama32-3b -- --tool-call-parser llama3_json --max-model-len 65536
$S full google/gemma-4-E4B-it runs-small-gemma4-e4b -- --tool-call-parser gemma4 --max-model-len 65536 --limit-mm-per-prompt "{\"image\":0,\"audio\":0,\"video\":0}" --max-num-batched-tokens 4096 --gpu-memory-utilization 0.97
echo CHAIN_DONE
