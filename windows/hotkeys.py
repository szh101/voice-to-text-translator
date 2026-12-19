"""Global hotkeys by polling key state (GetAsyncKeyState).

Works by virtual-key code, so it also sees keys injected without scan codes
(e.g. keyboards forwarded by Sunshine/Moonlight), which hook-based libraries
that match on scan codes miss. Also supports mouse side buttons.
"""
import ctypes
import threading
import time

_user32 = ctypes.windll.user32

VK = {
    "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
    "left ctrl": 0xA2, "right ctrl": 0xA3, "left shift": 0xA0, "right shift": 0xA1,
    "left alt": 0xA4, "right alt": 0xA5,
    "space": 0x20, "tab": 0x09, "enter": 0x0D, "esc": 0x1B, "backspace": 0x08,
    "caps lock": 0x14, "scroll lock": 0x91, "pause": 0x13, "insert": 0x2D, "delete": 0x2E,
    "home": 0x24, "end": 0x23, "page up": 0x21, "page down": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, "\\": 0xDC,
    ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF,
    "mouse3": 0x04, "middle": 0x04, "mouse4": 0x05, "mouse5": 0x06,
}
VK.update({"f%d" % i: 0x6F + i for i in range(1, 25)})
VK.update({chr(c): c - 32 for c in range(ord("a"), ord("z") + 1)})
VK.update({str(d): 0x30 + d for d in range(10)})
VK.update({"num %d" % d: 0x60 + d for d in range(10)})
ALIASES = {"control": "ctrl", "option": "alt", "right option": "right alt", "left option": "left alt",
           "escape": "esc", "return": "enter", "pgup": "page up", "pgdn": "page down",
           "capslock": "caps lock", "scrolllock": "scroll lock", "ralt": "right alt", "rctrl": "right ctrl"}


def parse(combo):
    """'ctrl+alt+v' -> [0x11, 0x12, 0x56]. Raises ValueError for unknown keys."""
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


def is_down(vks):
    return all(_user32.GetAsyncKeyState(vk) & 0x8000 for vk in vks)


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
         "alt": ("left alt", "right alt")}
_SIDED = {side for pair in _MODS.values() for side in pair}
_CAPTURE = [n for n in VK if n not in ("middle", "enter", "ctrl", "shift", "alt")]  # canonical names only


def _pressed():
    return {n for n in _CAPTURE if _user32.GetAsyncKeyState(VK[n]) & 0x8000}


def _combo(names):
    """Set of key names -> canonical hotkey string, e.g. {'left ctrl','left alt','v'} -> 'ctrl+alt+v'."""
    others = sorted(n for n in names if n not in _SIDED and n != "win")
    if not others and len(names) == 1:
        return next(iter(names))  # a lone modifier keeps its side: 'right alt'
    mods = [m for m, sides in _MODS.items() if names & set(sides)]
    if "win" in names:
        mods.append("win")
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


def pretty(combo):
    return " + ".join(p.strip().title() if len(p.strip()) > 1 else p.strip().upper() for p in combo.split("+"))
