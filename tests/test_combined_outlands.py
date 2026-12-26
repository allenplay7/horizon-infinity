"""Verify Outlands staging with small offline profiles."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / "tools/stage-combined.py"))
GLOBALS = STAGE["add_outlands"].__globals__
FRONTIER = STAGE["tool"]("build-frontier")


class CombinedOutlandsTests(unittest.TestCase):
    def test_locked_side_counts_and_capstone_checksum(self):
        pins = STAGE["outlands_pins"]()
        self.assertEqual(len(STAGE["outlands_for_side"](pins, "client")), 8)
        self.assertEqual(len(STAGE["outlands_for_side"](pins, "server")), 4)
        self.assertIn("librarian_filter", STAGE["outlands_for_side"](pins, "client"))
        self.assertIn("librarian_filter", STAGE["outlands_for_side"](pins, "server"))
        self.assertEqual(STAGE["digest"](ROOT / STAGE["CAPSTONE_PATH"]), STAGE["CAPSTONE_HASH"])

    def test_outlands_implies_workshop_and_native_viewer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prepare = Mock(side_effect=ValueError("stop after preflight"))
            with patch.dict(GLOBALS, {
                "tool": Mock(return_value={"FIT": {"load_sdk": Mock()}}),
                "archives": Mock(), "prepare": prepare,
            }):
                with self.assertRaisesRegex(ValueError, "stop after preflight"):
                    STAGE["stage"](root / "new", root / "sdk", outlands=True)
            self.assertEqual(prepare.call_args.kwargs, {"workshop": True, "foundry_jei": True, "outlands": True})
            self.assertFalse((root / "new").exists())

    def test_archive_side_dependencies_conflicts_and_filenames(self):
        with tempfile.TemporaryDirectory() as directory:
            self.exercise_stage(Path(directory))

    def exercise_stage(self, root):
        homes = [(side, root / side) for side in ("server", "client")]
        inputs = root / "inputs"
        inputs.mkdir()
        for _, home in homes:
            (home / "horizon-mods").mkdir(parents=True)
            (home / "horizon-mods.txt").write_text("mod.base:true\n", encoding="utf8")

        def write_archive(path, key, side, extra="", wasm=False):
            binary = b"\x00asm\x01\x00\x00\x00"
            wasm_hash = hashlib.sha512(binary).hexdigest()
            usage = b'{"schema":1,"made_for":"test","entries":[{"id":"type:Proof","hash":"proof"}]}'
            with ZipFile(path, "w") as archive:
                manifest = f'id="{key}"\nversion="0.1.0"\napi="0.2"\nside="{side}"\n'
                if wasm:
                    manifest += f'[wasm]\nsha512="{wasm_hash}"\n'
                    archive.writestr("mod.wasm", binary)
                    archive.writestr("uses.json", usage)
                archive.writestr("horizon-mod.toml", manifest + extra)
            pin = {"api": "0.2", "version": "0.1.0", "side": side, "file": path.name,
                   "kind": "wasm", "game": "26.4.1", "size": path.stat().st_size,
                   "sha256": STAGE["digest"](path), "sdk": "test", "wasm_sha512": wasm_hash,
                   "uses_sha256": hashlib.sha256(usage).hexdigest(),
                   "url": f"https://github.com/horizon-rust/horizon-mods/releases/download/{key}-0.1.0/{path.name}"}
            return pin

        capstone = root / "capstone.hmod"
        write_archive(capstone, STAGE["CAPSTONE"], "both", '[dependencies]\nbase="=0.1.0"\n')
        pins = {
            "solo": write_archive(inputs / "solo.hmod", "solo", "server", wasm=True),
            "desktop": write_archive(inputs / "desktop.hmod", "desktop", "client", wasm=True),
        }
        for _, home in homes:
            write_archive(home / "horizon-mods/base.hmod", "base", "both")
        load_sdk = Mock(side_effect=[{"loads": {"sdks": [], "unused_calls": True}},
                                    {"id": "type:Proof", "hash": "proof"}] * 6)
        frontier = FRONTIER | {"load_sdk": load_sdk, "check_registry": Mock()}
        tools = {"build-frontier": frontier, "stage-harvest": STAGE["tool"]("stage-harvest")}
        lock = {"horizon": "test", "sdk_files": {"calls.json": {}, "surface.json": {}}}
        read = lambda file: lock if file.endswith("outlands.json") else dict.fromkeys(pins)
        with patch.dict(GLOBALS, {"ROOT": root, "tool": tools.__getitem__, "read": read,
                                  "outlands_pins": lambda: pins.copy(), "CAPSTONE_PATH": capstone.name,
                                  "CAPSTONE_HASH": STAGE["digest"](capstone)}):
            original = (inputs / "solo.hmod").read_bytes()
            (inputs / "solo.hmod").write_bytes(original + b"changed")
            with self.assertRaisesRegex(ValueError, "archive size differs"):
                STAGE["add_outlands"](homes, root / "native", inputs, root)
            (inputs / "solo.hmod").write_bytes(original)
            base = root / "server/horizon-mods/base.hmod"
            write_archive(base, "base", "client")
            with self.assertRaisesRegex(ValueError, "requires base"):
                STAGE["add_outlands"](homes, root / "native", inputs, root)
            write_archive(base, "base", "both", f'[incompatible]\n{STAGE["CAPSTONE"]}="=0.1.0"\n')
            with self.assertRaisesRegex(ValueError, "Conflicting mods"):
                STAGE["add_outlands"](homes, root / "native", inputs, root)
            write_archive(base, "base", "both")
            write_archive(root / "client/horizon-mods/solo.hmod", "different", "both")
            with self.assertRaisesRegex(ValueError, "Duplicate archive filename"):
                STAGE["add_outlands"](homes, root / "native", inputs, root)
            (root / "client/horizon-mods/solo.hmod").unlink()
            STAGE["add_outlands"](homes, root / "native", inputs, root)
        self.assertFalse((root / "server/horizon-mods/desktop.hmod").exists())
        for _, home in homes:
            self.assertTrue((home / "horizon-mods/solo.hmod").samefile(inputs / "solo.hmod"))
            self.assertTrue((home / "horizon-mods/capstone.hmod").samefile(capstone))
        self.assertIn("mod.desktop:true", (root / "client/horizon-mods.txt").read_text("utf8"))


if __name__ == "__main__":
    unittest.main()
