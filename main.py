#!/usr/bin/env python3
"""The cat clearly did not knock over that mug.

A deterministic, offline, standard-library-only illustration rendered with a
small hand-written rasterizer (supersampled shapes, stroke font, PNG encoder).
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor for anti-aliasing
W = SIZE * SS
H = SIZE * SS

# --------------------------------------------------------------------------
# Frame buffer
# --------------------------------------------------------------------------

buf = bytearray(W * H * 3)


def _blend(idx, r, g, b, a):
    if a >= 255:
        buf[idx] = r
        buf[idx + 1] = g
        buf[idx + 2] = b
    elif a > 0:
        ia = 255 - a
        buf[idx] = (r * a + buf[idx] * ia) // 255
        buf[idx + 1] = (g * a + buf[idx + 1] * ia) // 255
        buf[idx + 2] = (b * a + buf[idx + 2] * ia) // 255


def _span(y, x0, x1, color, alpha=255):
    """Fill one horizontal run on supersampled row y."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    r, g, b = color
    base = (y * W + x0) * 3
    if alpha >= 255:
        n = x1 - x0 + 1
        buf[base:base + n * 3] = bytes((r, g, b)) * n
    else:
        for x in range(x0, x1 + 1):
            _blend(base + (x - x0) * 3, r, g, b, alpha)


def _s(v):
    return int(round(v * SS))


# --------------------------------------------------------------------------
# Primitives (all coordinates in final-image pixels)
# --------------------------------------------------------------------------

def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(_s(y0), _s(y1)):
        _span(y, _s(x0), _s(x1) - 1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = _s(cx), _s(cy), max(1, _s(rx)), max(1, _s(ry))
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        if t * t >= 1.0:
            continue
        dx = int(rx * math.sqrt(1.0 - t * t))
        _span(y, cx - dx, cx + dx, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def ring(cx, cy, rx, ry, thick, color, alpha=255, a0=0.0, a1=360.0):
    steps = max(24, int(abs(a1 - a0) * 2))
    for i in range(steps + 1):
        ang = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + rx * math.cos(ang), cy + ry * math.sin(ang),
               thick / 2.0, color, alpha)


def polygon(points, color, alpha=255):
    pts = [(_s(x), _s(y)) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(max(0, min(ys)), min(H - 1, max(ys)) + 1):
        nodes = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(int(x0 + (y - y0) * (x1 - x0) / (y1 - y0)))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], color, alpha)


def rounded_rect(x0, y0, x1, y1, rad, color, alpha=255):
    rect(x0 + rad, y0, x1 - rad, y1, color, alpha)
    rect(x0, y0 + rad, x1, y1 - rad, color, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        circle(cx, cy, rad, color, alpha)


def capsule(x0, y0, x1, y1, thick, color, alpha=255):
    """Thick line segment with round caps."""
    r = thick / 2.0
    minx, maxx = _s(min(x0, x1) - r), _s(max(x0, x1) + r)
    miny, maxy = _s(min(y0, y1) - r), _s(max(y0, y1) + r)
    ax, ay, bx, by = _s(x0), _s(y0), _s(x1), _s(y1)
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy or 1
    rr = _s(r)
    r, g, b = color
    for y in range(max(0, miny), min(H - 1, maxy) + 1):
        # narrow the x-range per row is complex; scan the bbox but cheaply
        for x in range(max(0, minx), min(W - 1, maxx) + 1):
            t = ((x - ax) * dx + (y - ay) * dy) / length2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            px, py = ax + t * dx - x, ay + t * dy - y
            if px * px + py * py <= rr * rr:
                _blend((y * W + x) * 3, r, g, b, alpha)


def bezier(p0, p1, p2, p3, thick, color, alpha=255):
    steps = 90
    prev = None
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        if prev is not None:
            capsule(prev[0], prev[1], x, y, thick, color, alpha)
        prev = (x, y)


def drop(cx, cy, r, color, alpha=255):
    """A teardrop: round bottom, pointed top."""
    circle(cx, cy + r * 0.35, r * 0.78, color, alpha)
    polygon([(cx - r * 0.72, cy + r * 0.45), (cx + r * 0.72, cy + r * 0.45),
             (cx, cy - r * 1.25)], color, alpha)


# --------------------------------------------------------------------------
# Stroke font (unit box: x 0..0.62, y 0..1, y grows downward)
# --------------------------------------------------------------------------

GLYPHS = {
    "A": [[(0, 1), (0.31, 0), (0.62, 1)], [(0.13, 0.68), (0.49, 0.68)]],
    "C": [[(0.58, 0.18), (0.38, 0.02), (0.16, 0.08), (0.02, 0.32),
           (0.02, 0.68), (0.16, 0.92), (0.38, 0.98), (0.58, 0.82)]],
    "D": [[(0.04, 0), (0.04, 1)],
          [(0.04, 0), (0.34, 0.02), (0.56, 0.24), (0.58, 0.5),
           (0.56, 0.76), (0.34, 0.98), (0.04, 1)]],
    "E": [[(0.56, 0), (0.04, 0), (0.04, 1), (0.56, 1)],
          [(0.04, 0.5), (0.46, 0.5)]],
    "F": [[(0.56, 0), (0.04, 0), (0.04, 1)], [(0.04, 0.5), (0.44, 0.5)]],
    "H": [[(0.04, 0), (0.04, 1)], [(0.58, 0), (0.58, 1)],
          [(0.04, 0.5), (0.58, 0.5)]],
    "I": [[(0.31, 0), (0.31, 1)], [(0.1, 0), (0.52, 0)],
          [(0.1, 1), (0.52, 1)]],
    "L": [[(0.06, 0), (0.06, 1), (0.56, 1)]],
    "T": [[(0.02, 0), (0.6, 0)], [(0.31, 0), (0.31, 1)]],
    "W": [[(0, 0), (0.14, 1), (0.31, 0.3), (0.48, 1), (0.62, 0)]],
    ".": [[(0.28, 0.93), (0.34, 0.93)]],
    " ": [],
}


def text_width(text, height):
    adv = height * 0.78
    return adv * len(text) - height * 0.16


def draw_text(text, cx, cy, height, thick, color):
    x = cx - text_width(text, height) / 2.0
    top = cy - height / 2.0
    adv = height * 0.78
    for ch in text:
        for stroke in GLYPHS[ch]:
            for (x0, y0), (x1, y1) in zip(stroke, stroke[1:]):
                capsule(x + x0 * height, top + y0 * height,
                        x + x1 * height, top + y1 * height, thick, color)
        x += adv


# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------

CREAM_TOP = (250, 231, 196)
CREAM_BOT = (243, 205, 158)
FLOOR = (176, 118, 70)
FLOOR_DARK = (148, 94, 52)
FLOOR_LINE = (120, 74, 40)
BLACK = (34, 32, 40)
BLACK_SOFT = (52, 50, 62)
WHITE = (252, 250, 246)
PINK = (240, 150, 160)
RED = (205, 38, 44)
RED_DARK = (158, 24, 32)
RED_LIGHT = (238, 96, 96)
COFFEE = (74, 42, 22)
COFFEE_DARK = (48, 26, 13)
COFFEE_GLOSS = (150, 98, 58)
INK = (40, 30, 24)
GREEN = (86, 140, 84)
GREEN_DARK = (58, 108, 62)
GOLD = (214, 164, 74)


# --------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------

def background():
    # warm wall, gentle vertical gradient
    for y in range(0, 724):
        t = y / 724.0
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                  for i in range(3))
        _span(_s(y), 0, W - 1, c)
        _span(_s(y) + 1, 0, W - 1, c)
    # wooden floor with plank seams
    rect(0, 724, SIZE, SIZE, FLOOR)
    for i, y in enumerate(range(724, SIZE, 52)):
        rect(0, y, SIZE, y + 5, FLOOR_LINE)
        if i % 2:
            rect(0, y + 5, SIZE, y + 52, FLOOR_DARK, alpha=70)
    for x in range(60, SIZE, 210):
        capsule(x, 730, x - 46, SIZE, 5, FLOOR_LINE, alpha=150)
    rect(0, 716, SIZE, 730, (226, 182, 128))          # skirting board
    # soft window light falling from the upper left
    polygon([(0, 0), (330, 0), (640, 724), (120, 724)], (255, 248, 220),
            alpha=66)
    polygon([(0, 0), (170, 0), (420, 724), (40, 724)], (255, 250, 230),
            alpha=52)
    # small framed picture, upper right (a tiny fish, naturally)
    rounded_rect(836, 84, 972, 212, 10, (122, 82, 48))
    rect(850, 98, 958, 198, (238, 244, 238))
    ellipse(902, 148, 34, 17, (96, 160, 190))
    polygon([(932, 148), (954, 132), (954, 164)], (96, 160, 190))
    circle(890, 143, 4, INK)
    # hanging plant, upper left corner
    capsule(96, 0, 96, 74, 5, (120, 96, 64))
    polygon([(58, 74), (134, 74), (122, 138), (70, 138)], (196, 108, 66))
    rect(54, 66, 138, 84, (172, 88, 52))
    for ang, ln in ((-70, 74), (-38, 92), (-6, 84), (26, 96), (58, 72),
                    (-52, 58), (42, 60)):
        a = math.radians(ang - 90)
        ex, ey = 96 + ln * math.cos(a), 70 + ln * math.sin(a) * 0.72
        capsule(96, 70, ex, ey, 7, GREEN_DARK)
        ellipse(ex, ey, 17, 10, GREEN)


def spill_and_mug():
    # glossy coffee puddle reaching toward the cat
    ellipse(392, 862, 268, 56, COFFEE_DARK)
    ellipse(384, 856, 248, 48, COFFEE)
    ellipse(560, 848, 108, 30, COFFEE)
    ellipse(300, 846, 120, 20, COFFEE_GLOSS, alpha=150)
    ellipse(520, 842, 58, 11, COFFEE_GLOSS, alpha=130)
    ellipse(196, 862, 52, 12, COFFEE_GLOSS, alpha=110)
    # splash droplets around the puddle edge
    for x, y, r in ((128, 820, 9), (168, 798, 6), (646, 820, 8),
                    (692, 846, 6), (96, 856, 7), (610, 792, 5),
                    (252, 788, 5), (452, 800, 6)):
        circle(x, y, r, COFFEE)
    # wet paw prints trotting through the puddle toward the cat: the real
    # culprit. Pale gloss on dark coffee so they stay visible.
    for x, y, s in ((392, 836, 1.0), (458, 864, 0.94), (516, 838, 0.88)):
        ellipse(x, y, 16 * s, 12 * s, (196, 146, 96), alpha=235)
        for dx, dy in ((-16, -13), (-5, -19), (6, -19), (16, -12)):
            ellipse(x + dx * s, y + dy * s, 6 * s, 7.5 * s, (196, 146, 96),
                    alpha=235)
    # scattered coffee beans
    for x, y in ((150, 906), (216, 922), (668, 900), (724, 874), (96, 884)):
        ellipse(x, y, 15, 10, (96, 56, 30))
        capsule(x - 11, y + 3, x + 11, y - 3, 4, COFFEE_DARK)

    # Warm steam wisps curling in lazy S-curves above the spill, drawn
    # before the mug so the mug occludes their bases. Each wisp is a soft
    # wide pass under a narrower one, so it fades like vapour instead of
    # standing up as a hard antenna line.
    for x, sway in ((238, 1), (330, -1)):
        # two linked curves per wisp, thinner as it rises, so the steam
        # wanders and curls at the tip instead of arching like wire
        bezier((x, 792), (x + 40 * sway, 726), (x - 32 * sway, 678),
               (x + 8 * sway, 626), 20, (212, 192, 172), alpha=95)
        bezier((x + 8 * sway, 626), (x + 44 * sway, 586),
               (x - 20 * sway, 550), (x + 24 * sway, 514),
               13, (222, 204, 186), alpha=85)
        bezier((x, 792), (x + 40 * sway, 726), (x - 32 * sway, 678),
               (x + 8 * sway, 626), 9, (242, 230, 214), alpha=140)
    # --- the fallen red mug, mouth turned toward the cat ---
    ellipse(258, 838, 150, 26, (90, 52, 28), alpha=110)     # contact shadow
    # handle looping out from the back of the mug, ends tucked into the
    # body so it reads as one ceramic piece
    ring(156, 730, 50, 60, 27, RED_DARK, a0=92, a1=302)
    ring(156, 730, 50, 60, 14, RED, a0=92, a1=302)
    # Body lying on its side, narrower at the base (left) and widening
    # toward the mouth: a filled quad whose edges are retraced with thick
    # round-capped strokes, which rounds every corner like glazed ceramic
    # instead of leaving the sharp corners of a box.
    body = [(200, 698), (318, 662), (338, 790), (220, 818)]
    polygon(body, RED)
    for (x0, y0), (x1, y1) in zip(body, body[1:] + body[:1]):
        capsule(x0, y0, x1, y1, 38, RED)
    # soft sheen running along the upper curve of the glaze
    capsule(222, 700, 318, 672, 30, RED_LIGHT, alpha=115)
    capsule(232, 694, 312, 668, 12, (255, 205, 195), alpha=105)
    # gentle shading where the body meets the floor
    capsule(226, 812, 332, 786, 26, RED_DARK, alpha=150)
    # white stripe with rounded ends, so the red reads instantly even at
    # thumbnail size
    capsule(216, 760, 334, 734, 30, WHITE)
    # open mouth: pale rim, dark coffee still inside
    ellipse(342, 724, 44, 86, (250, 240, 228))
    ellipse(344, 724, 33, 72, COFFEE_DARK)
    ellipse(338, 700, 16, 34, COFFEE_GLOSS, alpha=160)
    # coffee streaming from the mouth into the puddle
    bezier((356, 772), (398, 796), (404, 826), (420, 852), 17, COFFEE)
    bezier((350, 742), (386, 770), (392, 806), (398, 838), 9, COFFEE_GLOSS)
    # two little motion arcs: it has *just* stopped wobbling
    ring(258, 726, 168, 132, 9, INK, alpha=190, a0=196, a1=244)
    ring(258, 726, 196, 156, 9, INK, alpha=130, a0=204, a1=238)


def cat():
    # ground shadow
    ellipse(688, 880, 238, 34, (90, 52, 28), alpha=105)
    # haunches and upright torso
    ellipse(690, 700, 222, 196, BLACK)
    ellipse(690, 612, 178, 224, BLACK)
    # tail swept around the front of the haunches, white tip resting by
    # the planted paw: prim, tidy, and clearly visible against the floor
    bezier((884, 676), (968, 788), (930, 880), (812, 886), 54, BLACK)
    bezier((812, 886), (772, 888), (748, 882), (736, 868), 46, WHITE)
    ellipse(688, 648, 104, 168, WHITE)                 # tuxedo bib
    ellipse(688, 560, 76, 96, WHITE)
    # Planted front leg: black all the way down, merging into the torso,
    # with only a low, wide white paw resting flat on the floor at the
    # same height as the hind paw opposite it. Keeping the white down at
    # floor level stops the leg from reading as a raised hand.
    capsule(764, 636, 764, 846, 60, BLACK)
    ellipse(764, 864, 54, 25, WHITE)
    for dx in (-19, 0, 19):
        capsule(764 + dx, 850, 764 + dx, 868, 5, (196, 190, 190))
    # hind paw peeking out at the base
    ellipse(566, 864, 58, 28, WHITE)
    for dx in (-20, 0, 20):
        capsule(566 + dx, 850, 566 + dx, 874, 5, (196, 190, 190))

    # --- head ---
    # ears, tall and alert
    polygon([(540, 300), (528, 128), (656, 218)], BLACK)
    polygon([(840, 300), (852, 128), (724, 218)], BLACK)
    polygon([(562, 272), (556, 172), (626, 224)], PINK)
    polygon([(818, 272), (824, 172), (754, 224)], PINK)
    circle(690, 372, 196, BLACK)
    ellipse(690, 470, 118, 84, WHITE)                  # muzzle blaze
    ellipse(690, 300, 150, 96, BLACK_SOFT, alpha=90)   # soft top light
    # raised brows: the picture of innocence
    ring(606, 292, 56, 40, 13, WHITE, a0=196, a1=330)
    ring(774, 292, 56, 40, 13, WHITE, a0=210, a1=344)
    # huge round eyes with a soft outline so they do not melt into the
    # white muzzle; pupils slid hard sideways and down toward the mug
    for cx in (606, 774):
        ellipse(cx, 372, 62, 72, (206, 198, 192))
        ellipse(cx, 372, 57, 67, WHITE)
        circle(cx - 30, 392, 27, (22, 20, 26))
        circle(cx - 40, 380, 9, WHITE)
        circle(cx - 20, 406, 5, WHITE)
    # tiny nose and a flat, unbothered mouth
    polygon([(672, 452), (708, 452), (690, 472)], PINK)
    capsule(690, 472, 690, 486, 6, INK)
    capsule(648, 492, 732, 492, 9, INK)
    # whiskers fanned wide
    for y0, y1 in ((446, 424), (466, 462), (486, 500)):
        capsule(596, y0, 452, y1, 6, WHITE, alpha=235)
        capsule(784, y0, 928, y1, 6, WHITE, alpha=235)
    # one incriminating coffee paw print stamped on the white bib
    ellipse(640, 716, 17, 13, COFFEE, alpha=225)
    for dx, dy in ((-17, -14), (-6, -20), (6, -20), (17, -13)):
        ellipse(640 + dx, 716 + dy, 6.5, 8, COFFEE, alpha=225)
    # bow tie: dressed for court
    polygon([(690, 556), (622, 526), (622, 586)], RED)
    polygon([(690, 556), (758, 526), (758, 586)], RED)
    circle(690, 556, 17, RED_DARK)

    # --- the raised paw, hovering over the spill, still dripping ---
    # One continuous black arm runs diagonally from the shoulder down to
    # the wrist, well clear of the torso silhouette; a faint soft rim
    # along its top edge keeps it legible where it crosses the black fur.
    capsule(578, 606, 500, 632, 70, BLACK_SOFT, alpha=110)
    capsule(632, 590, 494, 640, 64, BLACK)
    # The paw itself is a wide, flattened oval held level, toes at the
    # front (left) end marked by short grooves curving in from the top
    # and front edges, rather than a round ball of white.
    ellipse(448, 652, 60, 33, WHITE)
    for x0, y0, x1, y1 in ((402, 634, 420, 644), (394, 652, 416, 652),
                           (402, 670, 420, 662), (428, 626, 434, 644),
                           (452, 622, 456, 640)):
        capsule(x0, y0, x1, y1, 5, (196, 190, 190))
    # coffee-soaked pad under the paw, still dripping into the puddle
    ellipse(446, 684, 38, 13, COFFEE, alpha=215)
    drop(446, 736, 16, COFFEE)                         # the falling evidence
    drop(446, 798, 10, COFFEE)
    ring(446, 856, 42, 12, 6, COFFEE_GLOSS, alpha=210)


def caption():
    rounded_rect(64, 902, 960, 994, 26, (44, 34, 28))
    rounded_rect(76, 914, 948, 982, 18, (252, 244, 226))
    draw_text("IT FELL. I WATCHED.", SIZE // 2, 949, 50, 10, INK)


def render():
    background()
    spill_and_mug()
    cat()
    caption()
    # box-downsample the supersampled buffer
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        base = y * SIZE * 3
        for x in range(SIZE):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = base + 3 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1]
                          + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2]
                          + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, pixels):
    raw = b"".join(b"\x00" + pixels[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    pixels = render()
    out_dir = "/output" if os.path.isdir("/output") and os.access(
        "/output", os.W_OK) else os.getcwd()
    path = os.path.join(out_dir, "entry.png")
    write_png(path, pixels)
    print(path)


if __name__ == "__main__":
    main()
