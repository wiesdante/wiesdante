"""Turn a portrait into coloured ASCII art and save it as ascii_art.json.

Run this only when the picture changes (needs Pillow: pip install pillow):
    python tools/make_ascii.py avatar.png

The plain background is found by flood-filling from the image edges and left
blank; brighter pixels get denser, brighter characters (made for a dark card).
"""
import colorsys
import json
import sys
from collections import deque
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

COLS, ROWS = 60, 28
# sparse -> dense
RAMP = " .'`^,:;!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
BG_TOLERANCE = 28  # colour distance that still counts as background


def background_mask(img):
    w, h = img.size
    px = img.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h // 2], px[w - 1, h // 2]]
    bg = tuple(sum(c[i] for c in corners) / len(corners) for i in range(3))
    near = lambda p: sum((p[i] - bg[i]) ** 2 for i in range(3)) ** 0.5 < BG_TOLERANCE
    mask = [[False] * w for _ in range(h)]
    q = deque((x, y) for x in range(w) for y in (0,) )
    q.extend((x, y) for x in (0, w - 1) for y in range(h))
    while q:
        x, y = q.popleft()
        if not (0 <= x < w and 0 <= y < h) or mask[y][x] or not near(px[x, y]):
            continue
        mask[y][x] = True
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return mask


def main(src: str) -> None:
    img = Image.open(src).convert("RGB")
    w, h = img.size  # crop to head and shoulders
    img = img.crop((int(w * .11), int(h * .06), int(w * .89), int(h * .84)))
    img = img.filter(ImageFilter.UnsharpMask(radius=4, percent=180, threshold=2))
    # cells are about twice as tall as wide: sample a grid of COLS x ROWS*2
    small = img.resize((COLS * 4, ROWS * 8), Image.LANCZOS).filter(ImageFilter.SMOOTH)
    mask = background_mask(small)
    img = img.resize((COLS, ROWS), Image.LANCZOS)
    fg = [colorsys.rgb_to_hls(*(c / 255 for c in img.getpixel((x, y))))[1]
          for y in range(ROWS) for x in range(COLS)
          if sum(mask[y * 8 + dy][x * 4 + dx] for dy in range(8) for dx in range(4)) <= 16]
    fg.sort()
    lo, hi = fg[len(fg) // 20], fg[-len(fg) // 20]
    rows = []
    for y in range(ROWS):
        runs = []  # [text, colour]
        for x in range(COLS):
            cell = [mask[y * 8 + dy][x * 4 + dx] for dy in range(8) for dx in range(4)]
            if sum(cell) > len(cell) * 0.5:
                ch, col = " ", None
            else:
                r, g, b = (c / 255 for c in img.getpixel((x, y)))
                h, l, s = colorsys.rgb_to_hls(r, g, b)
                t = min(1.0, max(0.0, (l - lo) / (hi - lo)))  # 0 = darkest
                dark = t ** 1.1  # bright pixels -> dense, bright characters
                ch = RAMP[max(1, min(len(RAMP) - 1, int(dark * (len(RAMP) - 1))))]
                # keep the hue, lift it so it reads on a dark card
                rr, gg, bb = colorsys.hls_to_rgb(h, 0.28 + 0.6 * t, min(1.0, s * 1.2))
                q = lambda v: min(255, int(round(v * 255 / 16)) * 16)
                col = "#%02x%02x%02x" % (q(rr), q(gg), q(bb))
            if runs and runs[-1][1] == col:
                runs[-1][0] += ch
            else:
                runs.append([ch, col])
        rows.append(runs)
    out = Path(__file__).resolve().parent.parent / "ascii_art.json"
    out.write_text(json.dumps(rows), encoding="utf-8")
    for runs in rows:
        print("".join(t for t, _ in runs))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "avatar.png")
