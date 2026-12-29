"""Check a saved Max client session for one tooltip provider and one JEI build.

Read-only. Supply the client console output and optionally the two horizon-ctl
captures before and after toggling the default HUD while targeting a block.
"""
import argparse
from hashlib import sha256, sha512
import json
from pathlib import Path
import re
import runpy
import struct
import tomllib
from zipfile import BadZipFile, ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
PNG = runpy.run_path(str(ROOT / "integrations/textures/build-elevator-textures.py"))
JADE = "jade_horizon"
WAILA = "gearbox_waila"
JEI = "jei_horizon"
NATIVE_JEI = "jei_hzn"
TOOLTIPS = {JADE, WAILA, "waila", "jade_port"}
TOGGLES = {JADE: "key.keyboard.keypad.0", WAILA: "key.keyboard.k"}
PINS = {
    (JADE, "0.1.4"): "d6b2738f4410564941aff263f8f552b2fa22805f3bb45051a0bb5a5da84520ad",
    (JEI, "0.5.0"): "588612bdddc31559874a7185d1e8307321382437adbe104dd18fa4c557dd306b",
    (JEI, "0.5.0+infinity.5"): "1182e43cb01f5b85d0589c141277bdaaa9542f3d310e737b8c6b8e41a12ca17b",
    (WAILA, "0.1.2"): "ad998b0afea03431dbd790be7f36f410114f1e8811b587e3cd27ab7afc790c17",
    (WAILA, "0.1.2+infinity.1"): "24c999bf13afd0d300a8085770c9540d869a2aabfe488ec0c7df9af519f0b284",
}


def providers(enabled, expected):
    if enabled.keys() & TOOLTIPS != {expected} or enabled[expected] != "both":
        raise ValueError(f"Expected only {expected} as the active block tooltip provider")
    viewers = enabled.keys() & {JEI, NATIVE_JEI, "loi"}
    if viewers not in ({JEI}, {NATIVE_JEI}):
        raise ValueError("Expected exactly one JEI provider and no other recipe viewer")
    return next(iter(viewers))


def verify_archive(path, expected):
    with ZipFile(path) as archive:
        m = tomllib.loads(archive.read("horizon-mod.toml").decode())
        key, version = m["id"], m["version"]
        if (key != expected or sha256(path.read_bytes()).hexdigest() != PINS.get((key, version))
                or m["api"] != "0.2" or m["side"] != "both" or m.get("native")):
            raise ValueError(f"Unreviewed package for {expected}")
        wasm = archive.read("mod.wasm")
        if sha512(wasm).hexdigest() != m["wasm"]["sha512"]:
            raise ValueError(f"Module differs from {key} manifest")
        if key in TOGGLES and TOGGLES[key].encode() not in wasm:
            raise ValueError(f"Unexpected hotkey for {key}")
        return version


def session_cache(home, log):
    keys = re.findall(r"content from \d+ mod\(s\) in .*[/\\]mod-content[/\\]([0-9a-f]{16})$", log, re.M)
    if len(keys) != 1 or "Horizon: first frame" not in log:
        raise ValueError("Expected one client launch with a rendered frame")
    if re.search(r"(?im)^(?:Horizon: )?wasm mod \S+ refused:", log):
        raise ValueError("Client refused a WASM module")
    if re.search(r"(?im)^.*(?:jade_horizon|gearbox_waila|jei_h(?:orizon|zn)|wasm).*"
                 r"(?:trapped|timed out|not loaded|stopped (?:its )?group|epoch deadline|failed to load)", log):
        raise ValueError("Review mod load or execution errors in the client log")
    return home / ".horizon-cache/mod-content" / keys[0]


def session(home, log, expected=JADE):
    cache = session_cache(home, log)
    enabled = json.loads((cache / "horizon-enabled-mods.json").read_bytes())
    viewer = providers(enabled, expected)
    flags = (home / "horizon-mods.txt").read_text(encoding="utf-8-sig").splitlines()
    need = {expected, viewer} - {NATIVE_JEI}
    found = {}
    for path in (home / "horizon-mods").glob("*.hmod"):
        with ZipFile(path) as z:
            key = tomllib.loads(z.read("horizon-mod.toml").decode())["id"]
        if key in need:
            prefix = f"mod.{key}:"
            if key in found or [s for s in flags if s.startswith(prefix)] != [prefix + "true"]:
                raise ValueError(f"Duplicate or disabled {key}")
            found[key] = verify_archive(path, key)
    if found.keys() != need:
        raise ValueError(f"Missing enabled packages: {sorted(need - found.keys())}")
    return dict(enabled_mods=len(enabled), tooltip=expected, toggle=TOGGLES[expected],
                recipe_viewer=viewer, verified_wasm_archives=found)


def upper_center(path):
    """Read an RGB or RGBA screenshot's top center without external packages."""
    chunks = PNG["chunks"](path.read_bytes())
    width, height, depth, kind, comp, filt, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
    if (depth != 8 or kind not in (2, 6) or comp or filt or interlace
            or not 320 <= width <= 4096 or not 180 <= height <= 2304):
        raise ValueError("Expected a non-interlaced RGB8 or RGBA8 client screenshot")
    channels = 3 if kind == 2 else 4
    stride = width * channels
    size = (stride + 1) * height
    decoder = zlib.decompressobj()
    raw = decoder.decompress(b"".join(data for kind, data in chunks if kind == b"IDAT"), size + 1)
    if len(raw) != size or not decoder.eof or decoder.unused_data:
        raise ValueError("Unexpected screenshot data length")
    previous = bytes(stride)
    pixels = []
    for y in range(height // 3):
        offset = y * (stride + 1)
        method = raw[offset]
        if method > 4:
            raise ValueError("Invalid PNG filter")
        row = bytearray(raw[offset + 1:offset + stride + 1])
        if method:
            for i, x in enumerate(row):
                a = row[i - channels] if i >= channels else 0
                b = previous[i]
                c = previous[i - channels] if i >= channels else 0
                pred = PNG["paeth"](a, b, c) if method == 4 else (0, a, b, (a + b) // 2)[method]
                row[i] = (x + pred) & 255
        previous = row
        pixels.extend(tuple(row[i:i + 3]) for i in range(width // 4 * channels, 3 * width // 4 * channels, channels))
    return (width, height), pixels


def toggle_evidence(shown, hidden):
    """Look for default white title and blue mod text disappearing over a dark panel."""
    size, before = upper_center(shown)
    other, after = upper_center(hidden)
    if size != other:
        raise ValueError("Screenshot dimensions differ")
    white = blue = panel = 0
    for (r, g, b), (u, v, w) in zip(before, after):
        if max(abs(r - u), abs(g - v), abs(b - w)) < 40:
            continue
        white += min(r, g, b) >= 238
        blue += b > 230 and 60 <= r <= 120 and 60 <= g <= 120
        panel += max(r, g, b) < 64
    if white < 25 or blue < 25 or panel < 350:
        raise ValueError(f"No clear default tooltip toggle: title {white}, mod name {blue}, panel {panel}")
    return dict(size=size, title_pixels=white, mod_name_pixels=blue, panel_pixels=panel)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("--waila", action="store_true", help="Check the older GearBox WAILA build instead of Jade")
    parser.add_argument("--toggle", nargs=2, metavar=("SHOWN", "HIDDEN"), type=Path,
                        help="Same view before and after the provider's default hotkey")
    args = parser.parse_args()
    try:
        result = session(args.home, args.log.read_text(encoding="utf-8-sig"), WAILA if args.waila else JADE)
        if args.toggle:
            result["tooltip_difference"] = toggle_evidence(*args.toggle)
        print(json.dumps(result, indent=2))
    except (OSError, KeyError, ValueError, BadZipFile, zlib.error, struct.error) as exc:
        parser.error(str(exc))
