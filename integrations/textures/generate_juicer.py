"""Draw the original Horizon Infinity Juicer atlas using only Python's standard library."""
from pathlib import Path
import struct
import zlib


SIZE = 256
PANEL_W, PANEL_H = 176, 166
pixels = bytearray(SIZE * SIZE * 4)


def rgba(color):
    return bytes.fromhex(color.lstrip("#")) + b"\xff"


def rect(left, top, right, bottom, color):
    """Paint a half-open rectangle without filtering or antialiasing."""
    color = rgba(color)
    for y in range(top, bottom):
        start = (y * SIZE + left) * 4
        pixels[start:start + (right - left) * 4] = color * (right - left)


def draw_pixels(x, y, rows, palette):
    for yy, row in enumerate(rows, y):
        for xx, letter in enumerate(row, x):
            if letter != ".":
                rect(xx, yy, xx + 1, yy + 1, palette[letter])


# Outer one-pixel silhouette with cut corners, and a three-step carved cream frame.
rect(2, 0, PANEL_W - 2, PANEL_H, "5e4738")
rect(0, 2, PANEL_W, PANEL_H - 2, "5e4738")
rect(2, 2, 174, 164, "bd996d")
rect(2, 2, 174, 3, "fff3d5")
rect(2, 3, 3, 163, "fff3d5")
rect(3, 163, 174, 164, "8d694e")
rect(173, 3, 174, 163, "8d694e")
rect(4, 4, 172, 162, "e8d2a7")
rect(5, 5, 171, 161, "f6e8c7")
rect(5, 5, 171, 20, "faefd7")
rect(5, 21, 171, 76, "f5e5c4")
rect(5, 77, 171, 161, "f2dfbb")
# Keep the title at (8,6) and inventory label around (8,72) free of artwork.
rect(9, 19, 167, 20, "ead4aa")
rect(9, 20, 167, 21, "fff2d4")
rect(5, 77, 171, 79, "f6e6c8")
rect(7, 139, 169, 140, "e4cba2")


def well(x, y, output=False):
    """Frame a 16×16 native item area with a recessed, neutral stone well."""
    edge = "664b3c" if output else "55453f"
    light = "fff0c6" if output else "ffedd0"
    rect(x - 1, y - 1, x + 17, y + 17, edge)
    rect(x, y, x + 16, y + 16, "7e6b5e" if output else "78675f")
    rect(x, y, x + 16, y + 1, "695447")
    rect(x, y + 1, x + 1, y + 16, "695447")
    rect(x, y + 15, x + 16, y + 16, "88776b")
    rect(x + 16, y, x + 17, y + 17, light)
    rect(x, y + 16, x + 16, y + 17, light)


# The Juicer indices are 0, 1, 2, hidden 3, and output 4.
for x, y in [(48, 25), (48, 43), (80, 60)]:
    well(x, y)
rect(113, 57, 135, 79, "ac7647")
rect(114, 58, 134, 78, "e8bc77")
well(116, 60, output=True)
for row in (84, 102, 120, 142):
    for column in range(9):
        well(8 + 18 * column, row)

# An original picture of fruit and two leaves, kept outside the live slot geometry.
draw_pixels(17, 39, (
    "..........gg.",
    ".........gLGg",
    "......s.gLGg.",
    ".....ssgggg..",
    "..ooossooo...",
    ".oHh++++++o..",
    "ohhh+++++++o.",
    "ohh++++++++o.",
    "o++++++++aao.",
    ".o+++++aaaao.",
    "..ooaaaaaoo..",
    "....ooooo....",
), {
    "g": "526641", "G": "71955a", "L": "9bb569", "s": "734b34",
    "o": "985536", "H": "ffe5a0", "h": "f4bc62", "+": "e8a54d", "a": "c9793b",
})
draw_pixels(146, 42, (
    "...........g.",
    ".......ggggGg",
    "......glGGgg.",
    ".....glGgg...",
    "ggg.gggg.....",
    "gLGgg........",
    ".gLGg........",
    "..ggg........",
), {"g": "53683e", "G": "78965b", "L": "b4c479", "l": "94a961"})

# Pixel arrow cutout. The native draw crops the amber variant from the left as it fills.
# The bottom coordinate is exclusive, and both copies occupy exactly 22×17 pixels.
shaft = ((0, 6, 14, 11),)
head_spans = ((13, 1, 15, 2), (13, 2, 16, 3), (13, 3, 17, 4), (13, 4, 18, 5),
              (13, 5, 19, 6), (13, 6, 20, 7), (13, 7, 21, 8), (13, 8, 22, 9),
              (13, 9, 21, 10), (13, 10, 20, 11), (13, 11, 19, 12),
              (13, 12, 18, 13), (13, 13, 17, 14), (13, 14, 16, 15), (13, 15, 15, 16))


def arrow(x, y, edge, top, fill, low):
    for left, upper, right, bottom in (*shaft, *head_spans):
        rect(x + left, y + upper, x + right, y + bottom, edge)
    rect(x + 1, y + 7, x + 14, y + 8, top)
    rect(x + 1, y + 8, x + 19, y + 9, fill)
    rect(x + 1, y + 9, x + 18, y + 10, low)
    for yy, right in ((4, 15), (5, 16), (6, 17), (7, 18)):
        rect(x + 14, y + yy, x + right, y + yy + 1, top)
    for yy, right in ((10, 17), (11, 16), (12, 15)):
        rect(x + 14, y + yy, x + right, y + yy + 1, low)


arrow(79, 35, "98836d", "d4c0a4", "ceba9e", "b3a087")
arrow(177, 0, "774324", "ffda7c", "ffb935", "df8726")


def png_chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload)))


header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
lines = b"".join(b"\0" + pixels[y * SIZE * 4:(y + 1) * SIZE * 4] for y in range(SIZE))
png = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header)
       + png_chunk(b"IDAT", zlib.compress(lines, 9)) + png_chunk(b"IEND", b""))
if __name__ == "__main__":
    Path(__file__).with_name("juicer_gui.png").write_bytes(png)
