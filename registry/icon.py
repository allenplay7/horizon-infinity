"""Draw the original Horizon Infinity icon on a 64-pixel grid and scale it to PNG."""

import math
from pathlib import Path
import struct
import zlib


SIZE = 64
SCALE = 4


def mix(first, second, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(first, second))


def vertical(stops, level):
    for (start, first), (finish, second) in zip(stops, stops[1:]):
        if level <= finish:
            return mix(first, second, (level - start) / (finish - start))
    return stops[-1][1]


def put(x, y, color):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        pixels[y][x] = color


def polygon(points, color):
    edges = tuple(zip(points, points[1:] + points[:1]))
    for y in range(max(0, min(y for _, y in points)), min(SIZE, max(y for _, y in points) + 1)):
        scan = y + 0.5
        crossings = sorted(
            x1 + (x2 - x1) * (scan - y1) / (y2 - y1)
            for (x1, y1), (x2, y2) in edges
            if min(y1, y2) <= scan < max(y1, y2)
        )
        for left, right in zip(crossings[::2], crossings[1::2]):
            for x in range(max(0, math.ceil(left - 0.5)), min(SIZE, math.ceil(right - 0.5))):
                put(x, y, color)


def mountains(ridge, color):
    polygon(ridge + [(64, 64), (0, 64)], color)


def draw_sky():
    sky = [(0, (11, 17, 40)), (22, (24, 31, 64)), (39, (66, 46, 84)),
           (46, (138, 68, 96)), (51, (213, 99, 104)), (63, (213, 99, 104))]
    for y in range(SIZE):
        for x in range(SIZE):
            base = vertical(sky, y)
            glow = max(0, 1 - math.hypot((x - 31.5) / 29, (y - 45) / 22)) ** 2
            pixels[y][x] = mix(base, (235, 103, 94), glow / 3)

    stars = [(5, 14), (8, 8), (10, 24), (16, 11), (21, 7), (25, 13), (28, 18),
             (33, 8), (38, 15), (43, 9), (48, 14), (53, 7), (57, 12), (59, 24)]
    for x, y in stars:
        put(x, y, (109, 121, 163))
    for x, y in [(13, 15), (46, 6), (55, 17)]:
        for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            put(x + dx, y + dy, (77, 91, 131))
        put(x, y, (204, 203, 216))

    for y in range(35, 58):
        tone = vertical([(35, (255, 233, 167)), (40, (255, 211, 138)),
                         (49, (255, 150, 107)), (57, (220, 100, 105))], y)
        for x in range(20, 44):
            if (x - 31.5) ** 2 + (y - 46.5) ** 2 <= 11.5 ** 2:
                band = mix(tone, (233, 123, 107), 0.18) if y in (48, 51, 54) else tone
                put(x, y, band)


def draw_landscape():
    mountains([(0, 39), (5, 36), (10, 39), (13, 36), (18, 39), (22, 41), (27, 49),
               (33, 51), (38, 47), (44, 42), (49, 36), (53, 39), (58, 35), (64, 39)], (85, 76, 120))
    polygon([(3, 37), (5, 36), (10, 39), (13, 36), (18, 39), (20, 44), (11, 42)], (110, 92, 136))
    polygon([(44, 42), (49, 36), (51, 42), (58, 35), (62, 38), (58, 41), (52, 43)], (108, 88, 131))

    mountains([(0, 47), (7, 41), (12, 43), (17, 39), (25, 46), (30, 50), (34, 51),
               (40, 47), (45, 46), (51, 41), (53, 43), (58, 40), (64, 44)], (49, 64, 108))
    polygon([(7, 41), (12, 43), (17, 39), (25, 46), (22, 47), (18, 44), (14, 46)], (68, 90, 137))
    polygon([(40, 47), (45, 46), (51, 41), (53, 43), (58, 40), (60, 42), (54, 47), (49, 46)], (67, 84, 129))

    mountains([(0, 47), (5, 48), (8, 46), (14, 50), (20, 49), (26, 53), (34, 54),
               (41, 52), (48, 52), (55, 46), (59, 47), (64, 45)], (29, 51, 90))
    polygon([(24, 52), (34, 53), (42, 51), (45, 52), (40, 54), (34, 55), (28, 54)], (125, 92, 127))
    polygon([(30, 54), (38, 54), (35, 56), (28, 56)], (67, 79, 117))
    polygon([(26, 57), (33, 57), (35, 58), (25, 58)], (66, 85, 119))
    polygon([(20, 60), (26, 59), (37, 60), (38, 62), (17, 62)], (46, 67, 104))

    mountains([(0, 54), (7, 52), (12, 53), (15, 56), (22, 55), (24, 57), (17, 60),
               (13, 64), (47, 64), (44, 58), (40, 56), (46, 56), (50, 53), (56, 54),
               (61, 51), (64, 52)], (15, 31, 62))
    polygon([(0, 54), (7, 52), (12, 53), (14, 55), (8, 54), (3, 56), (0, 56)], (21, 44, 79))
    polygon([(44, 58), (46, 56), (50, 53), (56, 54), (61, 51), (64, 52), (61, 53),
             (56, 57), (51, 56), (48, 59)], (21, 42, 76))


def curve(start, end):
    return [(31.5 + 23 * math.sin(t), 24.5 + 17 * math.sin(t) * math.cos(t))
            for n in range(start, end + 1) for t in [n * math.pi / 180]]


def stroke(path, palette, radius, offset=0):
    for y in range(10, 40):
        for x in range(4, 60):
            distance, center_y = min(((x - px) ** 2 + (y - py - offset) ** 2, py + offset)
                                     for px, py in path)
            if distance <= radius ** 2:
                level = min(1, max(0, (y - center_y + radius) / (2 * radius)))
                put(x, y, vertical(palette, level))


def draw_infinity():
    full = curve(0, 360)
    stroke(full, [(0, (15, 26, 51)), (1, (13, 25, 50))], 4.8, 1)
    gold = [(0, (255, 247, 183)), (0.22, (255, 223, 130)), (0.65, (251, 182, 66)), (1, (197, 107, 44))]
    jade = [(0, (192, 255, 239)), (0.22, (126, 246, 218)), (0.65, (54, 203, 182)), (1, (25, 131, 135))]
    stroke(curve(180, 360), gold, 3.35)
    stroke(curve(0, 180), jade, 3.35)

    # Shade the lower strand at the crossover, then draw the upper strand across it.
    crossed = curve(169, 191)
    stroke(crossed, [(0, (29, 45, 66)), (1, (29, 45, 66))], 3.9, 1)
    stroke(curve(154, 180), jade, 3.35)
    stroke(curve(180, 206), gold, 3.35)


def png_chunk(name, data):
    crc = zlib.crc32(name + data)
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", crc)


def write_png(path):
    side = SIZE * SCALE
    raw = b"".join((b"\0" + b"".join(bytes(color) * SCALE for color in row)) * SCALE for row in pixels)
    header = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) +
                     png_chunk(b"IDAT", zlib.compress(raw, level=9)) + png_chunk(b"IEND", b""))


pixels = [[(0, 0, 0)] * SIZE for _ in range(SIZE)]
if __name__ == "__main__":
    draw_sky()
    draw_landscape()
    draw_infinity()
    write_png(Path(__file__).with_name("horizon_infinity.png"))
