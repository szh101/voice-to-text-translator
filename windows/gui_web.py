"""Window UI for Voice Chat Translator: a web page (ui/index.html) in a native WebView2 window.

The page is passed to the window as a string, so no local web server is started.
gui.py is the older customtkinter window, kept as a fallback.
"""
import ctypes
import json
import os
import queue
import re
import socket
import sys
import threading
import traceback

import pyperclip
import webview

import app as vct

hotkeys = vct.hotkeys
games = vct.games

TITLE = "Voice Chat Translator"
ICON = os.path.join(vct.HERE, "icon.ico")
PAGE = os.path.join(vct.HERE, "ui", "index.html")
MICS = {"local": "本机", "network": "网络"}
MODELS = {"haiku": "快速", "sonnet": "均衡", "opus": "最强"}
LINE = re.compile(r"^\[(\d\d:\d\d:\d\d)\] (.*)$", re.S)


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent; just picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def save_config(changes):
    cfg = vct.load_config()
    cfg.update(changes)
    with open(vct.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


def options(d):
    return [{"key": k, "label": v} for k, v in d.items()]


def log_entry(line):
    m = LINE.match(line)
    time, text = m.groups() if m else ("", line)
    if text.startswith("翻译:"):
        kind, text = "out", text[3:].strip()
    elif text.startswith("识别:"):
        kind, text = "heard", text[3:].strip()
    elif "⚠" in text or text.startswith("出错"):
        kind = "warn"
    else:
        kind = "info"
    took = ""
    if kind in ("out", "heard"):
        m = re.search(r"\s+\((\d+\.\d+s)\)$", text)
        if m:
            took, text = m.group(1), text[:m.start()]
    return {"time": time, "kind": kind, "text": text, "took": took}


class Api:
    """Methods the page calls. State lives in underscore attributes so pywebview does not expose it."""

    def __init__(self):
        self._app = None
        self._busy = ""       # "" or the status text of the transition in progress
        self._capturing = False
        self._logs = queue.Queue()
        vct.LOG_SINK = self._logs.put
        cfg = vct.load_config()
        self._hotkey = cfg["hotkey"]
        try:
            hotkeys.parse(self._hotkey)
        except ValueError:
            self._hotkey = "right alt"
        self._ip = local_ip()

    def init(self):
        cfg = vct.load_config()
        return {
            "ip": self._ip,
            "port": cfg["network_port"],
            "mic": cfg["mic_source"] if cfg["mic_source"] in MICS else "local",
            "mics": options(MICS),
            "game": cfg["game"] if cfg["game"] in games.PROFILES else "general",
            "games": [{"key": k, "label": v[0]} for k, v in games.PROFILES.items()],
            "model": cfg["claude_model"] if cfg["claude_model"] in MODELS else "sonnet",
            "models": options(MODELS),
            "hotkey": hotkeys.pretty(self._hotkey),
            "autostart": "--start" in sys.argv,
        }

    def copy_ip(self):
        pyperclip.copy(self._ip)

    def capture_hotkey(self):
        if self._capturing or self._app or self._busy:
            return
        self._capturing = True

        def work():
            combo = hotkeys.capture(timeout=8, cancel=lambda: not self._capturing)
            if combo:
                self._hotkey = combo
                save_config({"hotkey": combo})
            self._capturing = False

        threading.Thread(target=work, daemon=True).start()

    def toggle(self, port, mic, game, model):
        if self._busy or self._capturing:
            return
        if self._app:
            self._stop()
        else:
            self._start(port, mic, game, model)

    def _start(self, port, mic, game, model):
        try:
            port = int(port)
            assert 1024 <= port <= 65535
        except (TypeError, ValueError, AssertionError):
            self._logs.put("⚠ 端口必须是 1024-65535 之间的数字")
            return
        cfg = save_config({
            "network_port": port,
            "mic_source": mic if mic in MICS else "local",
            "hotkey": self._hotkey,
            "game": game if game in games.PROFILES else "general",
            "claude_model": model if model in MODELS else "sonnet",
        })
        self._busy = "正在启动"

        def work():
            try:
                a = vct.App(cfg)
                a.bind_hotkeys()
                self._app = a
                vct.log("就绪。在聊天框里按 [%s] 开始说话，再按一次结束。" % hotkeys.pretty(cfg["hotkey"]))
            except Exception as e:
                vct.log("⚠ 启动失败:", e)
            finally:
                self._busy = ""

        threading.Thread(target=work, daemon=True).start()

    def _stop(self):
        a, self._app = self._app, None
        self._busy = "正在停止"

        def work():
            try:
                a.close()
                vct.log("已停止")
            except Exception as e:
                vct.log("⚠ 停止时出错:", e)
            finally:
                self._busy = ""

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        logs = []
        while True:
            try:
                logs.append(log_entry(self._logs.get_nowait()))
            except queue.Empty:
                break
        a = self._app
        if self._busy:
            tone, status = "amber", self._busy
        elif a is None:
            tone, status = "grey", "已停止"
        elif a.mic.recording:
            tone, status = "red", "正在聆听"
        elif a.cfg["mic_source"] == "network" and not a.mic.connected:
            tone, status = "amber", "等待麦克风连接"
        else:
            tone, status = "green", "已就绪"
        return {"status": status, "tone": tone, "running": a is not None, "busy": bool(self._busy),
                "capturing": self._capturing, "hotkey": hotkeys.pretty(self._hotkey), "logs": logs}

    def _close(self):
        self._capturing = False
        if self._app:
            try:
                self._app.close()
            except Exception:
                pass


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
    colour = ctypes.c_int(0x00100C0B)  # caption colour, 0x00BBGGRR: matches the page background
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(colour), ctypes.sizeof(colour))
    if os.path.isfile(ICON):
        u.LoadImageW.restype = ctypes.c_void_p
        for which, size in ((0, 16), (1, 32)):  # ICON_SMALL, ICON_BIG
            h = u.LoadImageW(None, ICON, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u.SendMessageW(hwnd, 0x80, which, ctypes.c_void_p(h))  # WM_SETICON


def main():
    try:  # own taskbar identity (and icon) instead of the generic Python one
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VoiceChatTranslator")
    except Exception:
        pass
    api = Api()
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    window = webview.create_window(TITLE, html=html, js_api=api, width=460, height=820, resizable=False,
                                   background_color="#0b0c10", text_select=True)
    window.events.shown += dress_window
    window.events.closing += api._close
    webview.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # started with pythonw (no console): leave a trace on disk
        with open(os.path.join(vct.HERE, "gui_error.log"), "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        raise
