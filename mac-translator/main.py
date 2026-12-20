"""Voice Chat Translator for macOS.

Runs the Windows app (../windows) unchanged: this file only supplies macOS stand-ins for its
Windows-only pieces (hotkeys, keystrokes, beeps: see shims/) and opens the same window page.
Settings, the log, the last recording and the speech model stay in this folder.

  main.py              the window
  main.py --start      the window, started straight away
  main.py --cli ...    the command-line app; arguments as for windows/app.py (--test, --devices)
"""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.path.join(os.path.dirname(HERE), "windows")
sys.path[:0] = [os.path.join(HERE, "shims"), WINDOWS]  # shims first: they replace hotkeys/keyboard/winsound

import _quartz  # noqa: E402
import app as vct  # noqa: E402
import stt  # noqa: E402

vct.HERE = stt.HERE = HERE
vct.CONFIG_PATH = os.path.join(HERE, "config.json")

TITLE = "Voice Chat Translator"


def _use_current_input_device():
    """PortAudio reads the device list once, when it is first used, so a window left open would keep
    recording from whatever was the default input back then (for example after AirPods connect).
    Re-read it every time the app is started, and say which microphone is used."""
    import sounddevice as sd
    original = vct.Mic.__init__

    def init(self, cfg):
        try:
            sd._terminate()
            sd._initialize()
            if cfg.get("mic_device") is None:
                vct.log("麦克风: %s" % sd.query_devices(kind="input")["name"])
        except Exception as e:
            vct.log("⚠ 读取输入设备失败:", e)
        original(self, cfg)

    vct.Mic.__init__ = init


_use_current_input_device()


def check_permissions():
    """Say in the log when keystrokes can't be sent. The launcher app has already asked for it."""
    if not _quartz.can_post(ask=True):
        vct.log("⚠ 还没有允许本程序替你按键，译文不会自动粘贴，只会放在剪贴板里（自己按 ⌘V）。"
                "要自动粘贴：系统设置 › 隐私与安全性 › System & App Protection Override"
                "（macOS 27.3 之前叫“辅助功能”）里打开 Voice Chat Translator，打开后马上生效")


def dress_app():
    """Show our own name and icon in the Dock and menu bar instead of Python's."""
    try:
        from AppKit import NSApplication, NSBundle, NSImage
        info = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
        if info is not None:
            info["CFBundleName"] = TITLE
        icon = NSImage.alloc().initWithContentsOfFile_(os.path.join(HERE, "build", "icon_1024.png"))
        if icon is not None:
            NSApplication.sharedApplication().setApplicationIconImage_(icon)
    except Exception:
        pass  # cosmetic only


def quit_with_launcher():
    """If the launcher app is killed, don't stay behind as a window (and an open microphone) nobody owns."""
    import threading
    import time
    parent = os.getppid()

    def watch():
        while os.getppid() == parent:
            time.sleep(1)
        os._exit(0)

    threading.Thread(target=watch, daemon=True).start()


def main():
    quit_with_launcher()
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        check_permissions()
        vct.main()
        return

    import webview
    import gui_web

    dress_app()
    api = gui_web.Api()
    check_permissions()
    with open(os.path.join(WINDOWS, "ui", "index.html"), encoding="utf-8") as f:  # the same page as on Windows
        html = f.read()
    window = webview.create_window(TITLE, html=html, js_api=api, width=460, height=820, resizable=False,
                                   background_color="#0b0c10", text_select=True)
    window.events.closing += api._close
    webview.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # started from the app bundle (no terminal): leave a trace on disk
        with open(os.path.join(HERE, "gui_error.log"), "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        raise
