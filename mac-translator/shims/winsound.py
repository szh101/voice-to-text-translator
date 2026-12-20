"""macOS stand-in for winsound: Beep(frequency, milliseconds) through the default output."""
import numpy as np
import sounddevice as sd

_RATE = 44100


def Beep(freq, ms):
    try:
        n = int(_RATE * ms / 1000)
        t = np.arange(n) / _RATE
        tone = 0.15 * np.sin(2 * np.pi * freq * t)
        fade = min(n // 4, 200)
        if fade:
            ramp = np.linspace(0, 1, fade)
            tone[:fade] *= ramp
            tone[-fade:] *= ramp[::-1]
        sd.play(tone.astype("float32"), _RATE, blocking=True)
    except Exception:
        pass  # a beep must never break recording
