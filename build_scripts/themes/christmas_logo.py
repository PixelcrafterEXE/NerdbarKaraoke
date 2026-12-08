"""Christmas variant of the splash logo: pixel-art Santa hat + snow-capped lettering."""
# Usage: python build_scripts/themes/christmas_logo.py pikaraoke/static/images/logo.png pikaraoke/static/themes/christmas/images/logo.png
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

SRC, OUT = sys.argv[1], sys.argv[2]
B = 6  # pixel-art block size used by the logo

logo = Image.open(SRC).convert("RGBA")
a = np.array(logo).astype(int)
r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]

# ------------------------------------------------------------ snow caps on text
text = (g > 200) & (b > 200) & (r < 120) & (al > 200)
text[:, :700] = False
random.seed(3)
snow = Image.new("RGBA", logo.size, (0, 0, 0, 0))
sd = ImageDraw.Draw(snow)
W = logo.width
for x0 in range(700, W, B):
    col = text[:, x0 : x0 + B].any(axis=1)
    ys = np.nonzero(col)[0]
    if not len(ys):
        continue
    top = ys.min()
    # only cap columns whose top is an upper edge (not deep inside a glyph bowl)
    h = 1 + (1 if random.random() < 0.45 else 0)
    y0 = top - h * B
    sd.rectangle((x0, y0, x0 + B - 1, top - 1), fill=(250, 252, 255, 255))
    sd.rectangle((x0, top - B, x0 + B - 1, top - 1), fill=(214, 230, 246, 255))  # shaded underside
    sd.rectangle((x0, y0, x0 + B - 1, y0 + 1), fill=(255, 255, 255, 255))

# ------------------------------------------------------------ pixel santa hat
# Drawn on the logo's block grid (1 unit = B pixels), then upscaled with NEAREST.
RED, SHADE, FUR, FURSH, OUTLINE = (214, 38, 52), (150, 20, 38), (250, 250, 248), (205, 212, 224), (36, 30, 66)
GRID = [
    # Tip flops back (to the left); brim sits on the crown. '.' = empty
    "......PP.........",
    ".....PPPP........",
    ".....PPPPrrr.....",
    "......PPrrrrrr...",
    "........rrrrrRr..",
    "........rrrrrRRr.",
    ".......rrrrrrRRr.",
    "......rrrrrrrrRRr",
    ".....rrrrrrrrrRRr",
    "...FFFFFFFFFFFFFFF",
    "..FFFfFFFFfFFFFfFF",
    "...ffffffffffffff.",
]
cols = {"r": RED, "R": SHADE, "F": FUR, "f": FURSH, "P": FUR}
gw = max(len(row) for row in GRID)
gh = len(GRID)
hat_small = Image.new("RGBA", (gw + 2, gh + 2), (0, 0, 0, 0))
px = hat_small.load()
for y, row in enumerate(GRID):
    for x, c in enumerate(row):
        if c in cols:
            px[x + 1, y + 1] = cols[c] + (255,)
# 1-block dark outline like the rest of the logo's sprite
outline = Image.new("RGBA", hat_small.size, (0, 0, 0, 0))
op = outline.load()
for y in range(hat_small.height):
    for x in range(hat_small.width):
        if px[x, y][3]:
            continue
        if any(
            0 <= x + dx < hat_small.width and 0 <= y + dy < hat_small.height and px[x + dx, y + dy][3]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        ):
            op[x, y] = OUTLINE + (255,)
outline.alpha_composite(hat_small)
hat = outline.resize((outline.width * B, outline.height * B), Image.NEAREST)

# Brim (row 9..11 of the grid) should sit on the crown (green top ~ y=207, x 296-346)
brim_row = 9 + 1
hx = 268 - B
hy = 222 - brim_row * B - B
canvas = Image.new("RGBA", logo.size, (0, 0, 0, 0))
canvas.alpha_composite(logo)
canvas.alpha_composite(snow)
canvas.alpha_composite(hat, (hx, hy))
canvas.save(OUT, optimize=True)
print("ok", hat.size, (hx, hy))
