"""Downloads the voice, turn-taking and photo-check models (about 150 MB), pinned to the exact versions we tested.

  python deploy/get_models.py spikes/models"""
import sys

from huggingface_hub import snapshot_download

MODELS = [
    ("tiny-tts", "sulabhkatiyar/indic-tiny-tts-hindi", "0ec944736087f6815201c3efc6403e58b24ae091", ["onnx/*", "indic_tiny_tts/*", "config.json", "LICENSE*", "README.md"]),
    ("smart-turn", "pipecat-ai/smart-turn-v3", "f766f81d3cfdf7737ac64aad813d91bbfd56bf93", ["smart-turn-v3.2-cpu.onnx", "LICENSE*", "README.md"]),
    ("photo-frontier", "Thermostatic/community-forensics-frontier-detector-2026-08", "16db135220b318d811b207db576d90368980b595", ["community_forensics_frontier_fp16.onnx", "README.md"]),
]
to = sys.argv[1] if len(sys.argv) > 1 else "spikes/models"
for name, repo, version, files in MODELS:
    snapshot_download(repo, revision=version, local_dir=f"{to}/{name}", allow_patterns=files)
    print("ready:", f"{to}/{name}")
