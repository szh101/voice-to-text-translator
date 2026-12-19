"""Generates icon.ico (and icon.png preview): gradient rounded square, mic glyph, sound waves."""
import os

from PIL import Image, ImageDraw

S = 1024  # draw large, downsample for smooth edges
HERE = os.path.dirname(os.path.abspath(__file__))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# diagonal gradient background
top, bottom = (86, 120, 255), (140, 82, 255)
grad = Image.new("RGB", (S, S))
px = grad.load()
for y in range(S):
    for x in range(S):
        px[x, y] = lerp(top, bottom, (x + y) / (2 * S))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=230, fill=255)
icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
icon.paste(grad, (0, 0), mask)

d = ImageDraw.Draw(icon)
W = (255, 255, 255, 255)
cx = 512
# microphone capsule
d.rounded_rectangle([cx - 92, 230, cx + 92, 560], radius=92, fill=W)
# cradle arc + stem + base
d.arc([cx - 170, 300, cx + 170, 660], start=0, end=180, fill=W, width=44)
d.rounded_rectangle([cx - 22, 650, cx + 22, 760], radius=20, fill=W)
d.rounded_rectangle([cx - 120, 742, cx + 120, 786], radius=22, fill=W)
# round the arc ends
for ex in (cx - 170 + 22, cx + 170 - 22):
    d.ellipse([ex - 22, 480 - 22, ex + 22, 480 + 22], fill=W)
# sound waves left and right
soft = (255, 255, 255, 150)
for r, col in ((250, W), (330, soft)):
    d.arc([cx - r, 400 - r, cx + r, 400 + r], start=-32, end=32, fill=col, width=36)
    d.arc([cx - r, 400 - r, cx + r, 400 + r], start=148, end=212, fill=col, width=36)

icon.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "icon.png"))
icon.save(os.path.join(HERE, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon written")
