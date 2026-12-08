"""Generate Christmas variants of the favicon and the dancing gif."""
# Usage: python build_scripts/themes/christmas_dancer_favicon.py pikaraoke/static/images pikaraoke/static/themes/christmas/images
import math
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = sys.argv[1]  # pikaraoke/static/images
OUT = sys.argv[2]  # pikaraoke/static/themes/christmas/images
DEBUG = sys.argv[3] if len(sys.argv) > 3 else None

SS = 4  # supersampling


def hat(width: int, tilt: float = 0.0, flop: int = 1) -> Image.Image:
    """Return an RGBA Santa hat. Its brim center sits at (w/2, h*0.78)."""
    w = int(width * 1.6)
    h = int(width * 1.25)
    W, H = w * SS, h * SS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bw = width * SS  # brim width
    cx = W / 2
    brim_y = H * 0.78
    brim_h = bw * 0.24
    # Cone: bezier-ish polygon from brim up to a tip that flops to one side
    tip = (cx + flop * bw * 0.62, H * 0.30)
    left = (cx - bw * 0.46, brim_y)
    right = (cx + bw * 0.46, brim_y)
    top = (cx + flop * bw * 0.05, H * 0.06)
    pts = []
    for t in np.linspace(0, 1, 30):  # left edge up to top
        x = (1 - t) ** 2 * left[0] + 2 * (1 - t) * t * (cx - bw * 0.42) + t**2 * top[0]
        y = (1 - t) ** 2 * left[1] + 2 * (1 - t) * t * (H * 0.18) + t**2 * top[1]
        pts.append((x, y))
    for t in np.linspace(0, 1, 20):  # over the top down to the floppy tip
        x = (1 - t) ** 2 * top[0] + 2 * (1 - t) * t * (cx + flop * bw * 0.55) + t**2 * tip[0]
        y = (1 - t) ** 2 * top[1] + 2 * (1 - t) * t * (H * 0.02) + t**2 * tip[1]
        pts.append((x, y))
    for t in np.linspace(0, 1, 20):  # back down to the right brim
        x = (1 - t) ** 2 * tip[0] + 2 * (1 - t) * t * (cx + flop * bw * 0.25) + t**2 * right[0]
        y = (1 - t) ** 2 * tip[1] + 2 * (1 - t) * t * (H * 0.30) + t**2 * right[1]
        pts.append((x, y))
    if flop < 0:
        pts = [(2 * cx - x, y) for x, y in pts]  # mirror is handled by flop already
    d.polygon(pts, fill=(200, 28, 45, 255))
    # Shading on one side of the cone
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.polygon(pts, fill=(110, 10, 25, 255))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse(
        (cx - bw * 0.1 * (1 if flop > 0 else -9), H * 0.1, cx + bw * 0.9, brim_y + bw), fill=150
    )
    im = Image.composite(shade, im, Image.composite(mask, Image.new("L", (W, H), 0), shade.split()[3]))
    d = ImageDraw.Draw(im)
    # Fur brim
    d.rounded_rectangle(
        (cx - bw * 0.56, brim_y - brim_h / 2, cx + bw * 0.56, brim_y + brim_h / 2),
        radius=brim_h / 2,
        fill=(246, 246, 240, 255),
        outline=(200, 205, 210, 255),
        width=max(1, SS),
    )
    # Pompom
    pr = bw * 0.16
    d.ellipse((tip[0] - pr, tip[1] - pr, tip[0] + pr, tip[1] + pr), fill=(250, 250, 246, 255), outline=(200, 205, 210, 255), width=max(1, SS))
    im = im.resize((w, h), Image.LANCZOS)
    if tilt:
        im = im.rotate(tilt, resample=Image.BICUBIC, expand=False)
    return im


def paste_hat(frame: Image.Image, cx: float, brim_y: float, width: int, tilt: float, flop: int = 1):
    hm = hat(width, tilt, flop)
    x = int(round(cx - hm.width / 2))
    y = int(round(brim_y - hm.height * 0.78))
    frame.alpha_composite(hm, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))


# ------------------------------------------------------------------ dancer gif
src = Image.open(f"{SRC}/boswer.gif")
n = src.n_frames
durations = []
frames = []
for i in range(n):
    src.seek(i)
    durations.append(src.info.get("duration", 20))
    frames.append(src.convert("RGBA"))

# Head tracking: red hair pixels in the band just below each frame's top edge
centers = []
for f in frames:
    a = np.array(f).astype(int)
    alpha = a[..., 3] > 0
    top = np.nonzero(alpha.any(axis=1))[0].min()
    band = np.zeros_like(alpha)
    band[top : top + 38, :] = True
    red = (a[..., 0] > 120) & (a[..., 1] < 100) & (a[..., 2] < 90) & alpha & band
    ys, xs = np.nonzero(red)
    if len(xs) < 15:
        # fall back to topmost opaque pixels
        ys, xs = np.nonzero(alpha & band)
    centers.append((float(np.median(xs)), float(top), float(np.percentile(ys, 70))))

# Smooth over time (circular, since the gif loops)
def smooth(vals, k=2):
    out = []
    for i in range(len(vals)):
        win = [vals[(i + j) % len(vals)] for j in range(-k, k + 1)]
        out.append(sum(win) / len(win))
    return out

cxs = smooth([c[0] for c in centers])
tops = smooth([c[1] for c in centers])
brims = smooth([c[2] for c in centers])

# Snow particles that loop seamlessly over the animation length
random.seed(7)
flakes = [
    (random.uniform(0, 200), random.uniform(0, 176), random.uniform(0.8, 1.8), random.choice([1, 2]))
    for _ in range(26)
]

out_frames = []
for i, f in enumerate(frames):
    PAD = 30  # headroom so the hat never gets cropped
    canvas = Image.new("RGBA", (f.width, f.height + PAD), (0, 0, 0, 0))
    # Snow behind the character
    sd = ImageDraw.Draw(canvas)
    for fx, fy, r, laps in flakes:
        y = (fy + 206 * laps * i / n) % 206
        x = fx + 3 * math.sin(2 * math.pi * (i / n) * laps + fx)
        sd.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
    canvas.alpha_composite(f, (0, PAD))
    brim = (tops[i] * 0.45 + brims[i] * 0.55) + 4 + PAD
    tilt = max(-12, min(12, (cxs[i] - 100) * -0.18))
    paste_hat(canvas, cxs[i], brim, 46, tilt, flop=1)
    out_frames.append(canvas)

# GIF needs 1-bit transparency
def to_p(im: Image.Image) -> Image.Image:
    alpha = im.split()[3]
    rgb = im.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    mask = Image.eval(alpha, lambda a: 255 if a < 128 else 0)
    rgb.paste(255, mask=mask)
    return rgb

pframes = [to_p(f) for f in out_frames]
pframes[0].save(
    f"{OUT}/dancer.gif",
    save_all=True,
    append_images=pframes[1:],
    duration=durations,
    loop=0,
    transparency=255,
    disposal=2,
    optimize=False,
)

# ------------------------------------------------------------------- favicon
icon = Image.open(f"{SRC}/microphone.png").convert("RGBA").resize((108, 108), Image.LANCZOS)
fav = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
fav.alpha_composite(icon, (10, 20))
paste_hat(fav, 72, 38, 42, -14, flop=1)
fav.save(f"{OUT}/favicon.png")

if DEBUG:
    sheet = Image.new("RGBA", (200 * 8 + 128, 206 * 2), (50, 50, 50, 255))
    for k, i in enumerate(range(0, n, max(1, n // 16))):
        if k >= 16:
            break
        sheet.alpha_composite(out_frames[i], ((k % 8) * 200, (k // 8) * 206))
    sheet.alpha_composite(fav, (1600, 0))
    sheet.resize((sheet.width, sheet.height)).save(DEBUG)
print("ok", n)
