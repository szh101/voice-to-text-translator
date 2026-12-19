"""Voice Chat Translator: hotkey -> speak Chinese -> English text pasted into game chat.

  python app.py            normal mode (global hotkey)
  python app.py --test     record 5 s from the mic once, print transcript + translation
  python app.py --devices  list microphones
"""
import collections
import json
import os
import queue
import sys
import threading
import time
import winsound

import numpy as np
import sounddevice as sd

import games
import hotkeys
import stt
from translator import Translator

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
SR = stt.SAMPLE_RATE

DEFAULTS = {
    "hotkey": "right alt",               # press to start, press again to stop
    "cancel_hotkey": "",            # optional: discard the current recording
    "output_mode": "paste",         # paste | type | clipboard
    "auto_enter": False,            # press Enter after pasting (sends the message)
    "restore_clipboard": True,
    "beep": True,
    "max_seconds": 30,
    "min_peak": 0.02,               # recordings quieter than this are treated as silence
    "mic_source": "local",          # local | network (audio streamed from another machine)
    "network_port": 48555,
    "mic_device": None,            # None = system default; index or name from --devices
    "keep_mic_open": True,          # no start-up lag, first syllable is never cut off
    "stt_backend": "sensevoice",    # sensevoice (local, CPU only) | api (cloud) | whisper (local)
    "api_base": "https://api.groq.com/openai/v1",   # any OpenAI-compatible endpoint
    "api_model": "whisper-large-v3",
    "api_key": "",                  # or set the STT_API_KEY environment variable
    "language": "zh",               # zh | auto | en
    "stt_threads": 4,
    "sensevoice_model": "model.onnx",
    "whisper_model": "large-v3-turbo",
    "whisper_device": "cpu",        # cpu | cuda
    "claude_path": "",              # empty = auto-detect
    "claude_model": "sonnet",   # haiku (fastest) | sonnet (balanced) | opus (best)
    "game": "general",              # general | wow | ffxiv | lol (see games.py)
    "extra_prompt": "",             # e.g. "I play League of Legends, main jungle."
}


def load_config():
    cfg = dict(DEFAULTS)
    if os.path.isfile(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    else:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, ensure_ascii=False, indent=2)
    return cfg


LOG_SINK = None  # the GUI sets this to receive log lines


def log(*a):
    line = time.strftime("[%H:%M:%S] ") + " ".join(str(x) for x in a)
    try:  # also keep a file so problems can be diagnosed after the fact
        with open(os.path.join(HERE, "app.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    if LOG_SINK:
        LOG_SINK(line)
    else:
        print(line, flush=True)


class Mic:
    """Microphone capture with a short pre-roll so the first syllable isn't lost."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.recording = False
        self.chunks = []
        self.preroll = collections.deque(maxlen=int(0.3 * SR / 512) + 1)
        self.lock = threading.Lock()
        self.stream = None
        if cfg["keep_mic_open"]:
            self._open()

    def _open(self):
        if self.stream is None:
            self.stream = sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=512,
                                         device=self.cfg["mic_device"], callback=self._cb)
            self.stream.start()

    def _close(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def close(self):
        self._close()

    def _cb(self, indata, frames, t, status):
        block = indata[:, 0].copy()
        with self.lock:
            if self.recording:
                self.chunks.append(block)
            else:
                self.preroll.append(block)

    def start(self):
        self._open()
        with self.lock:
            self.chunks = list(self.preroll)
            self.preroll.clear()
            self.recording = True

    def stop(self):
        with self.lock:
            self.recording = False
            chunks, self.chunks = self.chunks, []
        if not self.cfg["keep_mic_open"]:
            self._close()
        return np.concatenate(chunks) if chunks else np.zeros(0, dtype="float32")


class NetMic(Mic):
    """Microphone audio streamed from another machine (e.g. a Mac running Moonlight)
    as raw 16 kHz mono s16le PCM over TCP. See README for the sender command."""

    def __init__(self, cfg):
        import socket
        self.cfg = cfg
        self.recording = False
        self.chunks = []
        self.preroll = collections.deque(maxlen=int(0.3 * SR / 512) + 1)
        self.lock = threading.Lock()
        self.connected = False
        self.conn = None
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.bind(("0.0.0.0", int(cfg["network_port"])))
        self.srv.listen(1)
        threading.Thread(target=self._serve, daemon=True).start()
        log("网络麦克风: 等待连接，端口 %s" % cfg["network_port"])

    def _serve(self):
        while True:
            try:
                conn, addr = self.srv.accept()
            except OSError:
                return  # server socket closed
            self.conn = conn
            log("网络麦克风已连接:", addr[0])
            self.connected = True
            rest = b""
            try:
                while True:
                    data = conn.recv(4096)
                    if not data:
                        break
                    data = rest + data
                    n = len(data) & ~1
                    rest = data[n:]
                    pcm = np.frombuffer(data[:n], dtype="<i2").astype("float32").reshape(-1, 1) / 32768
                    for i in range(0, len(pcm), 512):  # same block size as the local mic (pre-roll length)
                        self._cb(pcm[i:i + 512], 0, None, None)
            except OSError:
                pass
            finally:
                conn.close()
                self.connected = False
                log("网络麦克风已断开")

    def _open(self):
        if not self.connected:
            log("⚠ 网络麦克风还没连接，这次录不到声音")

    def _close(self):
        pass

    def close(self):
        for s in (self.conn, self.srv):
            try:
                if s:
                    s.close()
            except OSError:
                pass

    def stop(self):
        time.sleep(0.3)  # let audio still in transit arrive
        return super().stop()


def beep(freq, ms=90):
    threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        log("加载语音识别模型 (%s)..." % cfg["stt_backend"])
        t0 = time.time()
        self.stt = stt.create(cfg)
        if cfg["stt_backend"] != "api":
            self.stt.transcribe(np.zeros(SR, dtype="float32"))  # warm up
        log("语音识别就绪 %.1fs" % (time.time() - t0))

        log("启动 Claude Code 翻译进程 (%s, %s)..." % (cfg["claude_model"], games.PROFILES.get(cfg["game"], games.PROFILES["general"])[0]))
        t0 = time.time()
        self.tr = Translator(cfg["claude_path"] or None, cfg["claude_model"], games.prompt_for(cfg))
        self.tr.warmup()
        log("翻译就绪 %.1fs" % (time.time() - t0))

        try:
            self.mic = NetMic(cfg) if cfg["mic_source"] == "network" else Mic(cfg)
        except Exception:
            self.tr.close()
            raise
        self.running = True
        self.poller = None
        self.jobs = queue.Queue()
        self.started_at = 0.0
        self.state_lock = threading.Lock()
        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._watchdog, daemon=True).start()

    # ---- hotkey handlers (run on the keyboard hook thread: keep them tiny) ----
    def toggle(self):
        with self.state_lock:
            if not self.mic.recording:
                self.mic.start()
                self.started_at = time.time()
                if self.cfg["beep"]:
                    beep(1000)
                log("● 录音中... 再按一次结束")
            else:
                audio = self.mic.stop()
                if self.cfg["beep"]:
                    beep(600)
                self.jobs.put(audio)

    def cancel(self):
        with self.state_lock:
            if self.mic.recording:
                self.mic.stop()
                if self.cfg["beep"]:
                    beep(300, 150)
                log("已取消")

    def bind_hotkeys(self):
        self.poller = hotkeys.Poller()
        self.poller.add(self.cfg["hotkey"], self.toggle)
        if self.cfg["cancel_hotkey"]:
            self.poller.add(self.cfg["cancel_hotkey"], self.cancel)
        self.poller.start()

    def close(self):
        self.running = False
        if self.poller:
            self.poller.stop()
        with self.state_lock:
            self.mic.recording = False
        self.mic.close()
        self.tr.close()

    def _watchdog(self):
        while self.running:
            time.sleep(0.5)
            if self.mic.recording and time.time() - self.started_at > self.cfg["max_seconds"]:
                log("超过最长录音时间，自动结束")
                self.toggle()

    # ---- pipeline ----
    def _worker(self):
        while self.running:
            try:
                audio = self.jobs.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.process(audio)
            except Exception as e:
                log("出错:", e)
                if self.cfg["beep"]:
                    beep(300, 300)

    def process(self, audio, output=True):
        if len(audio) < 0.4 * SR:
            log("录音太短，忽略")
            return ""
        peak = float(np.abs(audio).max())
        log("录到 %.1f 秒, 峰值音量 %.3f%s" % (len(audio) / SR, peak, "  ⚠ 音量很小" if peak < 0.02 else ""))
        try:  # keep the last clip for troubleshooting
            import wave
            with wave.open(os.path.join(HERE, "last_recording.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        except OSError:
            pass
        if peak < self.cfg["min_peak"]:
            log("没听到说话声，忽略（麦克风太小声或选错了输入设备）")
            return ""
        t0 = time.time()
        text = self.stt.transcribe(audio)
        t1 = time.time()
        log("识别: %s  (%.2fs)" % (text, t1 - t0))
        if not any(ch.isalnum() for ch in text):
            return ""  # nothing but punctuation: the model heard no words
        en = self.tr.translate(text)
        log("翻译: %s  (%.2fs)" % (en, time.time() - t1))
        if en and output:
            self.emit(en)
        return en

    def emit(self, text):
        import keyboard
        import pyperclip
        # don't paste while the hotkey (e.g. alt) is still physically held
        keys = hotkeys.parse(self.cfg["hotkey"])
        for _ in range(100):
            if not any(hotkeys.is_down([k]) for k in keys):
                break
            time.sleep(0.01)
        mode = self.cfg["output_mode"]
        if mode == "type":
            keyboard.write(text, delay=0.005)
        else:
            old = None
            if mode == "paste" and self.cfg["restore_clipboard"]:
                try:
                    old = pyperclip.paste()
                except Exception:
                    pass
            pyperclip.copy(text)
            if mode == "clipboard":
                return  # user presses Ctrl+V themselves
            time.sleep(0.05)
            keyboard.send("ctrl+v")
            if old is not None:
                threading.Timer(0.8, lambda: pyperclip.copy(old)).start()
        if self.cfg["auto_enter"]:
            time.sleep(0.08)
            keyboard.send("enter")


def main():
    if "--devices" in sys.argv:
        print(sd.query_devices())
        return
    cfg = load_config()
    app = App(cfg)

    if "--test" in sys.argv:
        if cfg["mic_source"] == "network":
            log("等待网络麦克风连接...")
            while not app.mic.connected:
                time.sleep(0.2)
        log("请说话，录 5 秒...")
        app.started_at = time.time()
        app.mic.start()
        time.sleep(5)
        app.process(app.mic.stop(), output=False)
        app.tr.close()
        return

    app.bind_hotkeys()
    log("就绪。在聊天框里按 [%s] 开始说话，再按一次结束。Ctrl+C 退出。" % cfg["hotkey"])
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        app.close()


if __name__ == "__main__":
    main()
