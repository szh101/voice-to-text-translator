"""Download the SenseVoice speech model (one-time, ~900 MB) into models/sensevoice in this folder.
Same model as windows/setup_models.py; pass --int8 for the 230 MB quantized one."""
import os
import sys

from huggingface_hub import hf_hub_download

REPO = "csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "sensevoice")

files = ["tokens.txt", "model.int8.onnx" if "--int8" in sys.argv else "model.onnx"]
os.makedirs(DEST, exist_ok=True)
for f in files:
    print("downloading", f, "...")
    p = hf_hub_download(repo_id=REPO, filename=f, local_dir=DEST)
    print("  ->", p, f"({os.path.getsize(p) / 1e6:.0f} MB)")
print("done")
