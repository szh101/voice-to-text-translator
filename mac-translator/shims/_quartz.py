"""The few CoreGraphics calls the shims need, through ctypes (no extra dependency).

Keystrokes are sent by the launcher app when there is one (see Launcher.swift): macOS gives the
permission to send keys to an app, and the app the user sees and approves is the launcher, not Python.
"""
import ctypes
import json
import os
import sys
import threading

_LAUNCHER = os.environ.get("VCT_LAUNCHER") == "1"
_MARK = "\x1eVCT "   # stdout lines starting with this are requests to the launcher
_lock = threading.Lock()


def _ask(request):
    """Send one request to the launcher and wait for its one-line answer ('' if it is gone)."""
    with _lock:
        try:
            sys.stdout.write(_MARK + json.dumps(request) + "\n")
            sys.stdout.flush()
            return sys.stdin.readline().strip()
        except (OSError, ValueError):
            return ""

_cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
_cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")

HID_STATE = 1   # kCGEventSourceStateHIDSystemState: the physical keyboard and mouse
HID_TAP = 0     # kCGHIDEventTap

_cg.CGEventSourceKeyState.restype = ctypes.c_bool
_cg.CGEventSourceKeyState.argtypes = [ctypes.c_int32, ctypes.c_uint16]
_cg.CGEventSourceButtonState.restype = ctypes.c_bool
_cg.CGEventSourceButtonState.argtypes = [ctypes.c_int32, ctypes.c_uint32]
_cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
_cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
_cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
_cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
_cg.CGEventKeyboardSetUnicodeString.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_uint16)]
_cf.CFRelease.argtypes = [ctypes.c_void_p]
for _name in ("CGPreflightPostEventAccess", "CGRequestPostEventAccess"):
    getattr(_cg, _name).restype = ctypes.c_bool


def key_down(code):
    return bool(_cg.CGEventSourceKeyState(HID_STATE, code))


def button_down(button):
    return bool(_cg.CGEventSourceButtonState(HID_STATE, button))


def post_key(code, down, flags=0, text=None):
    """Post one key event. With text, the event types that text instead of the key code."""
    if _LAUNCHER:
        _ask({"op": "key", "code": code, "down": bool(down), "flags": flags, "text": text})
        return
    ev = _cg.CGEventCreateKeyboardEvent(None, code, down)
    if not ev:
        return
    if text is not None:
        units = text.encode("utf-16-le")
        buf = (ctypes.c_uint16 * (len(units) // 2)).from_buffer_copy(units)
        _cg.CGEventKeyboardSetUnicodeString(ev, len(buf), buf)
    _cg.CGEventSetFlags(ev, flags)
    _cg.CGEventPost(HID_TAP, ev)
    _cf.CFRelease(ev)


def can_post(ask=False):
    """True when macOS lets this app send keystrokes. ask=True shows the system prompt
    (the launcher does its own asking when it starts)."""
    if _LAUNCHER:
        return _ask({"op": "canpost"}) == "1"
    return bool(_cg.CGRequestPostEventAccess() if ask else _cg.CGPreflightPostEventAccess())
