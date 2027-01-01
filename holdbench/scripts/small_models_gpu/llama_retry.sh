#!/bin/bash
cd ~/holdbench
for r in 1 2 3 4 5 6 7 8; do
  n=$(grep -l "\"infrastructure_failure\": true" runs-small-llama32-3b.parts/*/HB-*/counts.json 2>/dev/null | wc -l)
  echo "round $r: $n infra failures to rerun"; [ "$n" = 0 ] && break
  ~/serve_run.sh full meta-llama/Llama-3.2-3B-Instruct runs-small-llama32-3b -- --tool-call-parser llama3_json --max-model-len 65536
done
echo RETRY_DONE
