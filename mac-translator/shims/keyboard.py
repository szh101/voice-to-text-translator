"""macOS stand-in for the `keyboard` package: the two calls the app uses to put text into the game.

Sending keystrokes needs a permission the user gives to the launcher app (see Launcher.swift)."""
import time

import _quartz
import hotkeys

_FLAGS = {"ctrl": 0x40000, "shift": 0x20000, "alt": 0x80000, "cmd": 0x100000}


def _require_permission():
    """Without the permission macOS drops posted keys silently. Raising here stops the app before it
    restores the old clipboard, so the translation is still there to paste by hand."""
    if not _quartz.can_post():
        raise RuntimeError("还没有允许本程序替你按键，译文已放在剪贴板里，按 ⌘V 粘贴。"
                           "要自动粘贴：系统设置 › 隐私与安全性 › System & App Protection Override 里打开 Voice Chat Translator")


def send(combo):
    """send('ctrl+v') pastes, so Ctrl becomes Command here; send('enter') presses Return."""
    flags, code = 0, None
    for part in combo.lower().split("+"):
        name = hotkeys.ALIASES.get(part.strip(), part.strip())
        if name == "ctrl":
            name = "cmd"  # the app's shortcuts are written for Windows
        if name in _FLAGS:
            flags |= _FLAGS[name]
        else:
            code = hotkeys.VK[name]
    if code is None:
        return
    _require_permission()
    _quartz.post_key(code, True, flags)
    time.sleep(0.02)  # games read the keyboard once per frame
    _quartz.post_key(code, False, flags)


def write(text, delay=0):
    _require_permission()
    for ch in text:
        _quartz.post_key(0, True, text=ch)
        _quartz.post_key(0, False, text=ch)
        if delay:
            time.sleep(delay)
