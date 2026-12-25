#!/usr/bin/env bash
# usage: run_groq.sh <openai/gpt-oss-120b | qwen/qwen3.8-27b> [listener]   60 turns on a hosted open model. Reads GROQ_API_KEY from the Windows user settings; never prints it.
cd "$(dirname "$0")"; export PYTHONIOENCODING=utf-8 FEWSHOT=1 GAP=7 HEARD="$2"
export LLM_API_KEY="${GROQ_API_KEY:-$(powershell -NoProfile -c "[Environment]::GetEnvironmentVariable('GROQ_API_KEY','User')" | tr -d '\r\n')}"
[ -n "$LLM_API_KEY" ] || { echo "GROQ_API_KEY is not set"; exit 1; }
python -B llm_moves.py "$(basename "$1")${2:+-heard}" https://api.groq.com/openai/v1 "$1"
