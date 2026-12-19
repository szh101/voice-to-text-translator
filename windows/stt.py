"""Speech-to-text backends. Input: mono float32 numpy array at 16 kHz."""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_RATE = 16000


class SenseVoiceSTT:
    """SenseVoice via sherpa-onnx. Runs on CPU (no GPU contention with the game),
    non-autoregressive so a 5 s clip takes ~0.1-0.3 s, strong at zh/en code-switching."""

    def __init__(self, cfg):
        import sherpa_onnx
        d = os.path.join(HERE, cfg.get("sensevoice_dir", "models/sensevoice"))
        model = os.path.join(d, cfg.get("sensevoice_model", "model.onnx"))
        tokens = os.path.join(d, "tokens.txt")
        if not (os.path.isfile(model) and os.path.isfile(tokens)):
            raise RuntimeError("没有找到 SenseVoice 模型，请先运行: python setup_models.py")
        self.rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=model, tokens=tokens,
            num_threads=int(cfg.get("stt_threads", 4)),
            language=cfg.get("language", "zh"),
            use_itn=True)

    def transcribe(self, audio):
        s = self.rec.create_stream()
        s.accept_waveform(SAMPLE_RATE, audio)
        self.rec.decode_stream(s)
        return s.result.text.strip()


class WhisperSTT:
    """faster-whisper. device=cuda is the most accurate/fast combo but shares the GPU
    with the game (~2-3 GB VRAM for large-v3); device=cpu is slow for large models."""

    def __init__(self, cfg):
        device = cfg.get("whisper_device", "cpu")
        if device == "cuda":
            _add_nvidia_dll_dirs()
        from faster_whisper import WhisperModel
        self.model = WhisperModel(
            cfg.get("whisper_model", "large-v3-turbo"), device=device,
            compute_type=cfg.get("whisper_compute_type", "float16" if device == "cuda" else "int8"),
            cpu_threads=int(cfg.get("stt_threads", 4)))
        lang = cfg.get("language", "zh")
        self.lang = None if lang == "auto" else lang
        self.prompt = cfg.get("whisper_prompt") or (
            "以下是游戏语音，中英文夹杂。打野 gank 一下中路，ADC 没闪现，我大招 CD 还有十秒，"
            "组队打副本，缺奶妈和 tank，这个 boss 的 AOE 要躲。")

    def transcribe(self, audio):
        segs, _ = self.model.transcribe(
            audio, language=self.lang, initial_prompt=self.prompt,
            beam_size=5, condition_on_previous_text=False, without_timestamps=True)
        return "".join(s.text for s in segs).strip()


class ApiSTT:
    """Cloud speech recognition through any OpenAI-compatible /audio/transcriptions
    endpoint (OpenAI, Groq, SiliconFlow, ...). Nothing runs locally; needs an API key."""

    def __init__(self, cfg):
        import httpx
        self.base = cfg.get("api_base", "https://api.groq.com/openai/v1").rstrip("/")
        self.model = cfg.get("api_model", "whisper-large-v3")
        key = cfg.get("api_key") or os.environ.get(cfg.get("api_key_env", "STT_API_KEY"), "")
        if not key:
            raise RuntimeError("云端识别需要 API key：在 config.json 填 api_key，或设置环境变量 STT_API_KEY")
        lang = cfg.get("language", "zh")
        self.lang = None if lang == "auto" else lang
        self.prompt = cfg.get("whisper_prompt") or "游戏语音，中英文夹杂。打野 gank 中路，ADC 没闪现，大招 CD，副本缺奶妈和 tank，boss 的 AOE。"
        self.http = httpx.Client(timeout=20, headers={"Authorization": "Bearer " + key})

    def transcribe(self, audio):
        import io
        import wave
        import numpy as np
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        data = {"model": self.model, "response_format": "json", "prompt": self.prompt}
        if self.lang:
            data["language"] = self.lang
        r = self.http.post(self.base + "/audio/transcriptions", data=data,
                           files={"file": ("speech.wav", buf.getvalue(), "audio/wav")})
        if r.status_code != 200:
            raise RuntimeError("云端识别失败 %s: %s" % (r.status_code, r.text[:200]))
        return (r.json().get("text") or "").strip()


def _add_nvidia_dll_dirs():
    """Let ctranslate2 find cuBLAS/cuDNN installed via pip (nvidia-*-cu12 wheels)."""
    for sp in sys.path:
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except OSError:
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def create(cfg):
    backend = cfg.get("stt_backend", "sensevoice")
    if backend == "whisper":
        return WhisperSTT(cfg)
    if backend == "api":
        return ApiSTT(cfg)
    return SenseVoiceSTT(cfg)
