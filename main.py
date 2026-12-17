#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat (program/v1).

Gate: running this program writes one caption-free image to
/output/entry.png -- exactly 1024x1024 PNG, at most 1 MiB.

Round 2 repair: round 1 failed run_completes (exit 1) because
it imported PIL, which the competition's pinned python3.13
image does not provide. This version uses only the standard
library: it paints rows of pixels directly (each row a
bytearray of RGB triples), shapes are filled by walking
their scanlines, and the finished 1024x1024 picture is
wrapped into a PNG with struct and zlib. The scene: a cat
asleep hugging the alarm bell while the clock screams
through a megaphone -- the worst alarm clock in the world,
ignored completely. Only the output file is chmodded 0644
(guarded); /output itself is never touched.
"""

import math
import os
import struct
import zlib

SIZE = 1024

NIGHT = (24, 32, 62)
NIGHT_PALE = (40, 52, 90)
RUG = (56, 38, 62)
FACE = (255, 242, 214)
ALARM_RED = (230, 62, 54)
ALARM_DEEP = (168, 34, 32)
BRASS = (255, 198, 66)
BRASS_DARK = (198, 134, 18)
OUTLINE = (22, 17, 27)
GINGER = (246, 150, 30)
GINGER_PALE = (255, 229, 178)
NOSE = (244, 142, 162)
STEEL = (172, 180, 198)
STEEL_DARK = (98, 106, 130)
BUBBLE = (142, 207, 255)
WHITE = (255, 255, 255)


class Picture:
    """A 1024x1024 RGB picture stored as a list of row bytearrays."""

    def __init__(self, background):
        row = bytearray(bytes(background) * SIZE)
        self.rows = [bytearray(row) for _ in range(SIZE)]

    def put(self, x, y, colour):
        if 0 <= x < SIZE and 0 <= y < SIZE:
            start = x * 3
            self.rows[y][start:start + 3] = bytes(colour)

    def fill_span(self, y, left, right, colour):
        if y < 0 or y >= SIZE:
            return
        left = max(0, left)
        right = min(SIZE - 1, right)
        if right < left:
            return
        start = left * 3
        self.rows[y][start:(right + 1) * 3] = bytes(colour) * (right - left + 1)

    def box(self, left, top, right, bottom, colour):
        for y in range(top, bottom + 1):
            self.fill_span(y, left, right, colour)

    def oval(self, cx, cy, rx, ry, colour):
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            half = int(rx * math.sqrt(1.0 - t * t))
            self.fill_span(y, cx - half, cx + half, colour)

    def oval_ring(self, cx, cy, rx, ry, fill, edge, edge_width):
        self.oval(cx, cy, rx, ry, edge)
        self.oval(cx, cy, rx - edge_width, ry - edge_width, fill)

    def disc(self, cx, cy, radius, colour):
        self.oval(cx, cy, radius, radius, colour)

    def seg(self, x0, y0, x1, y1, width, colour):
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length * 2))
        radius = width // 2
        for i in range(steps + 1):
            x = round(x0 + (x1 - x0) * i / steps)
            y = round(y0 + (y1 - y0) * i / steps)
            self.disc(x, y, radius, colour)

    def path(self, points, width, colour):
        for i in range(len(points) - 1):
            self.seg(points[i][0], points[i][1],
                     points[i + 1][0], points[i + 1][1], width, colour)

    def poly(self, points, colour):
        ys = [p[1] for p in points]
        total = len(points)
        for y in range(min(ys), max(ys) + 1):
            crossings = []
            for i in range(total):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % total]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    crossings.append(round(x1 + (y - y1) * (x2 - x1) / (y2 - y1)))
            crossings.sort()
            for i in range(0, len(crossings) - 1, 2):
                self.fill_span(y, crossings[i], crossings[i + 1], colour)

    def poly_ring(self, points, fill, edge, edge_width):
        self.poly(points, fill)
        self.path(points + [points[0]], edge_width, edge)

    def curve(self, cx, cy, rx, ry, start_deg, end_deg, width, colour):
        previous = None
        for i in range(49):
            angle = math.radians(start_deg + (end_deg - start_deg) * i / 48)
            point = (round(cx + rx * math.cos(angle)),
                     round(cy + ry * math.sin(angle)))
            if previous is not None:
                self.seg(previous[0], previous[1], point[0], point[1], width, colour)
            previous = point

    def rounded_box(self, left, top, right, bottom, corner, colour):
        for y in range(top, bottom + 1):
            inset = 0
            if y < top + corner:
                dy = (top + corner - y) / corner
                inset = int(corner * (1.0 - math.sqrt(max(0.0, 1.0 - dy * dy))))
            elif y > bottom - corner:
                dy = (y - (bottom - corner)) / corner
                inset = int(corner * (1.0 - math.sqrt(max(0.0, 1.0 - dy * dy))))
            self.fill_span(y, left + inset, right - inset, colour)

    def rounded_ring(self, left, top, right, bottom, corner, fill, edge, edge_width):
        self.rounded_box(left, top, right, bottom, corner, edge)
        self.rounded_box(left + edge_width, top + edge_width,
                         right - edge_width, bottom - edge_width,
                         max(1, corner - edge_width), fill)

    def to_bytes(self):
        return b"".join(bytes(row) for row in self.rows)


def paint():
    pic = Picture(NIGHT)
    # room: wall, rug, soft glows
    pic.box(0, 0, 1023, 759, NIGHT)
    pic.box(0, 760, 1023, 1023, RUG)
    pic.oval(120, 90, 200, 150, NIGHT_PALE)
    pic.oval(920, 140, 160, 190, NIGHT_PALE)
    # crescent moon and sparkle stars
    pic.disc(880, 110, 52, FACE)
    pic.disc(902, 96, 44, NIGHT)
    for sx, sy in [(120, 120), (240, 70), (700, 80), (90, 260), (960, 300)]:
        pic.seg(sx - 14, sy, sx + 14, sy, 6, BRASS)
        pic.seg(sx, sy - 14, sx, sy + 14, 6, BRASS)

    # a pillow the clock stands on -- soft landing, still ignored
    pic.rounded_ring(180, 788, 680, 856, 30, (120, 90, 160), OUTLINE, 6)
    pic.seg(220, 822, 640, 822, 6, (150, 118, 190))

    # alarm clock: legs, bells, hammer, face
    pic.seg(300, 700, 250, 790, 26, BRASS_DARK)
    pic.seg(560, 700, 610, 790, 26, BRASS_DARK)
    pic.oval_ring(268, 268, 92, 64, BRASS, OUTLINE, 7)
    pic.oval_ring(592, 268, 92, 64, BRASS, OUTLINE, 7)
    pic.seg(268, 320, 300, 372, 16, BRASS_DARK)
    pic.seg(592, 320, 560, 372, 16, BRASS_DARK)
    pic.seg(430, 300, 470, 232, 14, STEEL_DARK)
    pic.disc(474, 226, 20, STEEL)
    pic.oval_ring(430, 520, 240, 240, FACE, ALARM_RED, 16)
    pic.oval_ring(430, 520, 240, 240, FACE, OUTLINE, 5)
    for k in range(12):
        angle = math.radians(k * 30)
        pic.seg(round(430 + 196 * math.sin(angle)), round(520 - 196 * math.cos(angle)),
                round(430 + 222 * math.sin(angle)), round(520 - 222 * math.cos(angle)),
                10, OUTLINE)
    pic.seg(430, 520, 430, 368, 16, OUTLINE)        # minute hand: twelve
    pic.seg(430, 520, 336, 596, 20, ALARM_DEEP)     # hour hand: seven
    pic.disc(430, 520, 20, ALARM_RED)
    pic.curve(268, 268, 130, 100, 140, 230, 8, BRASS)
    pic.curve(592, 268, 130, 100, -50, 40, 8, BRASS)

    # megaphone on the clock's right, sound arcs flying out
    pic.poly_ring([(640, 470), (820, 380), (820, 580), (640, 540)], ALARM_RED, OUTLINE, 7)
    pic.rounded_ring(820, 372, 852, 588, 14, BRASS, OUTLINE, 6)
    pic.rounded_ring(600, 468, 646, 542, 10, STEEL, OUTLINE, 6)
    for radius in (60, 105, 150):
        pic.curve(880, 480, radius, radius, -55, 55, 10, BRASS)

    # cat asleep on the left bell: tail, body, head, paws
    pic.curve(268, 330, 120, 70, 20, 170, 30, OUTLINE)
    pic.curve(268, 330, 120, 70, 20, 170, 20, GINGER)
    pic.oval_ring(268, 252, 108, 74, GINGER, OUTLINE, 7)
    pic.oval(268, 272, 58, 40, GINGER_PALE)
    pic.poly_ring([(196, 196), (172, 140), (240, 168)], GINGER, OUTLINE, 6)
    pic.poly_ring([(330, 196), (356, 140), (288, 168)], GINGER, OUTLINE, 6)
    pic.oval_ring(264, 212, 82, 66, GINGER, OUTLINE, 7)
    pic.curve(232, 214, 22, 14, 15, 165, 7, OUTLINE)
    pic.curve(298, 214, 22, 14, 15, 165, 7, OUTLINE)
    pic.poly_ring([(256, 232), (272, 232), (264, 242)], NOSE, OUTLINE, 3)
    pic.curve(264, 244, 14, 10, 20, 160, 5, OUTLINE)
    pic.oval_ring(196, 286, 34, 22, GINGER, OUTLINE, 6)
    pic.oval_ring(344, 286, 34, 22, GINGER, OUTLINE, 6)
    for bx, by, br in [(380, 150, 14), (420, 108, 20), (472, 62, 27)]:
        pic.oval_ring(bx, by, br, br, BUBBLE, OUTLINE, 4)
        pic.oval(bx - br // 3, by - br // 3, max(3, br // 3), max(3, br // 3), WHITE)

    return pic


def encode_png(rgb):
    stride = SIZE * 3
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if not os.path.isdir(out_dir):
        out_dir = os.getcwd()
    target = os.path.join(out_dir, "entry.png")
    data = encode_png(paint().to_bytes())
    with open(target, "wb") as handle:
        handle.write(data)
    try:
        os.chmod(target, 0o644)
    except OSError:
        pass
    print(f"wrote {target} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
