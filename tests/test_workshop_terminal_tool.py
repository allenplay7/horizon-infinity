"""Offline tests for the Workshop terminal patch inputs."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools" / "workshop-terminal.py"))
INSTALL_JEI = TOOL["install_jei"]
AE2_PAYLOAD = TOOL["ae2_payload"]
SOURCE_HASH = TOOL["SOURCE_HASH"]
MAKE_DELTA = runpy.run_path(str(ROOT / "integrations" / "wasm" / "delta.py"))["make_delta"]


def bundle(payload):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("mod.wasm", payload)
        archive.writestr("assets/unchanged.txt", b"shared")
    return data.getvalue()


class WorkshopTerminalTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.project = root / "jei_hzn"
        self.integration = root / "integration"
        self.integration.mkdir()
        fixture = patch.dict(INSTALL_JEI.__globals__, TERMINAL=self.integration)
        fixture.start()
        self.addCleanup(fixture.stop)
        version = "0.10.12+foundry.17.2"
        self.entries = [
            {"path": "src/render.rs", "before": "before", "after": "after"},
            {"path": "horizon-mod.toml", "before": 'version = "stock"', "after": f'version = "{version}"'},
            {"path": "NOTICE", "before": "original", "after": "updated"},
        ]
        self.write_jei_patch()
        self.stock = {entry["path"]: (entry["before"] + "\n").encode() for entry in self.entries}
        self.expected = {entry["path"]: (entry["after"] + "\n").encode() for entry in self.entries}
        self.links = root / "shared"
        for tree, files in ((self.project, self.stock), (root / "expected", self.expected)):
            for name, contents in (files | {"untouched.txt": b"keep"}).items():
                path = tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
        for name in self.stock:
            link = self.links / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.hardlink_to(self.project / name)

        self.base = bundle(b"stock AE2")
        self.patched = bundle(b"patched AE2")
        (self.integration / "ae2.delta").write_bytes(MAKE_DELTA(self.base, self.patched)[0])
        self.pin = {
            "jei": {"original": SOURCE_HASH(self.project), "source": SOURCE_HASH(root / "expected"), "version": version},
            "ae2": {"original": sha256(self.base).hexdigest(), "sha256": sha256(self.patched).hexdigest(),
                    "delta_sha256": sha256((self.integration / "ae2.delta").read_bytes()).hexdigest()},
        }

    def write_jei_patch(self):
        (self.integration / "jei.json").write_text(json.dumps(self.entries), encoding="utf-8")

    def assert_stock(self):
        for name, original in self.stock.items():
            self.assertEqual((self.project / name).read_bytes(), original)
            self.assertTrue((self.project / name).samefile(self.links / name))

    def test_upgrade_uses_the_prior_jei_fragments_and_only_their_source(self):
        for entry in self.entries:
            entry["previous"] = entry["before"]
            entry["before"] = "earlier release"
        self.write_jei_patch()
        self.pin["jei"]["previous_source"] = self.pin["jei"]["original"]
        self.pin["jei"]["original"] = "not the previous source"
        with self.assertRaisesRegex(ValueError, "JEI source"):
            INSTALL_JEI(self.project, self.pin)
        TOOL["upgrade_jei"](self.project, self.pin)
        self.assertEqual(SOURCE_HASH(self.project), self.pin["jei"]["source"])
        for name, original in self.stock.items():
            self.assertEqual((self.links / name).read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "JEI source"):
            TOOL["upgrade_jei"](self.project, self.pin)

    def test_replaces_only_reviewed_files_and_preserves_links(self):
        INSTALL_JEI(self.project, self.pin)
        self.assertEqual(SOURCE_HASH(self.project), self.pin["jei"]["source"])
        self.assertEqual({p.relative_to(self.project).as_posix() for p in self.project.rglob("*") if p.is_file()},
                         set(self.expected) | {"untouched.txt"})
        for name, original in self.stock.items():
            self.assertEqual((self.project / name).read_bytes(), self.expected[name])
            self.assertEqual((self.links / name).read_bytes(), original)
            self.assertFalse((self.project / name).samefile(self.links / name))

    def test_rejects_original_or_final_digest_mismatch_without_changes(self):
        for field in ("original", "source"):
            with self.subTest(field=field):
                bad_pin = self.pin | {"jei": self.pin["jei"] | {field: "0" * 64}}
                with self.assertRaisesRegex(ValueError, "JEI source"):
                    INSTALL_JEI(self.project, bad_pin)
                self.assert_stock()

    def test_rejects_wrong_patch_fragment_without_changes(self):
        self.entries[2]["before"] = "absent"
        self.write_jei_patch()
        with self.assertRaisesRegex(ValueError, "Unexpected original fragment in NOTICE"):
            INSTALL_JEI(self.project, self.pin)
        self.assert_stock()

    def test_ae2_patch_matches_release_and_rejects_corruption(self):
        pin = json.loads((ROOT / "pack/workshop-terminal.json").read_bytes())["ae2"]
        delta = (ROOT / "integrations/terminal/ae2.delta").read_bytes()
        self.assertEqual(sha256(delta).hexdigest(), pin["delta_sha256"])
        (self.integration / "ae2.delta").write_bytes(b"truncated")
        with self.assertRaisesRegex(ValueError, "AE2 delta"):
            AE2_PAYLOAD(self.base, self.pin)

    def test_reconstructs_ae2_and_checks_both_pins(self):
        self.assertEqual(AE2_PAYLOAD(self.base, self.pin), self.patched)
        with self.assertRaisesRegex(ValueError, "Original AE2"):
            AE2_PAYLOAD(b"unexpected stock", self.pin)
        bad_pin = self.pin | {"ae2": self.pin["ae2"] | {"sha256": "0" * 64}}
        with self.assertRaisesRegex(ValueError, "Patched AE2"):
            AE2_PAYLOAD(self.base, bad_pin)


if __name__ == "__main__":
    unittest.main()
