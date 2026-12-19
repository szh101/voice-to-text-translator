"""Offline check: python test_wav.py a.wav b.wav ...  (16 kHz mono wav) -> transcript + translation."""
import sys
import time
import wave

import numpy as np

import app as vct

cfg = vct.load_config()
for a in sys.argv[1:]:
    if a.startswith("--backend="):
        cfg["stt_backend"] = a.split("=", 1)[1]
wavs = [a for a in sys.argv[1:] if not a.startswith("--")]
a = vct.App.__new__(vct.App)
a.cfg = cfg
t0 = time.time()
a.stt = vct.stt.create(cfg)
print("stt load %.1fs" % (time.time() - t0))
a.tr = vct.Translator(cfg["claude_path"] or None, cfg["claude_model"], cfg["extra_prompt"])
a.tr.warmup()
for p in wavs:
    with wave.open(p) as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1, "need 16k mono"
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768
    print("---", p, "%.1fs audio" % (len(audio) / 16000))
    a.process(audio, output=False)
a.tr.close()
