"""MicSender for Windows: streams this PC's microphone to Voice Chat Translator on another PC.

Protocol (see the repository README): connect over TCP and send raw 16 kHz mono s16le PCM.
The receiver never replies. Run `pythonw sender.py`; add --autoconnect to connect on launch.
"""
import ctypes
import json
import os
import queue
import select
import socket
import sys
import threading
import time
import traceback

import numpy as np
import sounddevice as sd

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
LOG_PATH = os.path.join(HERE, "sender.log")
PAGE = os.path.join(HERE, "ui", "index.html")
ICON = os.path.join(HERE, "icon.ico")
TITLE = "MicSender"
SR = 16000
BLOCK = 160            # 10 ms
QUEUE_BLOCKS = 50      # at most 0.5 s waits for the network; newer audio is dropped beyond that
RETRY_SECONDS = 2
DEFAULTS = {"host": "", "port": 48555, "device": ""}

_log_lock = threading.Lock()


def log(*a):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), " ".join(str(x) for x in a))
    with _log_lock:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(changes):
    cfg = load_config()
    cfg.update(changes)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


def input_devices():
    """Names of the input devices of the default host API (the one that resamples to 16 kHz for us)."""
    try:
        api = sd.default.hostapi
        return [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0 and d["hostapi"] == api]
    except Exception as e:
        log("device list failed:", e)
        return []


def explain(e):
    if isinstance(e, socket.timeout):
        return "连接超时：对方没有响应"
    if isinstance(e, ConnectionRefusedError):
        return "对方拒绝连接：接收端没启动或端口不对"
    if isinstance(e, socket.gaierror):
        return "找不到这个地址"
    if isinstance(e, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
        return "对方断开了连接"
    if isinstance(e, sd.PortAudioError):
        return "打不开麦克风"
    return str(e) or type(e).__name__


class Sender:
    """Owns the microphone stream and the connection. All methods are safe to call from any thread."""

    def __init__(self):
        self.active = False      # the user wants to be connected
        self.connected = False
        self.detail = ""         # why we are not connected, when we should be
        self.level = 0.0         # recent peak, 0..1
        self.sent_seconds = 0.0
        self._q = queue.Queue(maxsize=QUEUE_BLOCKS)
        self._thread = None
        self._dropped = 0

    def start(self, host, port, device=""):
        if self.active:
            return
        self.active, self.detail, self.sent_seconds = True, "", 0.0
        self._thread = threading.Thread(target=self._run, args=(host, port, device), daemon=True)
        self._thread.start()

    def stop(self):
        self.active = False
        t = self._thread
        if t:
            t.join(timeout=3)
        self.connected, self.level, self.detail = False, 0.0, ""

    def _on_audio(self, indata, frames, when, status):
        self.level = max(float(np.abs(indata).max()) / 32768.0, self.level * 0.82)
        if not self.connected:
            return
        try:
            self._q.put_nowait(bytes(indata))
        except queue.Full:   # network is stalled: drop new audio so delay cannot build up
            self._dropped += 1

    def _run(self, host, port, device):
        log("start -> %s:%s device=%s" % (host, port, device or "default"))
        try:
            stream = sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=BLOCK,
                                    device=device or None, callback=self._on_audio)
            stream.start()
        except Exception as e:
            log("microphone failed:", e)
            self.detail, self.active = explain(e), False
            return
        try:
            while self.active:
                try:
                    self._session(host, port)
                except Exception as e:
                    self.detail = explain(e)
                    log("connection:", self.detail, "(%r)" % e)
                self.connected = False
                deadline = time.time() + RETRY_SECONDS
                while self.active and time.time() < deadline:
                    time.sleep(0.05)
        finally:
            stream.stop()
            stream.close()
            self.connected = False
            log("stopped, sent %.1fs, dropped %d blocks" % (self.sent_seconds, self._dropped))

    def _session(self, host, port):
        with socket.create_connection((host, port), timeout=3) as s:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(2)
            while not self._q.empty():
                self._q.get_nowait()
            self.connected, self.detail = True, ""
            log("connected")
            while self.active:
                try:
                    data = self._q.get(timeout=0.2)
                except queue.Empty:
                    data = b""
                if select.select([s], [], [], 0)[0] and s.recv(64) == b"":   # the receiver never talks: readable means closed
                    raise ConnectionResetError()
                if data:
                    s.sendall(data)
                    self.sent_seconds += len(data) / 2 / SR


class Api:
    """Methods the page calls. State lives in underscore attributes so pywebview does not expose it."""

    def __init__(self):
        self._sender = Sender()
        self._busy = False

    def init(self):
        cfg = load_config()
        devices = input_devices()
        return {"host": cfg["host"], "port": cfg["port"], "devices": devices,
                "device": cfg["device"] if cfg["device"] in devices else "",
                "autoconnect": "--autoconnect" in sys.argv}

    def toggle(self, host, port, device):
        s = self._sender
        if self._busy:
            return
        if s.active:
            self._busy = True
            threading.Thread(target=self._stop, daemon=True).start()
            return
        host = (host or "").strip()
        try:
            port = int(port)
            assert 1 <= port <= 65535
        except (TypeError, ValueError, AssertionError):
            s.detail = "端口必须是 1-65535 之间的数字"
            return
        if not host:
            s.detail = "请先填写接收端的 IP 地址"
            return
        save_config({"host": host, "port": port, "device": device or ""})
        s.start(host, port, device or "")

    def _stop(self):
        try:
            self._sender.stop()
        finally:
            self._busy = False

    def poll(self):
        s = self._sender
        if s.connected:
            tone, status = "green", "已连接"
        elif s.active:
            tone, status = "amber", "正在连接"
        else:
            tone, status = "grey", "未连接"
        return {"status": status, "tone": tone, "active": s.active, "connected": s.connected,
                "detail": s.detail, "level": round(s.level, 3) if s.active else 0}

    def _close(self):
        self._sender.stop()


def dress_window():
    """Dark title bar and our own icon: pywebview offers neither on Windows."""
    u = ctypes.windll.user32
    u.FindWindowW.restype = ctypes.c_void_p
    hwnd = u.FindWindowW(None, TITLE)
    if not hwnd:
        return
    hwnd = ctypes.c_void_p(hwnd)
    dark = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))  # immersive dark mode
    if os.path.isfile(ICON):
        u.LoadImageW.restype = ctypes.c_void_p
        for which, size in ((0, 16), (1, 32)):  # ICON_SMALL, ICON_BIG
            h = u.LoadImageW(None, ICON, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u.SendMessageW(hwnd, 0x80, which, ctypes.c_void_p(h))  # WM_SETICON


def main():
    import webview
    try:  # own taskbar identity (and icon) instead of the generic Python one
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VoiceChatTranslator.MicSender")
    except Exception:
        pass
    open(LOG_PATH, "w").close()   # start each run with an empty log
    api = Api()
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    window = webview.create_window(TITLE, html=html, js_api=api, width=400, height=500, resizable=False,
                                   background_color="#0b0c10", text_select=True)
    window.events.shown += dress_window
    window.events.closing += api._close
    webview.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # started with pythonw (no console): leave a trace on disk
        with open(os.path.join(HERE, "sender_error.log"), "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        raise
