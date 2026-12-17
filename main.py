#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat (program/v2).

Gate: running this program writes one caption-free image
to /output/entry.png -- exactly 1024x1024 PNG, at most
1 MiB, exit 0.

The joke, in one glance: a fat orange cat is fast asleep
draped over the bells of a red twin-bell alarm clock,
one paw clamped over its own ear, Zzz drifting up. The
clock -- wide-eyed, mouth open in a scream, sweat flying
-- is shouting through a blue megaphone and getting
nowhere. The world's worst alarm clock is not broken;
its audience is a cat.

Design choices, against the judging criteria (instant
read of the gag, composition, thumbnail survival):

* One focal stack, centre frame: clock body low, cat
  body stretched across the bells above it, cat head at
  upper right. Nothing competes with that stack.
* Every shape is a flat ink fill inside a thick dark
  outline, so the silhouettes survive at thumbnail size.
  No gradients, no fine detail smaller than ~10 px.
* The clock's face carries the panic (raised brows, big
  pupils, open screaming mouth, pink cheeks); the cat's
  face carries the opposite (closed crescent eyes, tiny
  nose, whiskers, paw over ear). The contrast is the gag.
* The megaphone and its three sound arcs sit on the
  right, aimed at the cat's covered ear; ringing arcs
  and sweat drops sell the noise and the effort.
* Clock hands form a V just before seven -- nearly
  ringing time -- between the eyes, so the face stays a
  clock face and not just a character.

Revision after the first render: the bells were nearly
swallowed by the cat's body and the megaphone floated
free of the clock's arm, so the bells moved outward and
down (domes now peek out from under the cat on both
sides, ringing arcs hugging them), the cat's body rose
slightly, the bell-hugging paw followed the right bell,
and the megaphone was rebuilt more horizontal with the
clock's arm gripping its handle. The first render's
face, hands, tail and Zzz read well and were kept.

Rendering: standard library only (math/os/struct/zlib).
A scanline raster canvas (filled circles, ellipses,
polygons, rings, capsule strokes, parametric arcs) is
drawn at 2x supersampling and box-downsampled, then
encoded with a struct/zlib PNG writer. The encoded
bytes are validated as a whole PNG (signature, IHDR
geometry, size cap, chunk walk with CRCs, IDAT
decompression) before the atomic write, and the landed
file is read back and proven byte-identical. Only the
output file is chmodded (0644, guarded); the /output
directory itself is never touched. If /output does not
exist (local runs), ./output/entry.png is used instead.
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
BG = (250, 214, 165)        # peach wall
SUN = (255, 233, 168)       # pale sun disc behind the stack
GROUND = (224, 164, 108)    # floor band
RUG = (238, 118, 106)       # coral rug
RUG_LIGHT = (248, 150, 138)
CLOCK_RED = (218, 58, 48)
FACE = (255, 248, 232)
BELL = (246, 182, 32)
CAT = (240, 140, 52)
CAT_LIGHT = (255, 206, 150)
CAT_STRIPE = (198, 102, 32)
PINK = (250, 154, 154)
MOUTH_DARK = (140, 32, 40)
TONGUE = (244, 120, 140)
MEGA = (62, 142, 222)
MEGA_DARK = (34, 96, 168)
SWEAT = (84, 172, 232)
ZZZ_BLUE = (58, 82, 164)
WHITE = (255, 255, 255)

OUTLINE = 9  # standard outline width, final pixels

# Clock geometry.
CLOCK_CX, CLOCK_CY, CLOCK_R = 512, 610, 265
FACE_R = 224
BELL_LX, BELL_RX, BELL_Y, BELL_R = 262, 762, 380, 102

# Cat geometry.
BODY_CX, BODY_CY, BODY_RX, BODY_RY = 478, 284, 296, 96
HEAD_CX, HEAD_CY, HEAD_R = 728, 256, 106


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
    """Twin-bell dome: semicircle with a flat base."""
    points = []
    for i in range(25):
        angle = math.pi + math.pi * i / 24.0
        points.append((
            cx + BELL_R * math.cos(angle),
            BELL_Y + BELL_R * math.sin(angle),
        ))
    polygon(canvas, points, BELL)
    disc(canvas, cx, BELL_Y - BELL_R - 4, 13, BELL)


def draw_eye(canvas, cx, cy, pupil_dx):
    ellipse(canvas, cx, cy, 44, 57, WHITE, outline=8)
    disc(canvas, cx + pupil_dx, cy - 8, 17, INK, outline=0)
    disc(canvas, cx + pupil_dx + 6, cy - 15, 6, WHITE, outline=0)
    arc(canvas, cx, cy - 62, 46, 26, 195, 345, 9, INK)  # raised brow


def draw_sweat(canvas, cx, cy, size):
    points = [
        (cx, cy - size),
        (cx + size * 0.62, cy + size * 0.35),
        (cx - size * 0.62, cy + size * 0.35),
    ]
    polygon(canvas, points, SWEAT, outline=6)
    disc(canvas, cx, cy + size * 0.38, size * 0.62, SWEAT, outline=0)
    disc(canvas, cx - size * 0.2, cy + size * 0.3, size * 0.16, WHITE, outline=0)


def draw_zzz(canvas, x, y, size):
    """One bold Z: top bar, diagonal, bottom bar."""
    points = [(x, y), (x + size, y), (x, y + size), (x + size, y + size)]
    polyline(canvas, points, max(7, size * 0.2), ZZZ_BLUE)


def draw_cat(canvas):
    # Tail first (it hangs in front of the clock's left rim):
    # a wide ink pass, then the orange pass inside it.
    tail = [(232, 318), (204, 452), (212, 596), (252, 678)]
    polyline(canvas, tail, 60, INK)
    polyline(canvas, tail, 44, CAT)
    disc(canvas, 256, 682, 24, CAT_LIGHT)
    for tx, ty in ((214, 470), (220, 556)):
        line(canvas, tx - 16, ty, tx + 16, ty + 10, 9, CAT_STRIPE)

    # Body stretched across the bells, pale belly underneath.
    ellipse(canvas, BODY_CX, BODY_CY, BODY_RX, BODY_RY, CAT)
    ellipse(canvas, BODY_CX, BODY_CY + 34, 212, 52, CAT_LIGHT, outline=0)
    for sx in (330, 420, 510):
        line(canvas, sx, BODY_CY - 74, sx + 8, BODY_CY - 44, 10, CAT_STRIPE)

    # Paws: one dangling over the clock rim, one hugging
    # the right bell, toe lines on both.
    ellipse(canvas, 330, 414, 31, 50, CAT)
    line(canvas, 318, 438, 318, 452, 6, INK)
    line(canvas, 336, 440, 336, 454, 6, INK)
    ellipse(canvas, 702, 402, 58, 36, CAT)
    line(canvas, 686, 420, 686, 432, 6, INK)
    line(canvas, 706, 422, 706, 434, 6, INK)
    line(canvas, 726, 420, 726, 432, 6, INK)

    # Ears behind the head, pink inners.
    polygon(canvas, [(652, 188), (636, 96), (706, 150)], CAT)
    polygon(canvas, [(788, 150), (828, 94), (834, 188)], CAT)
    polygon(canvas, [(658, 172), (650, 120), (690, 150)], PINK, outline=0)
    polygon(canvas, [(796, 152), (818, 118), (822, 172)], PINK, outline=0)

    # Head and sleeping face.
    disc(canvas, HEAD_CX, HEAD_CY, HEAD_R, CAT)
    for sx in (692, 728, 764):
        line(canvas, sx, HEAD_CY - 100, sx, HEAD_CY - 74, 9, CAT_STRIPE)
    arc(canvas, HEAD_CX - 42, HEAD_CY - 6, 24, 15, 15, 165, 8, INK)
    arc(canvas, HEAD_CX + 42, HEAD_CY - 6, 24, 15, 15, 165, 8, INK)
    polygon(
        canvas,
        [(HEAD_CX - 11, HEAD_CY + 26), (HEAD_CX + 11, HEAD_CY + 26),
         (HEAD_CX, HEAD_CY + 40)],
        PINK, outline=5,
    )
    arc(canvas, HEAD_CX - 12, HEAD_CY + 40, 13, 9, 10, 170, 6, INK)
    arc(canvas, HEAD_CX + 12, HEAD_CY + 40, 13, 9, 10, 170, 6, INK)
    ellipse(canvas, HEAD_CX - 66, HEAD_CY + 38, 20, 13, PINK, outline=0)
    for wy, tilt in ((30, -6), (44, 2)):
        line(canvas, HEAD_CX - 78, HEAD_CY + wy,
             HEAD_CX - 118, HEAD_CY + wy + tilt, 5, INK)
        line(canvas, HEAD_CX + 78, HEAD_CY + wy,
             HEAD_CX + 106, HEAD_CY + wy + tilt, 5, INK)

    # The ear-covering paw: the whole joke in one paw.
    ellipse(canvas, HEAD_CX + 88, HEAD_CY - 26, 29, 44, CAT)
    line(canvas, HEAD_CX + 80, HEAD_CY - 52, HEAD_CX + 80, HEAD_CY - 38, 6, INK)
    line(canvas, HEAD_CX + 94, HEAD_CY - 54, HEAD_CX + 94, HEAD_CY - 40, 6, INK)

    # Zzz drifting up-left from the head.
    draw_zzz(canvas, 548, 124, 30)
    draw_zzz(canvas, 592, 78, 40)
    draw_zzz(canvas, 646, 26, 50)


def draw_clock(canvas):
    # Legs and feet.
    line(canvas, 404, 818, 362, 892, 24, INK)
    line(canvas, 620, 818, 662, 892, 24, INK)
    ellipse(canvas, 356, 898, 46, 17, INK, outline=0)
    ellipse(canvas, 668, 898, 46, 17, INK, outline=0)

    # Arms: left thrown up, right gripping the megaphone.
    line(canvas, 284, 624, 152, 524, 20, INK)
    disc(canvas, 144, 516, 17, WHITE)
    line(canvas, 726, 648, 768, 588, 20, INK)

    # Bell struts, bells, ringing arcs hugging the domes.
    line(canvas, 350, 430, BELL_LX + 36, BELL_Y - 46, 18, INK)
    line(canvas, 674, 430, BELL_RX - 36, BELL_Y - 46, 18, INK)
    draw_bell(canvas, BELL_LX)
    draw_bell(canvas, BELL_RX)
    arc(canvas, BELL_LX, BELL_Y - 6, 126, 126, 198, 288, 9, INK)
    arc(canvas, BELL_LX, BELL_Y - 6, 154, 154, 202, 284, 9, INK)
    arc(canvas, BELL_RX, BELL_Y - 6, 126, 126, 252, 342, 9, INK)
    arc(canvas, BELL_RX, BELL_Y - 6, 154, 154, 256, 338, 9, INK)

    # Body and face.
    disc(canvas, CLOCK_CX, CLOCK_CY, CLOCK_R, CLOCK_RED, outline=11)
    disc(canvas, CLOCK_CX, CLOCK_CY, FACE_R, FACE, outline=8)

    # Hour ticks.
    for hour in range(12):
        angle = math.radians(hour * 30 - 90)
        x1 = CLOCK_CX + 192 * math.cos(angle)
        y1 = CLOCK_CY + 192 * math.sin(angle)
        x2 = CLOCK_CX + 212 * math.cos(angle)
        y2 = CLOCK_CY + 212 * math.sin(angle)
        line(canvas, x1, y1, x2, y2, 8, INK)

    # Panic face: eyes, cheeks, screaming mouth.
    draw_eye(canvas, CLOCK_CX - 84, CLOCK_CY - 34, 10)
    draw_eye(canvas, CLOCK_CX + 84, CLOCK_CY - 34, -10)
    ellipse(canvas, CLOCK_CX - 142, CLOCK_CY + 56, 31, 19, PINK, outline=0)
    ellipse(canvas, CLOCK_CX + 142, CLOCK_CY + 56, 31, 19, PINK, outline=0)
    ellipse(canvas, CLOCK_CX, CLOCK_CY + 96, 56, 49, MOUTH_DARK, outline=8)
    ellipse(canvas, CLOCK_CX, CLOCK_CY + 118, 32, 19, TONGUE, outline=0)
    arc(canvas, CLOCK_CX, CLOCK_CY + 96, 52, 45, 25, 155, 7, INK)

    # Hands in a V just before seven, pivot between the eyes.
    pivot_y = CLOCK_CY - 6
    line(canvas, CLOCK_CX, pivot_y, CLOCK_CX - 44, pivot_y - 128, 15, INK)
    line(canvas, CLOCK_CX, pivot_y, CLOCK_CX + 56, pivot_y - 112, 19, INK)
    disc(canvas, CLOCK_CX, pivot_y, 14, INK, outline=0)

    # Sweat and effort marks.
    draw_sweat(canvas, 148, 652, 26)
    draw_sweat(canvas, 188, 736, 22)
    draw_sweat(canvas, 770, 726, 24)
    line(canvas, 196, 640, 224, 624, 8, INK)
    line(canvas, 700, 470, 728, 454, 8, INK)


def draw_megaphone(canvas):
    # Cone flaring right, dark mouth opening, handle below
    # where the clock's arm grips it.
    polygon(
        canvas,
        [(745, 540), (745, 590), (885, 402), (885, 558)],
        MEGA,
    )
    ellipse(canvas, 885, 480, 26, 78, MEGA_DARK)
    line(canvas, 775, 586, 790, 626, 16, INK)
    # Sound arcs bursting toward the cat's covered ear.
    arc(canvas, 900, 480, 40, 40, -55, 55, 10, INK)
    arc(canvas, 900, 480, 68, 68, -55, 55, 10, INK)
    arc(canvas, 900, 480, 96, 96, -55, 55, 10, INK)


def render_scene():
    """Render the scene, supersampled, then box-downsampled."""
    canvas = Canvas(CANVAS, CANVAS, BG)

    disc(canvas, 512, 436, 382, SUN, outline=0)
    rect(canvas, 0, 800, 1024, 1024, GROUND)
    line(canvas, 0, 800, 1024, 800, 6, INK)
    ellipse(canvas, 512, 888, 404, 72, RUG)
    ellipse(canvas, 512, 888, 330, 50, RUG_LIGHT, outline=0)

    draw_clock(canvas)
    draw_megaphone(canvas)
    draw_cat(canvas)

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

    PNG structure checks cannot tell a cat on a clock
    from a blank peach square. These pixel probes pin
    the scene down: bare wall in the corners, cat orange
    at the head, clock cream under the pivot, bell yellow
    peeking out left of the cat's body, megaphone blue on
    the right -- the facts that make the image read.
    """
    def pixel(x, y):
        row = rows[y]
        return (row[x * 3], row[x * 3 + 1], row[x * 3 + 2])

    last = EXPECTED_WIDTH - 1
    for corner in ((0, 0), (last, 0), (0, last), (last, last)):
        expected = BG if corner[1] == 0 else GROUND
        assert pixel(*corner) == expected, (
            f"corner {corner} is {pixel(*corner)}, want {expected}"
        )
    head = pixel(HEAD_CX, HEAD_CY)
    assert _close(head, CAT), f"cat head is {head}, want orange {CAT}"
    face = pixel(CLOCK_CX, CLOCK_CY + 40)
    assert _close(face, FACE), f"clock face is {face}, want cream {FACE}"
    bell = pixel(BELL_LX - 78, BELL_Y - 24)
    assert _close(bell, BELL), f"left bell is {bell}, want yellow {BELL}"
    bell_r = pixel(BELL_RX + 78, BELL_Y - 24)
    assert _close(bell_r, BELL), f"right bell is {bell_r}, want yellow {BELL}"
    mega = pixel(840, 480)
    assert _close(mega, MEGA), f"megaphone is {mega}, want blue {MEGA}"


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

    png_bytes = encode_png(rows)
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
