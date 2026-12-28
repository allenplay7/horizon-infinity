"""Offline checks for distinct Jade and GearBox WAILA profiles."""
from hashlib import sha256, sha512
import json
from pathlib import Path
import runpy
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_jade.py"))
JADE, WAILA, JEI, NATIVE = (TOOL[k] for k in ("JADE", "WAILA", "JEI", "NATIVE_JEI"))


class JadeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def test_jade_and_waila_are_distinct_and_only_one_viewer_can_load(self):
        self.assertEqual(TOOL["providers"]({JADE: "both", JEI: "both"}, JADE), JEI)
        self.assertEqual(TOOL["providers"]({WAILA: "both", NATIVE: "both"}, WAILA), NATIVE)
        for keys in ((WAILA, JEI), (JADE, WAILA, JEI), (JADE, "jade_port", JEI),
                     (JADE, "waila", JEI), (JADE, NATIVE, JEI), (JADE, JEI, "loi"), (JADE,), (JEI,)):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                TOOL["providers"](dict.fromkeys(keys, "both"), JADE)

    def test_active_session_checks_the_actual_cached_ids_flags_and_file_pin(self):
        cache = self.home / ".horizon-cache/mod-content/1234567890abcdef"
        cache.mkdir(parents=True)
        enabled = cache / "horizon-enabled-mods.json"
        enabled.write_bytes(json.dumps({JADE: "both", NATIVE: "both"}).encode())
        flags = self.home / "horizon-mods.txt"
        flags.write_text(f"mod.{JADE}:true\n", encoding="utf8")
        package = self.home / "horizon-mods/jade_horizon.hmod"
        package.parent.mkdir()
        wasm = b"test-only key.keyboard.keypad.0"
        with ZipFile(package, "w") as z:
            z.writestr("horizon-mod.toml", 'id="jade_horizon"\nversion="fixture"\napi="0.2"\nside="both"\n'
                       f'[wasm]\nsha512="{sha512(wasm).hexdigest()}"\n')
            z.writestr("mod.wasm", wasm)
        log = ("Horizon: content from 3 mod(s) in /some/run/.horizon-cache/mod-content/1234567890abcdef\n"
               "Horizon: first frame after 300ms\n")
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            TOOL["session"](self.home, log)
        with patch.dict(TOOL["PINS"], {(JADE, "fixture"): sha256(package.read_bytes()).hexdigest()}):
            proof = TOOL["session"](self.home, log)
            self.assertEqual(proof["enabled_mods"], 2)
            self.assertEqual(proof["toggle"], "key.keyboard.keypad.0")
            for invalid in (log * 2, log.splitlines()[0], log + "wasm mod jade_horizon trapped",
                            log + "wasm mod libjei_horizon.so stopped its group: Hook, depth 1"):
                with self.assertRaises(ValueError):
                    TOOL["session"](self.home, invalid)
            flags.write_text(f"mod.{JADE}:true\nmod.{JADE}:false\n", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Duplicate or disabled"):
                TOOL["session"](self.home, log)

    def frame(self, name, *, panel, rgba=False):
        png = TOOL["PNG"]
        alpha = b"\xff" if rgba else b""
        bg = b"\x90\x90\x90" + alpha
        rows = []
        for y in range(180):
            row = bg * 320
            if panel and 4 <= y < 24:
                label = (b"\xff\xff\xff" if y < 14 else b"\x55\x55\xff") + alpha
                row = bg * 120 + (b"\x10\x00\x10" + alpha) * 60 + label * 20 + bg * 120
            rows.append(b"\x00" + row)
        header = struct.pack(">IIBBBBB", 320, 180, 8, 6 if rgba else 2, 0, 0, 0)
        file = self.home / name
        file.write_bytes(png["PNG"] + png["chunk"](b"IHDR", header) +
                         png["chunk"](b"IDAT", zlib.compress(b"".join(rows))) + png["chunk"](b"IEND", b""))
        return file

    def test_default_tooltip_disappears_and_identical_frames_are_rejected(self):
        visible = self.frame("on.png", panel=True, rgba=True)
        hidden = self.frame("off.png", panel=False)
        report = TOOL["toggle_evidence"](visible, hidden)
        self.assertEqual(report["title_pixels"], 200)
        self.assertEqual(report["mod_name_pixels"], 200)
        self.assertEqual(report["panel_pixels"], 1200)
        for a, b in ((visible, visible), (hidden, hidden), (hidden, visible)):
            with self.assertRaisesRegex(ValueError, "No clear default tooltip"):
                TOOL["toggle_evidence"](a, b)
        hidden.write_bytes(hidden.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            TOOL["toggle_evidence"](visible, hidden)
