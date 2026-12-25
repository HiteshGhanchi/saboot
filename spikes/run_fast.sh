#!/usr/bin/env bash
# usage: run_fast.sh <maya|srota>   All clips, then the haan / nahi replies, through llama.cpp. Takes its turn on the GPU.
cd "$(dirname "$0")"; export PYTHONIOENCODING=utf-8
until mkdir out/.gpu 2>/dev/null; do sleep 2; done; trap 'kill $S 2>/dev/null; rmdir out/.gpu' EXIT
tools/llama/llama-server.exe -m "models/llm/$1-f16.gguf" --mmproj "models/llm/mmproj-$1.gguf" -dev Vulkan1 -ngl 99 -c 2048 -np 1 --host 127.0.0.1 --port 8092 > "out/$1-fast.log" 2>&1 & S=$!
for i in $(seq 60); do curl -sf http://127.0.0.1:8092/health >/dev/null && break; sleep 1; done
for t in "" clips_confirm clips_fresh; do python -B fast_asr.py "$1" http://127.0.0.1:8092/v1 $t || { tail -5 "out/$1-fast.log"; exit 1; }; done
nvidia-smi --query-gpu=memory.used --format=csv,noheader; python -B score.py "$1-fast" | grep -v LOST
