#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat (program/v2, round 3).

Gate: running this program writes one caption-free,
text-free image to /output/entry.png -- exactly
1024x1024 PNG, at most 1 MiB, exit 0.

Round 3 redesign. Rounds 1-2 (cat draped over the bells,
clock shouting through a megaphone) scored 2232/5782
and 5370/6744: the megaphone gag is saturated in this
field, the cat's flat body read as a disc, and the
megaphone pointed away from the cat. This version
changes the joke itself:

* Scale and squash carry the gag: a huge orange cat
  loafs asleep ON a small alarm clock, crushing it
  flat. The clock's body is a wide squashed ellipse,
  its legs splayed out sideways, its face squeezed
  shut (>< eyes, wavy strained mouth, sweat flying).
* The clock has given up: one arm waves a white
  surrender flag. The other arm hangs limp.
* The cat wins without waking: its tail wraps the
  right bell to muffle it (only two weak arcs escape
  the left bell), its paws drape over the clock's
  face, a snot bubble swells at its nose, and a
  dream bubble shows the fish it is dreaming about.
* Night indigo background with a crescent moon and a
  few stars: the orange cat, red clock and white
  flag pop against it, and the picture stays
  uncluttered -- one focal stack, centre frame.
* No letters anywhere (the brief forbids text):
  sleep is told by the nose bubble and dream fish,
  not by Zzz.

Every shape is a flat ink fill inside a thick dark
outline with no detail smaller than ~10 px, so the
silhouettes survive at thumbnail size.

Rendering: standard library only (math/os/struct/zlib).
A scanline raster canvas (filled circles, ellipses,
polygons, capsule strokes, parametric arcs) is drawn
at 2x supersampling and box-downsampled, then encoded
with a struct/zlib PNG writer. The encoded bytes are
validated as a whole PNG (signature, IHDR geometry,
size cap, chunk walk with CRCs, IDAT decompression)
before the atomic write, and the landed file is read
back and proven byte-identical. Scene probes pin the
gag's landmarks (cat orange at the head, cream clock
face, yellow bell, white flag, pale dream bubble,
moon) so a blank or shifted render fails loudly.
Only the output file is chmodded (0644, guarded); the
/output directory itself is never touched. If /output
does not exist (local runs), ./output/entry.png is
used instead.
"""

import math
import os
import struct
import zlib

# --- Gate constants -------------------------------------------------------

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_OUTPUT_BYTES = 1_048_576  # 1 MiB hard cap from the rules
IHDR_PAYLOAD_BYTES = 13
VALID_BIT_DEPTHS = (1, 2, 4, 8, 16)
VALID_COLOUR_TYPES = (0, 2, 3, 4, 6)

FILE_MODE = 0o644

OUTPUT_IMAGE = (
    "/output/entry.png"
    if os.path.isdir("/output")
    else os.path.join("output", "entry.png")
)

# --- Scene constants (final-image pixels) ---------------------------------

SUPERSAMPLE = 2
CANVAS = EXPECTED_WIDTH * SUPERSAMPLE

INK = (43, 29, 24)          # warm near-black outline
BG = (35, 38, 71)           # night indigo wall
FLOOR = (26, 28, 54)        # darker floor band
MOON = (250, 240, 200)      # pale crescent moon
STAR = (255, 246, 205)      # sparkle stars
RUG = (146, 84, 124)        # plum rug
RUG_LIGHT = (172, 112, 150)
CLOCK_RED = (218, 58, 48)
FACE = (255, 248, 232)
BELL = (246, 182, 32)
CAT = (240, 140, 52)
CAT_LIGHT = (255, 206, 150)
CAT_STRIPE = (198, 102, 32)
PINK = (250, 154, 154)
SWEAT = (84, 172, 232)
BUBBLE = (219, 236, 255)    # dream bubble fill
FISH = (90, 160, 230)
NOSE_BUBBLE = (190, 224, 252)
MUFFLE = (150, 164, 210)    # weak muffled-ring arcs
WHITE = (255, 255, 255)

OUTLINE = 9  # standard outline width, final pixels

# Squashed clock geometry: wide and flat under the cat.
CLOCK_CX, CLOCK_CY, CLOCK_RX, CLOCK_RY = 495, 750, 255, 140
FACE_RX, FACE_RY = 218, 108
BELL_LX, BELL_RX, BELL_Y, BELL_R = 235, 760, 690, 80

# Cat geometry: the huge loaf on top of the clock.
BODY_CX, BODY_CY, BODY_RX, BODY_RY = 500, 515, 345, 180
HEAD_CX, HEAD_CY, HEAD_R = 685, 450, 150

# --- Raster canvas --------------------------------------------------------


class Canvas:
    """Flat RGB raster with scanline fill primitives."""

    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.data = bytearray(bytes(background) * (width * height))

    def span(self, y, x0, x1, colour_bytes):
        """Fill pixels [x0, x1) on row y, clamped to the canvas."""
        if y < 0 or y >= self.height:
            return
        x0 = max(0, int(x0))
        x1 = min(self.width, int(x1))
        if x1 <= x0:
            return
        start = (y * self.width + x0) * 3
        self.data[start:start + (x1 - x0) * 3] = colour_bytes * (x1 - x0)

    def set_pixel(self, x, y, colour_bytes):
        if 0 <= x < self.width and 0 <= y < self.height:
            start = (y * self.width + x) * 3
            self.data[start:start + 3] = colour_bytes

    def fill_rect(self, x0, y0, x1, y1, colour):
        ink = bytes(colour)
        for y in range(int(y0), int(y1)):
            self.span(y, x0, x1, ink)

    def fill_circle(self, cx, cy, radius, colour):
        ink = bytes(colour)
        for y in range(int(cy - radius) - 1, int(cy + radius) + 2):
            dy = y + 0.5 - cy
            if abs(dy) >= radius:
                continue
            dx = math.sqrt(radius * radius - dy * dy)
            self.span(y, cx - dx, cx + dx, ink)

    def fill_ellipse(self, cx, cy, rx, ry, colour):
        ink = bytes(colour)
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, cx - dx, cx + dx, ink)

    def fill_polygon(self, points, colour):
        ink = bytes(colour)
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            crossings = []
            for (x1, y1), (x2, y2) in edges:
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    crossings.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            crossings.sort()
            for i in range(0, len(crossings) - 1, 2):
                self.span(y, crossings[i], crossings[i + 1], ink)

    def capsule(self, x1, y1, x2, y2, width, colour):
        """Thick line segment with round caps."""
        ink = bytes(colour)
        half = width / 2.0
        min_x = int(min(x1, x2) - half) - 1
        max_x = int(max(x1, x2) + half) + 1
        min_y = int(min(y1, y2) - half) - 1
        max_y = int(max(y1, y2) + half) + 1
        seg_dx = x2 - x1
        seg_dy = y2 - y1
        seg_len2 = seg_dx * seg_dx + seg_dy * seg_dy
        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                py = y + 0.5
                if seg_len2 == 0:
                    dist2 = (px - x1) ** 2 + (py - y1) ** 2
                else:
                    t = ((px - x1) * seg_dx + (py - y1) * seg_dy) / seg_len2
                    t = max(0.0, min(1.0, t))
                    dist2 = (px - (x1 + t * seg_dx)) ** 2 + (
                        py - (y1 + t * seg_dy)
                    ) ** 2
                if dist2 <= half * half:
                    self.set_pixel(x, y, ink)


# --- Drawing helpers (coordinates in final-image pixels) ------------------


def disc(canvas, cx, cy, radius, fill, outline=OUTLINE):
    s = SUPERSAMPLE
    if outline:
        canvas.fill_circle(cx * s, cy * s, radius * s, INK)
        canvas.fill_circle(cx * s, cy * s, (radius - outline) * s, fill)
    else:
        canvas.fill_circle(cx * s, cy * s, radius * s, fill)


def ellipse(canvas, cx, cy, rx, ry, fill, outline=OUTLINE):
    s = SUPERSAMPLE
    if outline:
        canvas.fill_ellipse(cx * s, cy * s, rx * s, ry * s, INK)
        canvas.fill_ellipse(
            cx * s, cy * s, (rx - outline) * s, (ry - outline) * s, fill
        )
    else:
        canvas.fill_ellipse(cx * s, cy * s, rx * s, ry * s, fill)


def line(canvas, x1, y1, x2, y2, width, colour):
    s = SUPERSAMPLE
    canvas.capsule(x1 * s, y1 * s, x2 * s, y2 * s, width * s, colour)


def polyline(canvas, points, width, colour):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        line(canvas, x1, y1, x2, y2, width, colour)
    for x, y in points:
        disc(canvas, x, y, width / 2.0, colour, outline=0)


def polygon(canvas, points, fill, outline=OUTLINE):
    s = SUPERSAMPLE
    canvas.fill_polygon([(x * s, y * s) for x, y in points], fill)
    if outline:
        closed = points + points[:1]
        for (x1, y1), (x2, y2) in zip(closed, closed[1:]):
            line(canvas, x1, y1, x2, y2, outline, INK)


def arc(canvas, cx, cy, rx, ry, start_deg, end_deg, width, colour):
    """Elliptical arc stroke, angles in degrees, y down."""
    steps = max(4, int(abs(end_deg - start_deg) / 6.0))
    points = []
    for i in range(steps + 1):
        angle = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        points.append((cx + rx * math.cos(angle), cy + ry * math.sin(angle)))
    polyline(canvas, points, width, colour)


def rect(canvas, x0, y0, x1, y1, fill):
    s = SUPERSAMPLE
    canvas.fill_rect(x0 * s, y0 * s, x1 * s, y1 * s, fill)


# --- Scene pieces ---------------------------------------------------------


def draw_bell(canvas, cx):
    """Bell dome: semicircle with a flat base at BELL_Y."""
    points = []
    for i in range(25):
        angle = math.pi + math.pi * i / 24.0
        points.append((
            cx + BELL_R * math.cos(angle),
            BELL_Y + BELL_R * math.sin(angle),
        ))
    polygon(canvas, points, BELL)
    disc(canvas, cx, BELL_Y - BELL_R - 4, 12, BELL)


def draw_sweat(canvas, cx, cy, size):
    points = [
        (cx, cy - size),
        (cx + size * 0.62, cy + size * 0.35),
        (cx - size * 0.62, cy + size * 0.35),
    ]
    polygon(canvas, points, SWEAT, outline=6)
    disc(canvas, cx, cy + size * 0.38, size * 0.62, SWEAT, outline=0)
    disc(canvas, cx - size * 0.2, cy + size * 0.3, size * 0.16, WHITE, outline=0)


def draw_star(canvas, cx, cy, size):
    """Four-point sparkle: a slim diamond cross."""
    polygon(
        canvas,
        [(cx, cy - size), (cx + size * 0.28, cy - size * 0.28),
         (cx + size, cy), (cx + size * 0.28, cy + size * 0.28),
         (cx, cy + size), (cx - size * 0.28, cy + size * 0.28),
         (cx - size, cy), (cx - size * 0.28, cy - size * 0.28)],
        STAR, outline=0,
    )


def draw_clock(canvas):
    # Splayed legs and flat feet: crushed, not standing.
    line(canvas, 310, 828, 240, 870, 22, INK)
    line(canvas, 685, 828, 755, 870, 22, INK)
    ellipse(canvas, 218, 878, 56, 18, INK, outline=0)
    ellipse(canvas, 778, 878, 56, 18, INK, outline=0)

    # Bell struts and bells peeking out from under the cat.
    line(canvas, 320, 715, BELL_LX + 30, BELL_Y - 10, 16, INK)
    line(canvas, 675, 715, BELL_RX - 30, BELL_Y - 10, 16, INK)
    draw_bell(canvas, BELL_LX)
    draw_bell(canvas, BELL_RX)

    # Only two weak arcs escape the left bell; the right
    # bell gets none -- the cat's tail is muffling it.
    arc(canvas, BELL_LX, BELL_Y - 20, 102, 102, 160, 230, 8, MUFFLE)
    arc(canvas, BELL_LX, BELL_Y - 20, 128, 128, 168, 224, 8, MUFFLE)

    # Squashed body and face.
    ellipse(canvas, CLOCK_CX, CLOCK_CY, CLOCK_RX, CLOCK_RY, CLOCK_RED, outline=11)
    ellipse(canvas, CLOCK_CX, CLOCK_CY + 5, FACE_RX, FACE_RY, FACE, outline=8)

    # Hour ticks on the squashed face ellipse.
    for hour in range(12):
        angle = math.radians(hour * 30 - 90)
        x1 = CLOCK_CX + 184 * math.cos(angle)
        y1 = CLOCK_CY + 5 + 88 * math.sin(angle)
        x2 = CLOCK_CX + 202 * math.cos(angle)
        y2 = CLOCK_CY + 5 + 98 * math.sin(angle)
        line(canvas, x1, y1, x2, y2, 7, INK)

    # Squeezed-shut eyes (><), strained brows, wavy mouth.
    polyline(canvas, [(392, 722), (424, 744), (392, 766)], 10, INK)
    polyline(canvas, [(598, 722), (566, 744), (598, 766)], 10, INK)
    line(canvas, 388, 700, 428, 714, 9, INK)
    line(canvas, 602, 700, 562, 714, 9, INK)
    mouth = []
    for i in range(11):
        mx = 460 + i * 7.0
        mouth.append((mx, 818 + 7 * math.sin(i * math.pi / 2.0)))
    polyline(canvas, mouth, 8, INK)
    ellipse(canvas, CLOCK_CX - 118, CLOCK_CY + 38, 27, 16, PINK, outline=0)
    ellipse(canvas, CLOCK_CX + 118, CLOCK_CY + 38, 27, 16, PINK, outline=0)

    # Limp hands drooping down from the pivot.
    pivot_y = CLOCK_CY - 8
    line(canvas, CLOCK_CX, pivot_y, CLOCK_CX - 26, pivot_y + 50, 13, INK)
    line(canvas, CLOCK_CX, pivot_y, CLOCK_CX + 46, pivot_y + 44, 16, INK)
    disc(canvas, CLOCK_CX, pivot_y, 13, INK, outline=0)

    # Sweat flying off the strain.
    draw_sweat(canvas, 226, 738, 25)
    draw_sweat(canvas, 770, 728, 22)
    draw_sweat(canvas, 268, 800, 19)

    # Right arm hangs limp. The flag arm is drawn after
    # the cat (see draw_flag) so the pole stays visible
    # beside the cat's body instead of behind it.
    line(canvas, 738, 762, 792, 828, 18, INK)
    disc(canvas, 796, 836, 15, WHITE)


def draw_cat(canvas):
    # Tail first: it sweeps down the right side and wraps
    # the right bell, muffling it. Wide ink pass, then the
    # orange pass inside it; the body covers its origin.
    tail = [(826, 520), (830, 602), (800, 654), (762, 680)]
    polyline(canvas, tail, 64, INK)
    polyline(canvas, tail, 48, CAT)
    disc(canvas, 756, 684, 25, CAT_LIGHT)
    for tx, ty in ((824, 580), (802, 630)):
        line(canvas, tx - 15, ty - 9, tx + 15, ty + 9, 9, CAT_STRIPE)
    # Fat wrap bands over the bell dome: the muffle itself.
    arc(canvas, BELL_RX, BELL_Y - 4, 64, 64, 292, 408, 20, CAT)
    arc(canvas, BELL_RX, BELL_Y - 4, 64, 64, 292, 408, 6, CAT_STRIPE)

    # The huge loaf body, pale belly low over the clock.
    ellipse(canvas, BODY_CX, BODY_CY, BODY_RX, BODY_RY, CAT, outline=10)
    ellipse(canvas, BODY_CX - 20, BODY_CY + 94, 205, 52, CAT_LIGHT, outline=0)
    for sx, sy in ((330, 392), (452, 362), (566, 372)):
        arc(canvas, sx, sy, 26, 16, 200, 340, 9, CAT_STRIPE)

    # Hind paw sticking out on the left.
    ellipse(canvas, 196, 612, 35, 57, CAT)
    line(canvas, 184, 644, 184, 658, 6, INK)
    line(canvas, 202, 646, 202, 660, 6, INK)

    # Front paws draped over the clock's face, pressing down.
    ellipse(canvas, 548, 668, 53, 34, CAT)
    ellipse(canvas, 650, 676, 53, 34, CAT)
    for px in (532, 552, 572):
        line(canvas, px, 688, px, 700, 6, INK)
    for px in (634, 654, 674):
        line(canvas, px, 696, px, 708, 6, INK)

    # Ears behind the head, pink inners.
    polygon(canvas, [(576, 356), (552, 250), (646, 312)], CAT)
    polygon(canvas, [(742, 312), (812, 252), (820, 364)], CAT)
    polygon(canvas, [(584, 338), (572, 278), (628, 314)], PINK, outline=0)
    polygon(canvas, [(754, 318), (798, 282), (804, 346)], PINK, outline=0)

    # Head and sleeping face: crescent eyes, tiny nose,
    # whiskers, pink cheek -- and a swelling nose bubble.
    disc(canvas, HEAD_CX, HEAD_CY, HEAD_R, CAT, outline=10)
    for sx in (638, 685, 732):
        line(canvas, sx, HEAD_CY - 142, sx, HEAD_CY - 108, 10, CAT_STRIPE)
    arc(canvas, HEAD_CX - 56, HEAD_CY - 8, 30, 19, 15, 165, 9, INK)
    arc(canvas, HEAD_CX + 56, HEAD_CY - 8, 30, 19, 15, 165, 9, INK)
    polygon(
        canvas,
        [(HEAD_CX - 13, HEAD_CY + 38), (HEAD_CX + 13, HEAD_CY + 38),
         (HEAD_CX, HEAD_CY + 54)],
        PINK, outline=5,
    )
    arc(canvas, HEAD_CX - 14, HEAD_CY + 54, 15, 10, 10, 170, 6, INK)
    arc(canvas, HEAD_CX + 14, HEAD_CY + 54, 15, 10, 10, 170, 6, INK)
    ellipse(canvas, HEAD_CX - 88, HEAD_CY + 52, 24, 15, PINK, outline=0)
    for wy, tilt in ((42, -7), (58, 2)):
        line(canvas, HEAD_CX - 102, HEAD_CY + wy,
             HEAD_CX - 152, HEAD_CY + wy + tilt, 5, INK)
        line(canvas, HEAD_CX + 102, HEAD_CY + wy,
             HEAD_CX + 148, HEAD_CY + wy + tilt, 5, INK)
    disc(canvas, HEAD_CX + 30, HEAD_CY + 56, 21, NOSE_BUBBLE, outline=5)
    disc(canvas, HEAD_CX + 22, HEAD_CY + 48, 6, WHITE, outline=0)

    # Dream bubble: two small circles up to the fish dream.
    disc(canvas, 730, 312, 11, BUBBLE, outline=6)
    disc(canvas, 768, 258, 17, BUBBLE, outline=6)
    disc(canvas, 848, 178, 86, BUBBLE, outline=7)
    ellipse(canvas, 860, 184, 42, 24, FISH, outline=6)
    polygon(canvas, [(820, 184), (790, 164), (790, 204)], FISH, outline=6)
    disc(canvas, 886, 177, 6, INK, outline=0)
    arc(canvas, 854, 174, 17, 10, 200, 320, 5, INK)


def draw_flag(canvas):
    """The surrender flag, drawn last so the pole and arm
    read beside the cat instead of vanishing behind it."""
    polyline(canvas, [(262, 742), (162, 642), (150, 540)], 18, INK)
    line(canvas, 150, 356, 150, 640, 10, INK)  # pole
    disc(canvas, 150, 350, 10, BELL)           # pole finial
    disc(canvas, 150, 532, 16, WHITE)          # hand gripping the pole
    polygon(
        canvas,
        [(150, 358), (92, 372), (38, 390), (46, 452), (150, 432)],
        WHITE,
    )


def render_scene():
    """Render the scene, supersampled, then box-downsampled."""
    canvas = Canvas(CANVAS, CANVAS, BG)

    # Crescent moon and a sparse scatter of stars.
    disc(canvas, 135, 135, 62, MOON, outline=0)
    disc(canvas, 162, 118, 52, BG, outline=0)
    for sx, sy, ss in ((310, 92, 16), (530, 66, 13), (648, 122, 15),
                       (92, 308, 12), (958, 340, 13), (428, 152, 11)):
        draw_star(canvas, sx, sy, ss)

    rect(canvas, 0, 880, 1024, 1024, FLOOR)
    line(canvas, 0, 880, 1024, 880, 6, INK)
    ellipse(canvas, 495, 912, 405, 62, RUG)
    ellipse(canvas, 495, 912, 330, 44, RUG_LIGHT, outline=0)

    draw_clock(canvas)
    draw_cat(canvas)
    draw_flag(canvas)

    return downsample(canvas)


def downsample(canvas):
    """Box-average the supersampled canvas to final size."""
    s = SUPERSAMPLE
    src = canvas.data
    src_w = canvas.width
    rows = []
    block = s * s
    half = block // 2
    for y in range(EXPECTED_HEIGHT):
        row = bytearray(EXPECTED_WIDTH * 3)
        for x in range(EXPECTED_WIDTH):
            r = g = b = 0
            for oy in range(s):
                base = ((y * s + oy) * src_w + x * s) * 3
                for ox in range(s):
                    i = base + ox * 3
                    r += src[i]
                    g += src[i + 1]
                    b += src[i + 2]
            j = x * 3
            row[j] = (r + half) // block
            row[j + 1] = (g + half) // block
            row[j + 2] = (b + half) // block
        rows.append(bytes(row))
    return rows


# --- PNG encoding ---------------------------------------------------------

_ABS_TABLE = bytes(abs(b if b < 128 else b - 256) for b in range(256))


def _filter_score(filtered):
    return sum(filtered.translate(_ABS_TABLE))


def _chunk(chunk_type, payload):
    return (
        struct.pack(">I", len(payload))
        + chunk_type
        + payload
        + struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)
    )


def encode_png(rows):
    """Encode RGB rows as a true-colour PNG.

    Each row picks the cheapest of None/Sub/Up filtering
    (sum of absolute signed bytes), which keeps the flat
    inks of the scene far under the size cap.
    """
    raw_parts = []
    prev = bytes(EXPECTED_WIDTH * 3)
    for row in rows:
        candidates = [(0, row)]
        sub = bytes(
            (row[i] - (row[i - 3] if i >= 3 else 0)) & 0xFF
            for i in range(len(row))
        )
        candidates.append((1, sub))
        up = bytes((row[i] - prev[i]) & 0xFF for i in range(len(row)))
        candidates.append((2, up))
        filter_type, filtered = min(candidates, key=lambda c: _filter_score(c[1]))
        raw_parts.append(bytes([filter_type]) + filtered)
        prev = row
    ihdr = struct.pack(
        ">IIBBBBB", EXPECTED_WIDTH, EXPECTED_HEIGHT, 8, 2, 0, 0, 0
    )
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(b"".join(raw_parts), 9))
        + _chunk(b"IEND", b"")
    )


# --- PNG validation -------------------------------------------------------


def _read_chunk(data, offset, where):
    """Return (chunk_type, payload, next_offset) for one chunk."""
    header_end = offset + 8
    assert header_end <= len(data), f"{where}: truncated chunk header"
    (length,) = struct.unpack(">I", data[offset:offset + 4])
    chunk_type = data[offset + 4:header_end]
    payload_end = header_end + length
    crc_end = payload_end + 4
    assert crc_end <= len(data), f"{where}: chunk {chunk_type!r} overruns file"
    payload = data[header_end:payload_end]
    (crc_stored,) = struct.unpack(">I", data[payload_end:crc_end])
    crc_actual = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
    assert crc_actual == crc_stored, f"{where}: bad CRC in chunk {chunk_type!r}"
    return chunk_type, payload, crc_end


def validate_png(data, where):
    """Prove `data` is a whole, gate-conforming PNG.

    Walks every chunk with CRC verification, requires
    IHDR first and IEND last with lengths summing
    exactly to the file size, checks the IHDR geometry
    against the gate, and decompresses the IDAT payload
    so unreadable pixels cannot hide behind valid CRCs.
    """
    assert data[:8] == PNG_SIGNATURE, f"{where}: not a PNG"
    assert len(data) <= MAX_OUTPUT_BYTES, (
        f"{where}: {len(data)} bytes over the {MAX_OUTPUT_BYTES} cap"
    )
    assert data[12:16] == b"IHDR", f"{where}: first chunk is not IHDR"
    assert data[-8:-4] == b"IEND", f"{where}: truncated PNG (no IEND)"

    chunks = []
    offset = len(PNG_SIGNATURE)
    while offset < len(data):
        chunk_type, payload, offset = _read_chunk(data, offset, where)
        chunks.append((chunk_type, payload))
    assert offset == len(data), f"{where}: trailing bytes after last chunk"

    types = [chunk_type for chunk_type, _ in chunks]
    assert types[0] == b"IHDR", f"{where}: IHDR not first"
    assert types[-1] == b"IEND", f"{where}: IEND not last"
    assert len(chunks[-1][1]) == 0, f"{where}: IEND carries data"
    assert b"IDAT" in types, f"{where}: no image data"

    ihdr = chunks[0][1]
    assert len(ihdr) == IHDR_PAYLOAD_BYTES, f"{where}: IHDR length {len(ihdr)}"
    width, height = struct.unpack(">II", ihdr[0:8])
    assert (width, height) == (EXPECTED_WIDTH, EXPECTED_HEIGHT), (
        f"{where}: {width}x{height}, want {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
    )
    assert ihdr[8] in VALID_BIT_DEPTHS, f"{where}: bit depth {ihdr[8]}"
    assert ihdr[9] in VALID_COLOUR_TYPES, f"{where}: colour type {ihdr[9]}"

    idat_payload = b"".join(
        payload for chunk_type, payload in chunks if chunk_type == b"IDAT"
    )
    raw_pixels = zlib.decompress(idat_payload)
    expected_raw = EXPECTED_HEIGHT * (1 + EXPECTED_WIDTH * 3)
    assert len(raw_pixels) == expected_raw, (
        f"{where}: IDAT decompresses to {len(raw_pixels)} bytes, "
        f"want {expected_raw}"
    )


# --- Scene placement checks -----------------------------------------------


def _close(actual, expected, tolerance=10):
    """Per-channel closeness, for downscaled flat-ink regions."""
    return all(abs(a - e) <= tolerance for a, e in zip(actual, expected))


def validate_scene(rows):
    """Prove the gag itself landed where the design puts it.

    PNG structure checks cannot tell a cat crushing a
    clock from a blank indigo square. These pixel
    probes pin the scene down: night indigo and floor
    in the corners, moon pale top-left, cat orange at
    the head, clock cream on the squashed face, bell
    yellow left of the cat, flag white on the left,
    dream-bubble pale top-right -- the landmarks that
    make the surrender gag read.
    """
    def pixel(x, y):
        row = rows[y]
        return (row[x * 3], row[x * 3 + 1], row[x * 3 + 2])

    last = EXPECTED_WIDTH - 1
    for corner in ((0, 0), (last, 0), (0, last), (last, last)):
        expected = BG if corner[1] == 0 else FLOOR
        assert pixel(*corner) == expected, (
            f"corner {corner} is {pixel(*corner)}, want {expected}"
        )
    moon = pixel(108, 152)
    assert _close(moon, MOON), f"moon is {moon}, want pale {MOON}"
    head = pixel(HEAD_CX, HEAD_CY - 60)
    assert _close(head, CAT), f"cat head is {head}, want orange {CAT}"
    face = pixel(CLOCK_CX, CLOCK_CY - 34)
    assert _close(face, FACE), f"clock face is {face}, want cream {FACE}"
    bell = pixel(BELL_LX - 10, BELL_Y - 30)
    assert _close(bell, BELL), f"left bell is {bell}, want yellow {BELL}"
    flag = pixel(100, 402)
    assert _close(flag, WHITE), f"flag is {flag}, want white {WHITE}"
    bubble = pixel(848, 118)
    assert _close(bubble, BUBBLE), f"dream bubble is {bubble}, want {BUBBLE}"


# --- Output ---------------------------------------------------------------


def _chmod_quietly(path, mode):
    """Best-effort permission fix; some filesystems refuse."""
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def write_atomically(destination, data):
    """Write via a temp sibling + rename so no partial file lands.

    Only the file is chmodded (guarded); the destination
    directory -- /output on the scorer, root-owned 0777 --
    is never chmodded or otherwise modified beyond the
    file landing in it.
    """
    parent = os.path.dirname(destination)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    temp_path = destination + ".tmp"
    with open(temp_path, "wb") as handle:
        handle.write(data)
    _chmod_quietly(temp_path, FILE_MODE)
    os.replace(temp_path, destination)
    _chmod_quietly(destination, FILE_MODE)


def main():
    rows = render_scene()
    assert len(rows) == EXPECTED_HEIGHT
    assert all(len(row) == EXPECTED_WIDTH * 3 for row in rows)
    validate_scene(rows)

    # Determinism: a second full render must be identical,
    # pixel for pixel -- the grader runs the entry twice.
    rows_again = render_scene()
    assert rows_again == rows, "second render differs: not deterministic"

    png_bytes = encode_png(rows)
    assert len(png_bytes) <= MAX_OUTPUT_BYTES, (
        f"encoded PNG is {len(png_bytes)} bytes, over the 1 MiB cap"
    )
    validate_png(png_bytes, "encoded scene")

    write_atomically(OUTPUT_IMAGE, png_bytes)

    with open(OUTPUT_IMAGE, "rb") as handle:
        landed = handle.read()
    assert landed == png_bytes, "written output differs from the scene"
    validate_png(landed, "output entry.png")
    print(
        f"entry.png written: {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}, "
        f"{len(landed)} bytes"
    )


if __name__ == "__main__":
    main()
