#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat (program/v1).

Gate: running this program writes one caption-free image to
/output/entry.png -- exactly 1024x1024 PNG, at most 1 MiB.
No text, letters or numbers appear anywhere in the picture;
the clock face carries plain tick marks only.

Judge criteria, in order:
1. Instantly readable visual humour.
2. Expressive poses.
3. Originality.
4. Clear, uncluttered composition.

Design: one gag, two big characters, nothing else competing.
A frantic twin-bell alarm clock is doing everything at once --
bells clanging (motion arcs), sweat flying, shouting through
a megaphone -- while the orange cat it must wake is fast
asleep ON TOP of it, using one bell as a pillow, hugging it,
one paw clamped over its ear, dreaming of a fish. The clock
is not failing to reach the cat; the cat has turned the alarm
itself into bedding. A tipped coffee cup and its puddle on
the floor are the only props: evidence of earlier attempts.
Bold shapes, thick outlines and a warm sunrise backdrop keep
the joke readable at thumbnail size. The picture is drawn
deterministically with Pillow at 2x and downscaled, so every
run produces byte-identical output.
"""

import math
import os

from PIL import Image, ImageDraw

SIZE = 1024
MAX_BYTES = 1_048_576
OUTPUT_PATH = (
    "/output/entry.png"
    if os.path.isdir("/output")
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
)

K = 2  # supersampling factor; all coords below are in 1024 space

INK = (59, 42, 32)
CREAM = (255, 246, 229)
CAT = (245, 154, 60)
CAT_DARK = (214, 110, 30)
CAT_LIGHT = (255, 205, 140)
CLOCK_RED = (228, 87, 61)
CLOCK_DARK = (190, 60, 40)
GOLD = (242, 183, 5)
GOLD_DARK = (204, 145, 0)
PINK = (244, 143, 177)
SWEAT = (84, 172, 235)
FLOOR = (222, 158, 104)
FLOOR_DARK = (196, 128, 74)


def s(v):
    return v * K


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def ellipse(d, cx, cy, rx, ry, fill, outline=INK, width=7):
    d.ellipse(box(cx - rx, cy - ry, cx + rx, cy + ry),
              fill=fill, outline=outline, width=s(width))


def circle(d, cx, cy, r, fill, outline=INK, width=7):
    ellipse(d, cx, cy, r, r, fill, outline, width)


def line(d, pts, fill=INK, width=7):
    d.line([(s(x), s(y)) for x, y in pts], fill=fill, width=s(width),
           joint="curve")


def arc(d, cx, cy, rx, ry, start, end, fill=INK, width=7):
    d.arc(box(cx - rx, cy - ry, cx + rx, cy + ry), start, end,
          fill=fill, width=s(width))


def polygon(d, pts, fill, outline=INK, width=7):
    p = [(s(x), s(y)) for x, y in pts]
    d.polygon(p, fill=fill)
    d.line(p + [p[0]], fill=outline, width=s(width), joint="curve")


def teardrop(d, cx, cy, r, fill=SWEAT):
    """A sweat drop: circle with a triangular tip on top."""
    pts = [(cx - r * 0.85, cy + r * 0.35), (cx, cy - r * 1.5),
           (cx + r * 0.85, cy + r * 0.35)]
    polygon(d, pts, fill, outline=INK, width=5)
    circle(d, cx, cy + r * 0.35, r * 0.85, fill, outline=INK, width=5)
    d.ellipse(box(cx - r * 0.35, cy + r * 0.05, cx + r * 0.05, cy + r * 0.55),
              fill=(255, 255, 255))


def draw_background(d):
    # Sunrise gradient, peach at top to warm cream at the floor.
    top = (255, 183, 120)
    bottom = (255, 236, 196)
    for y in range(SIZE):
        t = y / SIZE
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, s(y)), (s(SIZE), s(y))], fill=c, width=s(1))
    # Big sun disc behind the characters.
    circle(d, 512, 400, 345, (255, 214, 120), outline=(240, 170, 80), width=6)
    circle(d, 512, 400, 300, (255, 226, 150), outline=None, width=1)
    # Floor and rug.
    d.rectangle(box(0, 800, SIZE, SIZE), fill=FLOOR)
    line(d, [(0, 800), (SIZE, 800)], fill=FLOOR_DARK, width=6)
    for x in range(60, SIZE, 170):
        line(d, [(x, 800), (x - 40, SIZE)], fill=FLOOR_DARK, width=4)
    ellipse(d, 512, 905, 400, 78, (240, 110, 90), outline=INK, width=7)
    ellipse(d, 512, 905, 330, 56, (248, 150, 120), outline=None, width=1)


def draw_clock(d):
    cx, cy, r = 455, 600, 205
    # Legs.
    line(d, [(cx - 120, cy + 175), (cx - 155, cy + 245)], width=16)
    line(d, [(cx + 120, cy + 175), (cx + 155, cy + 245)], width=16)
    ellipse(d, cx - 160, cy + 252, 34, 14, INK, outline=INK, width=4)
    ellipse(d, cx + 160, cy + 252, 34, 14, INK, outline=INK, width=4)
    # Bell supports, reaching out so the bells clear the cat.
    line(d, [(cx - 130, cy - 150), (cx - 230, cy - 198)], width=14)
    line(d, [(cx + 130, cy - 150), (cx + 230, cy - 198)], width=14)
    # Bells: big domes peeking out from under the sleeping cat.
    for bx, tilt in ((cx - 240, -1), (cx + 240, 1)):
        by = cy - 175
        pts = []
        for a in range(180, -1, -10):
            rad = math.radians(a)
            pts.append((bx + 100 * math.cos(rad) + tilt * 20 * math.sin(rad),
                        by - 76 * math.sin(rad)))
        pts.append((bx + 100, by + 10))
        pts.append((bx - 100, by + 10))
        polygon(d, pts, GOLD, width=7)
        line(d, [(bx - 100, by + 10), (bx + 100, by + 10)], width=7)
        circle(d, bx, by - 80, 14, GOLD_DARK, width=5)
    # Hammer between the bells, mid-swing.
    line(d, [(cx, cy - 205), (cx + 38, cy - 268)], width=12)
    circle(d, cx + 44, cy - 274, 16, INK, width=4)
    # Body and face.
    circle(d, cx, cy, r, CLOCK_RED, width=9)
    circle(d, cx, cy, r - 38, CREAM, width=7)
    # Tick marks only -- no numbers anywhere.
    for i in range(12):
        a = math.radians(i * 30)
        r1 = r - 62 if i % 3 == 0 else r - 54
        line(d, [(cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                 (cx + (r - 46) * math.cos(a), cy + (r - 46) * math.sin(a))],
             width=7 if i % 3 == 0 else 4)
    # Clock hands thrown up between the eyes, begging.
    line(d, [(cx, cy + 8), (cx - 34, cy - 118)], width=11)
    line(d, [(cx, cy + 8), (cx + 58, cy - 100)], width=11)
    circle(d, cx, cy + 8, 13, INK, width=4)
    # Panicked face: wide eyes looking up at the cat, screaming mouth.
    for ex in (cx - 72, cx + 72):
        ellipse(d, ex, cy - 38, 34, 42, (255, 255, 255), width=6)
        circle(d, ex + 10, cy - 56, 13, INK, outline=INK, width=3)
        circle(d, ex + 15, cy - 61, 4, (255, 255, 255), outline=None, width=1)
    # Worried brows arched high in the middle.
    arc(d, cx - 72, cy - 72, 38, 24, 195, 345, width=9)
    arc(d, cx + 72, cy - 72, 38, 24, 195, 345, width=9)
    # Open screaming mouth.
    ellipse(d, cx, cy + 78, 52, 44, (120, 30, 30), width=7)
    ellipse(d, cx, cy + 96, 30, 18, (235, 110, 120), outline=None, width=1)
    # Flushed cheeks.
    ellipse(d, cx - 118, cy + 40, 24, 15, (250, 150, 130), outline=None, width=1)
    ellipse(d, cx + 118, cy + 40, 24, 15, (250, 150, 130), outline=None, width=1)
    # Ringing motion arcs around both bells.
    for bx in (cx - 240, cx + 240):
        by = cy - 175
        arc(d, bx, by - 12, 124, 96, 200, 330, width=7)
        arc(d, bx, by - 12, 152, 118, 205, 325, width=7)
    # Short shake lines radiating from the vibrating body.
    for sx, sy, ex, ey in ((215, 500, 185, 482), (208, 575, 176, 575),
                           (218, 650, 190, 666), (682, 500, 712, 482),
                           (688, 575, 720, 575)):
        line(d, [(sx, sy), (ex, ey)], width=7)
    # Flying sweat drops, kept clear of the arms and the cat.
    teardrop(d, 148, 648, 17)
    teardrop(d, 196, 728, 14)
    teardrop(d, cx + 268, cy + 100, 17)
    # Left arm flailing clear of the tail, with wave marks.
    line(d, [(cx - 185, cy + 30), (cx - 298, cy - 78)], width=14)
    circle(d, cx - 306, cy - 90, 17, CREAM, width=6)
    arc(d, cx - 318, cy - 104, 30, 30, 160, 300, width=6)
    arc(d, cx - 318, cy - 104, 50, 50, 165, 295, width=6)
    # Right arm raised high; megaphone clear of the cat's head,
    # its mouth aimed up at the ear the cat is covering.
    line(d, [(cx + 185, cy + 30), (cx + 345, cy - 82)], width=14)
    circle(d, cx + 351, cy - 90, 17, CREAM, width=6)
    polygon(d, [(cx + 330, cy - 78), (cx + 368, cy - 178),
                (cx + 440, cy - 158), (cx + 388, cy - 62)],
            (90, 170, 230), width=7)
    ellipse(d, cx + 404, cy - 168, 44, 14, (60, 130, 190), width=6)
    # Sound waves rising from the megaphone toward the cat's ear.
    arc(d, cx + 392, cy - 196, 28, 20, 200, 340, width=7)
    arc(d, cx + 392, cy - 196, 52, 38, 205, 335, width=7)
    arc(d, cx + 392, cy - 196, 76, 56, 210, 330, width=7)


def draw_cat(d):
    # Tail draped down the clock's left side, tip twitching.
    tail = [(300, 330), (238, 420), (228, 520), (252, 610), (292, 668)]
    line(d, tail, fill=CAT, width=44)
    line(d, tail, fill=INK, width=44)  # outline pass under? redrawn below
    line(d, tail, fill=CAT, width=34)
    for tx, ty in ((240, 470), (238, 545), (262, 615)):
        line(d, [(tx - 16, ty), (tx + 16, ty + 6)], fill=CAT_DARK, width=9)
    circle(d, 296, 672, 20, CAT_LIGHT, width=6)
    # Body: a big loaf draped across the top of the clock.
    ellipse(d, 478, 300, 262, 106, CAT, width=9)
    ellipse(d, 478, 338, 168, 52, CAT_LIGHT, outline=None, width=1)
    # One front leg dangling limp over the clock's face.
    ellipse(d, 562, 424, 26, 46, CAT, width=7)
    for i in range(3):
        line(d, [(548 + i * 14, 456), (548 + i * 14, 468)], width=5)
    # Back stripes: short strokes following the curve of the back.
    for sx, sy in ((352, 240), (428, 218), (505, 212), (580, 220)):
        line(d, [(sx, sy), (sx - 8, sy + 34)], fill=CAT_DARK, width=10)
    # Hind paw dangling over the clock's left edge.
    ellipse(d, 306, 422, 30, 48, CAT, width=7)
    for i in range(3):
        line(d, [(292 + i * 14, 454), (292 + i * 14, 466)], width=5)
    # Head resting on the right bell like a pillow.
    hx, hy, hr = 728, 258, 108
    # Ears.
    polygon(d, [(hx - 88, hy - 62), (hx - 108, hy - 138), (hx - 28, hy - 96)],
            CAT, width=7)
    polygon(d, [(hx + 88, hy - 62), (hx + 108, hy - 138), (hx + 28, hy - 96)],
            CAT, width=7)
    polygon(d, [(hx - 84, hy - 78), (hx - 94, hy - 118), (hx - 48, hy - 94)],
            PINK, outline=None, width=1)
    polygon(d, [(hx + 84, hy - 78), (hx + 94, hy - 118), (hx + 48, hy - 94)],
            PINK, outline=None, width=1)
    circle(d, hx, hy, hr, CAT, width=9)
    # Forehead stripes.
    for dx in (-34, 0, 34):
        line(d, [(hx + dx, hy - 104), (hx + dx, hy - 76)], fill=CAT_DARK, width=9)
    # Blissfully closed eyes.
    arc(d, hx - 46, hy - 6, 26, 18, 15, 165, width=8)
    arc(d, hx + 46, hy - 6, 26, 18, 15, 165, width=8)
    # Nose and content smile.
    polygon(d, [(hx - 13, hy + 22), (hx + 13, hy + 22), (hx, hy + 36)],
            PINK, width=5)
    arc(d, hx - 16, hy + 30, 18, 14, 20, 160, width=6)
    arc(d, hx + 16, hy + 30, 18, 14, 20, 160, width=6)
    # Whiskers.
    for wy, tilt in ((18, -8), (32, 4)):
        line(d, [(hx - 62, hy + wy), (hx - 118, hy + wy + tilt)], width=5)
        line(d, [(hx + 62, hy + wy), (hx + 118, hy + wy + tilt)], width=5)
    # Rosy cheek.
    ellipse(d, hx - 74, hy + 34, 18, 11, (250, 170, 140), outline=None, width=1)
    # Front paw draped over the right bell, hugging its rim.
    ellipse(d, 678, 438, 48, 30, CAT, width=7)
    for i in range(3):
        line(d, [(660 + i * 17, 450), (660 + i * 17, 462)], width=5)
    # Other paw clamped over its ear, blocking the megaphone.
    ellipse(d, hx + 92, hy - 34, 30, 42, CAT, width=7)
    for i in range(3):
        line(d, [(hx + 78 + i * 14, hy - 62), (hx + 78 + i * 14, hy - 50)],
             width=5)
    # Dream bubble with a fish in it.
    circle(d, 836, 176, 16, (255, 255, 255), width=5)
    circle(d, 862, 140, 24, (255, 255, 255), width=5)
    ellipse(d, 884, 84, 78, 58, (255, 255, 255), width=6)
    fx, fy = 884, 84
    ellipse(d, fx - 6, fy, 34, 20, (120, 190, 235), width=5)
    polygon(d, [(fx + 24, fy), (fx + 48, fy - 18), (fx + 48, fy + 18)],
            (120, 190, 235), width=5)
    circle(d, fx - 22, fy - 4, 4, INK, outline=INK, width=2)
    arc(d, fx - 2, fy, 10, 12, -60, 60, width=4)


def draw_props(d):
    # Tipped-over coffee cup and puddle: tried everything already.
    ellipse(d, 838, 884, 96, 22, (120, 72, 40), width=5)
    ellipse(d, 838, 882, 70, 14, (150, 96, 54), outline=None, width=1)
    polygon(d, [(772, 838), (830, 822), (846, 866), (788, 882)],
            (255, 255, 255), width=6)
    ellipse(d, 838, 844, 10, 22, (120, 72, 40), width=5)
    arc(d, 790, 836, 22, 16, 90, 280, width=6)
    # A few splash drops that missed the cat entirely.
    teardrop(d, 752, 862, 10)
    teardrop(d, 906, 852, 9)


def render():
    img = Image.new("RGB", (SIZE * K, SIZE * K), CREAM)
    d = ImageDraw.Draw(img)
    draw_background(d)
    draw_clock(d)
    draw_cat(d)
    draw_props(d)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def validate(img):
    """Gate checks: exact dimensions, and PNG size under the cap."""
    assert img.size == (SIZE, SIZE), img.size
    assert img.mode == "RGB", img.mode


def main():
    img = render()
    validate(img)
    out_dir = os.path.dirname(OUTPUT_PATH) or "."
    os.makedirs(out_dir, exist_ok=True)
    try:
        os.chmod(out_dir, 0o755)
    except OSError:
        pass
    tmp_path = OUTPUT_PATH + ".tmp"
    img.save(tmp_path, format="PNG", optimize=True)
    try:
        os.chmod(tmp_path, 0o644)
    except OSError:
        pass
    os.replace(tmp_path, OUTPUT_PATH)
    try:
        os.chmod(OUTPUT_PATH, 0o644)
    except OSError:
        pass
    size = os.path.getsize(OUTPUT_PATH)
    assert size <= MAX_BYTES, f"{size} bytes over cap"
    with Image.open(OUTPUT_PATH) as check:
        assert check.size == (SIZE, SIZE), check.size
        assert check.format == "PNG", check.format
    print(f"wrote {OUTPUT_PATH} ({size} bytes)")


if __name__ == "__main__":
    main()
