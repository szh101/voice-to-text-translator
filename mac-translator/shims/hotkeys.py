"""macOS stand-in for windows/hotkeys.py: same functions, same hotkey strings.

Global hotkeys by polling the physical key state, so no event tap is installed.
Key names from the Windows config keep working: "alt" is Option, "win" is Command.
"""
import threading
import time

import _quartz

MOUSE = 1000  # codes from here up are mouse buttons, below are macOS virtual key codes

VK = {
    "left ctrl": 59, "right ctrl": 62, "left shift": 56, "right shift": 60,
    "left alt": 58, "right alt": 61, "left cmd": 55, "right cmd": 54,
    "ctrl": (59, 62), "shift": (56, 60), "alt": (58, 61), "cmd": (55, 54),
    "space": 49, "tab": 48, "enter": 36, "esc": 53, "backspace": 51,
    "caps lock": 57, "insert": 114, "delete": 117,
    "home": 115, "end": 119, "page up": 116, "page down": 121,
    "left": 123, "up": 126, "right": 124, "down": 125,
    "`": 50, "-": 27, "=": 24, "[": 33, "]": 30, "\\": 42,
    ";": 41, "'": 39, ",": 43, ".": 47, "/": 44,
    "mouse3": MOUSE + 2, "middle": MOUSE + 2, "mouse4": MOUSE + 3, "mouse5": MOUSE + 4,
}
VK.update(zip("asdfhgzxcv", range(0, 10)))
VK.update({"b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "o": 31, "u": 32, "i": 34,
           "p": 35, "l": 37, "j": 38, "k": 40, "n": 45, "m": 46})
VK.update({"1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25, "7": 26, "8": 28, "0": 29})
VK.update({"f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100,
           "f9": 101, "f10": 109, "f11": 103, "f12": 111, "f13": 105, "f14": 107, "f15": 113,
           "f16": 106, "f17": 64, "f18": 79, "f19": 80, "f20": 90})
VK.update({"num %d" % d: c for d, c in enumerate((82, 83, 84, 85, 86, 87, 88, 89, 91, 92))})
ALIASES = {"control": "ctrl", "option": "alt", "right option": "right alt", "left option": "left alt",
           "command": "cmd", "win": "cmd", "right command": "right cmd", "left command": "left cmd",
           "escape": "esc", "return": "enter", "pgup": "page up", "pgdn": "page down",
           "capslock": "caps lock", "ralt": "right alt", "rctrl": "right ctrl"}


def parse(combo):
    """'ctrl+alt+v' -> [(59, 62), (58, 61), 9]. Raises ValueError for unknown keys."""
    vks = []
    for part in combo.lower().split("+"):
        name = " ".join(part.split())
        name = ALIASES.get(name, name)
        if name not in VK:
            raise ValueError("不认识的热键: %r（例: f9, right alt, ctrl+alt+v, mouse4）" % part.strip())
        vks.append(VK[name])
    if not vks:
        raise ValueError("热键不能为空")
    return vks


def _down(code):
    if isinstance(code, tuple):  # either side of a modifier
        return any(_down(c) for c in code)
    if code >= MOUSE:
        return _quartz.button_down(code - MOUSE)
    return _quartz.key_down(code)


def is_down(vks):
    return all(_down(vk) for vk in vks)


class Poller:
    def __init__(self, interval=0.008):
        self.interval = interval
        self.bindings = []  # [vks, callback, was_down]
        self.running = False

    def add(self, combo, callback):
        self.bindings.append([parse(combo), callback, True])  # True: ignore a key already held

    def start(self):
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self.running = False

    def _loop(self):
        while self.running:
            for b in self.bindings:
                down = is_down(b[0])
                if down and not b[2]:
                    threading.Thread(target=b[1], daemon=True).start()
                b[2] = down
            time.sleep(self.interval)


# ---- capturing a hotkey by pressing it -------------------------------------------------
_MODS = {"ctrl": ("left ctrl", "right ctrl"), "shift": ("left shift", "right shift"),
         "alt": ("left alt", "right alt"), "cmd": ("left cmd", "right cmd")}
_SIDED = {side for pair in _MODS.values() for side in pair}
_CAPTURE = [n for n in VK if n not in ("middle", "enter", "ctrl", "shift", "alt", "cmd")]  # canonical names only


def _pressed():
    return {n for n in _CAPTURE if _down(VK[n])}


def _combo(names):
    """Set of key names -> canonical hotkey string, e.g. {'left ctrl','left alt','v'} -> 'ctrl+alt+v'."""
    others = sorted(n for n in names if n not in _SIDED)
    if not others and len(names) == 1:
        return next(iter(names))  # a lone modifier keeps its side: 'right alt'
    mods = [m for m, sides in _MODS.items() if names & set(sides)]
    return "+".join(mods + others)


def capture(timeout=8.0, cancel=lambda: False):
    """Block until the user presses and releases a key or combination; returns e.g. 'ctrl+alt+v',
    or None on timeout / Esc / cancel()."""
    end = time.time() + timeout
    while _pressed() and time.time() < end:  # wait for a clean start
        time.sleep(0.01)
    seen = set()
    while time.time() < end and not cancel():
        now = _pressed()
        if "esc" in now:
            return None
        if now:
            seen |= now
        elif seen:
            return _combo(seen)
        time.sleep(0.01)
    return None


_MAC_NAMES = {"alt": "option", "cmd": "command"}


def pretty(combo):
    """'right alt' -> 'Right Option': shown with the names printed on a Mac keyboard."""
    def one(part):
        words = [_MAC_NAMES.get(w, w) for w in part.strip().split()]
        text = " ".join(words)
        return text.title() if len(text) > 1 else text.upper()
    return " + ".join(one(p) for p in combo.split("+"))
