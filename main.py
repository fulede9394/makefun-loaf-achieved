#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib renderer: signed-distance shapes blended onto an RGB buffer,
encoded as PNG by hand (zlib + struct). No third-party packages.
"""
import math
import os
import random
import struct
import zlib

CONFIG = {
    "size": 1024,
    "seed": 130130,
    "out_name": "entry.png",
    "max_bytes": 1_048_576,
}


def validate(cfg):
    if cfg["size"] != 1024:
        raise ValueError("entry must be exactly 1024x1024")
    if not cfg["out_name"].endswith(".png"):
        raise ValueError("entry must be a PNG")
    return cfg


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, size):
        self.size = size
        self.buf = bytearray(size * size * 3)

    def blend(self, x, y, color, alpha):
        if alpha <= 0 or not (0 <= x < self.size and 0 <= y < self.size):
            return
        i = (y * self.size + x) * 3
        if alpha >= 1:
            self.buf[i:i + 3] = bytes(color)
        else:
            for c in range(3):
                self.buf[i + c] = round(self.buf[i + c] * (1 - alpha) + color[c] * alpha)

    def _paint(self, x0, y0, x1, y1, dist_fn, color_fn):
        for y in range(max(0, y0), min(self.size, y1 + 1)):
            for x in range(max(0, x0), min(self.size, x1 + 1)):
                d, lx, ly = dist_fn(x + 0.5, y + 0.5)
                alpha = min(1.0, max(0.0, 0.5 - d))
                if alpha > 0:
                    self.blend(x, y, color_fn(x, y, lx, ly), alpha)

    def gradient(self, top, bottom):
        s = self.size
        for y in range(s):
            row = bytes(mix(top, bottom, y / (s - 1))) * s
            self.buf[y * s * 3:(y + 1) * s * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        fn = color if callable(color) else (lambda x, y, lx, ly: color)
        cosr, sinr = math.cos(rot), math.sin(rot)
        reach = int(max(rx, ry)) + 2

        def dist(px, py):
            dx, dy = px - cx, py - cy
            lx = (dx * cosr + dy * sinr) / rx
            ly = (-dx * sinr + dy * cosr) / ry
            return (math.hypot(lx, ly) - 1.0) * min(rx, ry), lx, ly

        self._paint(int(cx - reach), int(cy - reach), int(cx + reach),
                    int(cy + reach), dist, fn)

    def rrect(self, x0, y0, x1, y1, r, color):
        fn = color if callable(color) else (lambda x, y, lx, ly: color)

        def dist(px, py):
            qx = max(x0 + r - px, px - (x1 - r), 0.0)
            qy = max(y0 + r - py, py - (y1 - r), 0.0)
            inside = min(max(x0 + r - px, px - (x1 - r),
                             y0 + r - py, py - (y1 - r)), 0.0)
            return math.hypot(qx, qy) + inside - r, px, py

        self._paint(int(x0 - 2), int(y0 - 2), int(x1 + 2), int(y1 + 2), dist, fn)

    def capsule(self, x0, y0, x1, y1, r, color):
        fn = color if callable(color) else (lambda x, y, lx, ly: color)
        vx, vy = x1 - x0, y1 - y0
        vv = vx * vx + vy * vy

        def dist(px, py):
            t = 0.0 if vv == 0 else max(0.0, min(1.0,
                                        ((px - x0) * vx + (py - y0) * vy) / vv))
            return math.hypot(px - (x0 + vx * t), py - (y0 + vy * t)) - r, t, 0.0

        self._paint(int(min(x0, x1) - r - 2), int(min(y0, y1) - r - 2),
                    int(max(x0, x1) + r + 2), int(max(y0, y1) + r + 2), dist, fn)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, steps=60):
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width, width, color)

    def star(self, cx, cy, r, color):
        for i in range(int(r * 2) + 1):
            for j in range(int(r * 2) + 1):
                x, y = cx - r + i, cy - r + j
                dx, dy = abs(i - r) / r, abs(j - r) / r
                if dx + dy < 1 and (dx < 0.28 or dy < 0.28 or dx * dy < 0.06):
                    self.blend(int(x), int(y), color, 0.9)


# --- palette -------------------------------------------------------------
CREAM = (255, 243, 222)
ENAMEL = (250, 238, 214)
ENAMEL_SH = (232, 205, 168)
SCREEN = (38, 44, 74)
SCREEN_HI = (64, 76, 118)
AMBER = (255, 190, 74)
AMBER_HI = (255, 226, 150)
TEAL = (46, 140, 140)
TEAL_DK = (32, 104, 110)
CORAL = (240, 110, 92)
FLOUR = (255, 252, 246)
WOOD = (176, 118, 72)
WOOD_DK = (140, 88, 50)
CRUST = (214, 138, 58)
CRUST_HI = (246, 190, 104)
CRUST_DK = (166, 94, 38)
PINK = (248, 158, 148)

FONT = {
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, cy, scale, color):
    w = len(text) * 6 * scale - scale
    x = cx - w // 2
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rrect(x + col * scale, cy + row * scale,
                             x + (col + 1) * scale - 1, cy + (row + 1) * scale - 1,
                             scale * 0.35, color)
        x += 6 * scale


def flour_splat(cv, rng, cx, cy, spread, count, rmax=16):
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        d = spread * math.sqrt(rng.random())
        r = rng.uniform(3, rmax)
        cv.ellipse(cx + d * math.cos(a), cy + d * math.sin(a) * 0.7,
                   r, r * 0.75, FLOUR)


def draw_kitchen(cv, rng):
    cv.gradient((252, 214, 168), (244, 178, 128))
    # soft vignette glow behind the robot
    cv.ellipse(512, 500, 430, 430,
               lambda x, y, lx, ly: mix((255, 228, 182), (250, 206, 154),
                                        min(1.0, math.hypot(lx, ly))))
    # window, left
    cv.rrect(72, 110, 292, 452, 90, WOOD_DK)
    cv.rrect(90, 128, 274, 434, 76,
             lambda x, y, lx, ly: mix((255, 238, 196), (255, 205, 150),
                                      (y - 128) / 306))
    cv.capsule(182, 132, 182, 430, 7, WOOD_DK)
    cv.capsule(94, 282, 270, 282, 7, WOOD_DK)
    cv.ellipse(140, 200, 34, 34, (255, 250, 220))          # sun
    cv.ellipse(228, 372, 52, 20, (255, 246, 226))         # cloud
    cv.ellipse(196, 356, 34, 18, (255, 246, 226))
    # shelf with jars, right
    cv.rrect(748, 300, 962, 320, 8, WOOD)
    for jx, jw, jh, jc in [(772, 52, 84, (238, 196, 140)),
                           (842, 44, 64, (214, 120, 96)),
                           (902, 48, 96, (150, 188, 170))]:
        cv.rrect(jx, 300 - jh, jx + jw, 300, 10, jc)
        cv.rrect(jx + 4, 292 - jh, jx + jw - 4, 300 - jh + 12, 6, WOOD_DK)
    # hanging pan + ladle, right
    cv.capsule(820, 380, 820, 440, 6, (120, 96, 84))
    cv.ellipse(820, 486, 52, 52, (104, 110, 128))
    cv.ellipse(820, 486, 40, 40, (84, 90, 108))
    cv.capsule(928, 380, 928, 452, 6, (120, 96, 84))
    cv.ellipse(928, 478, 30, 36, (196, 150, 104))
    # bunting across the top corners
    for i in range(7):
        bx = 40 + i * 66
        by = 26 + int(26 * math.sin(i / 6 * math.pi))
        col = [CORAL, TEAL, AMBER][i % 3]
        for t in range(34):
            half = 20 * (1 - t / 34)
            cv.capsule(bx - half, by + t, bx + half, by + t, 1.6, col)
    for i in range(7):
        bx = 984 - i * 66
        by = 26 + int(26 * math.sin(i / 6 * math.pi))
        col = [TEAL, AMBER, CORAL][i % 3]
        for t in range(34):
            half = 20 * (1 - t / 34)
            cv.capsule(bx - half, by + t, bx + half, by + t, 1.6, col)


def draw_loaf_and_board(cv, rng):
    # tilted wooden board the loaf is sliding on, ends clear of the head
    cv.capsule(262, 282, 776, 206, 19, WOOD_DK)
    cv.capsule(262, 276, 776, 200, 16,
               lambda x, y, lx, ly: mix(WOOD, (214, 162, 104), lx))
    cv.ellipse(248, 286, 28, 21, WOOD_DK)                  # handle knob
    # the lopsided loaf, leaning right, gradient crust
    def crust(x, y, lx, ly):
        t = max(0.0, min(1.0, (ly + 1) / 2))
        base = mix(CRUST_HI, CRUST, min(1.0, t * 1.6))
        return mix(base, CRUST_DK, max(0.0, t - 0.62) * 2.2)

    cv.ellipse(540, 152, 252, 122, crust, rot=-0.15)
    # lopsided crown bump, heavier on the sliding side
    cv.ellipse(668, 118, 128, 78, crust, rot=-0.28)
    # flour dusting on top, kept thin so the crust still reads
    cv.ellipse(492, 82, 118, 30, FLOUR, rot=-0.15)
    cv.ellipse(624, 70, 72, 22, FLOUR, rot=-0.15)
    flour_splat(cv, rng, 540, 96, 150, 22, rmax=9)
    # scoring slashes
    for sx, sy in [(420, 140), (534, 116), (644, 104)]:
        cv.arc(sx, sy, 54, 21, math.pi * 1.08, math.pi * 1.72, 8,
               (252, 224, 172))
    # crumbs escaping off the low edge
    for cx, cy, r in [(806, 300, 10), (838, 348, 8), (788, 384, 7),
                      (856, 410, 6), (820, 452, 5)]:
        cv.ellipse(cx, cy, r, r * 0.8, CRUST)
    # motion arcs showing the slide
    cv.arc(548, 168, 300, 168, -0.5, 0.15, 5, (255, 240, 210))
    cv.arc(548, 168, 330, 192, -0.42, 0.05, 4, (255, 240, 210))


def draw_robot(cv, rng):
    # raised arms first (behind head), out where the silhouette shows them
    cv.capsule(386, 676, 300, 300, 40, ENAMEL_SH)
    cv.capsule(386, 676, 300, 300, 32, ENAMEL)
    cv.capsule(646, 676, 736, 228, 40, ENAMEL_SH)
    cv.capsule(646, 676, 736, 228, 32, ENAMEL)
    cv.ellipse(312, 356, 38, 38, TEAL)                     # cuffs at wrists
    cv.ellipse(724, 282, 38, 38, TEAL)
    # mitten hands gripping the board ends
    cv.ellipse(300, 292, 42, 36, ENAMEL)
    cv.ellipse(738, 216, 42, 36, ENAMEL)
    for fx in (-19, 0, 19):
        cv.capsule(300 + fx, 266, 300 + fx, 290, 4, ENAMEL_SH)
        cv.capsule(738 + fx, 190, 738 + fx, 214, 4, ENAMEL_SH)
    flour_splat(cv, rng, 300, 292, 34, 10, rmax=9)
    flour_splat(cv, rng, 738, 216, 34, 10, rmax=9)

    # body + apron
    cv.rrect(372, 596, 652, 896, 70,
             lambda x, y, lx, ly: mix(ENAMEL, ENAMEL_SH, (y - 596) / 300))
    cv.rrect(404, 640, 620, 896, 46,
             lambda x, y, lx, ly: mix(TEAL, TEAL_DK, (y - 640) / 256))
    cv.capsule(448, 600, 448, 660, 13, TEAL_DK)            # apron straps
    cv.capsule(576, 600, 576, 660, 13, TEAL_DK)
    cv.rrect(462, 776, 562, 856, 18, TEAL_DK)              # pocket
    cv.rrect(474, 788, 550, 844, 12, TEAL)
    cv.ellipse(512, 700, 17, 17, CORAL)                    # chest button light
    cv.ellipse(506, 694, 6, 6, (255, 220, 200))
    flour_splat(cv, rng, 500, 780, 118, 20, rmax=13)       # apron flour
    flour_splat(cv, rng, 452, 676, 52, 10, rmax=10)
    # flour handprint on the apron
    cv.ellipse(574, 724, 19, 23, FLOUR)
    for fx, fy in [(-23, -25), (-8, -33), (8, -33), (23, -23)]:
        cv.ellipse(574 + fx, 724 + fy, 7, 12, FLOUR)

    # ear knobs
    cv.ellipse(330, 478, 30, 44, CORAL)
    cv.ellipse(694, 478, 30, 44, CORAL)
    cv.ellipse(330, 478, 15, 26, (255, 170, 150))
    cv.ellipse(694, 478, 15, 26, (255, 170, 150))

    # head shell
    cv.rrect(340, 336, 684, 612, 96,
             lambda x, y, lx, ly: mix(ENAMEL, ENAMEL_SH, (y - 336) / 276))
    # tilted chef hat, already losing the flour fight
    for hx, hy, hr in [(392, 310, 44), (448, 292, 52), (498, 316, 40)]:
        cv.ellipse(hx + 5, hy + 7, hr, hr * 0.82, (226, 206, 182))
    for hx, hy, hr in [(392, 306, 44), (448, 288, 52), (498, 312, 40)]:
        cv.ellipse(hx, hy, hr, hr * 0.82, FLOUR)
    cv.rrect(356, 320, 502, 362, 18, CORAL)
    flour_splat(cv, rng, 440, 300, 70, 12, rmax=10)

    # face screen
    cv.rrect(380, 378, 644, 566, 72,
             lambda x, y, lx, ly: mix(SCREEN_HI, SCREEN, (y - 378) / 188))
    # rosy cheeks
    cv.ellipse(428, 508, 30, 18, PINK)
    cv.ellipse(600, 508, 30, 18, PINK)
    # left eye: round, glowing, hopeful
    cv.ellipse(458, 462, 52, 52, (255, 170, 60))
    cv.ellipse(458, 462, 36, 36, AMBER)
    cv.ellipse(458, 462, 20, 20, AMBER_HI)
    cv.ellipse(446, 448, 9, 9, (255, 255, 246))
    # right eye: squinting shut with pride, still glowing
    cv.arc(578, 472, 44, 34, math.pi * 1.02, math.pi * 1.98, 13, (255, 170, 60))
    cv.arc(578, 472, 44, 34, math.pi * 1.05, math.pi * 1.95, 8, AMBER_HI)
    # proud open grin
    cv.arc(514, 496, 40, 32, math.pi * 0.1, math.pi * 0.9, 9, AMBER)
    cv.ellipse(514, 526, 19, 11, CORAL)
    # flour smears across the face
    flour_splat(cv, rng, 612, 404, 44, 16, rmax=13)
    flour_splat(cv, rng, 404, 548, 36, 12, rmax=11)
    cv.ellipse(640, 360, 40, 22, FLOUR)
    flour_splat(cv, rng, 620, 352, 60, 16, rmax=14)


def draw_counter(cv, rng):
    cv.rrect(-10, 884, 1034, 1034, 6,
             lambda x, y, lx, ly: mix(WOOD, WOOD_DK, (y - 884) / 140))
    cv.rrect(-10, 884, 1034, 912, 6, (206, 152, 98))
    # flour sack, left
    cv.rrect(96, 742, 238, 892, 34, (238, 224, 196))
    cv.rrect(96, 742, 238, 782, 20, (222, 200, 164))
    cv.ellipse(167, 748, 58, 20, FLOUR)
    for i in range(5):                                     # wheat mark
        wy = 806 + i * 15
        cv.capsule(167, wy + 12, 146, wy - 6, 5, (206, 160, 92))
        cv.capsule(167, wy + 12, 188, wy - 6, 5, (206, 160, 92))
    flour_splat(cv, rng, 167, 884, 90, 18, rmax=12)
    # mixing bowl, right
    cv.ellipse(856, 836, 104, 58, CORAL)
    cv.ellipse(856, 818, 104, 34, (255, 150, 132))
    cv.ellipse(856, 814, 88, 26, FLOUR)
    cv.capsule(920, 760, 884, 820, 9, WOOD)                # spoon handle
    flour_splat(cv, rng, 856, 884, 100, 16, rmax=12)
    # wooden sign on the counter front
    cv.rrect(238, 910, 786, 998, 20, (112, 70, 40))
    cv.rrect(250, 920, 774, 988, 14, (134, 86, 48))
    draw_text(cv, "LOAF ACHIEVED!", 512, 932, 6, (255, 236, 196))


def draw_scene(cfg):
    rng = random.Random(cfg["seed"])
    cv = Canvas(cfg["size"])
    draw_kitchen(cv, rng)
    draw_robot(cv, rng)
    draw_loaf_and_board(cv, rng)
    # hands re-grip over the board edge
    cv.ellipse(300, 288, 36, 28, ENAMEL)
    cv.ellipse(738, 212, 36, 28, ENAMEL)
    flour_splat(cv, rng, 300, 282, 30, 8, rmax=8)
    flour_splat(cv, rng, 738, 206, 30, 8, rmax=8)
    draw_counter(cv, rng)
    # low flour puffs near the counter + drifting specks + sparkles
    for px, py, pr in [(262, 856, 34), (772, 852, 30)]:
        cv.ellipse(px, py, pr, pr * 0.62, FLOUR)
        cv.ellipse(px + pr * 0.7, py + 6, pr * 0.6, pr * 0.42, FLOUR)
    for _ in range(90):
        cv.ellipse(rng.uniform(60, 964), rng.uniform(60, 880),
                   rng.uniform(2, 5), rng.uniform(2, 5), FLOUR)
    for sx, sy, sr in [(212, 150, 26), (856, 128, 30), (908, 268, 20),
                       (140, 520, 18)]:
        cv.star(sx, sy, sr, AMBER)
    return cv


def encode_png(cv):
    s = cv.size
    raw = bytearray()
    for y in range(s):
        raw.append(0)
        raw += cv.buf[y * s * 3:(y + 1) * s * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", s, s, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cfg = validate(CONFIG)
    png = encode_png(draw_scene(cfg))
    if len(png) > cfg["max_bytes"]:
        raise ValueError(f"PNG too large: {len(png)} bytes")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, cfg["out_name"]), "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
