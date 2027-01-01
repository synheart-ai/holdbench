#!/bin/bash
~/serve_run.sh smoke google/gemma-4-E2B-it x -- --tool-call-parser gemma4 --max-model-len 65536
~/serve_run.sh smoke google/gemma-4-E4B-it x -- --tool-call-parser gemma4 --max-model-len 65536
~/serve_run.sh smoke Qwen/Qwen3-1.7B x -- --tool-call-parser hermes --reasoning-parser qwen3 --max-model-len 32768
~/serve_run.sh smoke meta-llama/Llama-3.2-1B-Instruct x -- --tool-call-parser llama3_json --max-model-len 65536
~/serve_run.sh smoke meta-llama/Llama-3.2-3B-Instruct x -- --tool-call-parser llama3_json --max-model-len 65536
~/serve_run.sh smoke google/gemma-3-1b-it x -- --tool-call-parser pythonic --chat-template ~/templates/tool_chat_template_gemma3_pythonic.jinja --max-model-len 32768
echo ALL_SMOKE_DONE
