#!/usr/bin/env bash
# One GPU job at a time. usage: run_gpu.sh asr <model> [lookahead] | llm <name> <gguf>
cd "$(dirname "$0")"; export PYTHONIOENCODING=utf-8
if [ "$1" = asr ]; then until [ -f "models/$2/model.safetensors" ] && [ -f out/.env_ok ] && [ -f out/clips/manifest.json ]; do sleep 3; done; else until [ -f "$3" ]; do sleep 3; done; fi
plugged() { [ "$(powershell -NoProfile -c "(Get-CimInstance Win32_Battery).BatteryStatus")" != 1 ]; }
until plugged; do sleep 15; done          # on battery the GPU is held to a quarter of its power
until mkdir out/.gpu 2>/dev/null; do sleep 2; done; trap 'rmdir out/.gpu' EXIT
while tasklist | grep -qi llama-server; do sleep 2; done
if [ "$1" = asr ]; then .venv/Scripts/python -B asr.py "${@:2}" 2>&1 | grep -viE 'warn|deprecat' | tail -8; [ -n "$CLIPS" ] || python -B score.py "$2"
else
  tools/llama/llama-server.exe -m "$3" -dev Vulkan1 -ngl "${NGL:-99}" -c 2048 -np 1 --host 127.0.0.1 --port 8091 > "out/$2.log" 2>&1 & S=$!
  for i in $(seq 90); do curl -sf http://127.0.0.1:8091/health >/dev/null && break; sleep 1; done
  python -B llm_moves.py "$2" http://127.0.0.1:8091/v1; kill $S
fi
