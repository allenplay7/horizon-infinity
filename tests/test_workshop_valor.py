"""Offline Workshop Vast Star repack and publication checks."""

import hashlib
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/workshop-valor.py"))
COMPACT = TOOL["COMPACT"]
MATERIALIZE = TOOL["materialize"]
VALOR = TOOL["VALOR_PATH"]


def make_zip(path, entries):
    with ZipFile(path, "w") as archive:
        for name, payload in entries.items():
            archive.writestr(ZipInfo(name), payload)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class WorkshopValorTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.stock = self.root / COMPACT["CATALOG"]["vaststar"]["file"]
        self.overlay = self.root / COMPACT["NAME"]
        self.canonical = json.dumps(COMPACT["VALOR"], sort_keys=True).encode()
        self.original = {"LICENSE": b"MIT license fixture", "horizon-mod.toml": b"id='vaststar'",
                         "assets/": b"", VALOR: b'{"original": true}'}
        self.original.update({f"assets/fixture_{index}": bytes([index]) for index in range(72)})
        make_zip(self.stock, self.original)
        make_zip(self.overlay, {"pack.mcmeta": b"{}", VALOR: self.canonical})

    def fixture_pins(self):
        return patch.dict(COMPACT, {"CATALOG": {"vaststar": {"file": self.stock.name, "sha256": digest(self.stock)}},
                                    "READ": lambda _: {"world_overlay_sha256": digest(self.overlay)}})

    def link_pair(self, name, stock=None, overlay=None):
        trial = self.root / name
        world = COMPACT["COMBINED"]["WORLD"]
        for side, world_path in (("client", trial / "client/saves" / world), ("server", trial / "server" / world)):
            mods = trial / side / "horizon-mods"
            mods.mkdir(parents=True)
            (mods / self.stock.name).hardlink_to(stock or self.stock)
            packs = world_path / "datapacks"
            packs.mkdir(parents=True)
            (packs / self.overlay.name).hardlink_to(overlay or self.overlay)
        return trial

    def copies(self, trial):
        return tuple(trial / side / "horizon-mods" / self.stock.name for side in ("client", "server"))

    def test_repack_changes_only_valor_and_is_deterministic(self):
        stock = digest(self.stock)
        first, second = (self.link_pair(name) for name in ("first", "second"))
        with self.fixture_pins():
            rewritten = MATERIALIZE(first)
            self.assertEqual(rewritten, MATERIALIZE(second))
        client, server = self.copies(first)
        self.assertTrue(client.samefile(server))
        self.assertEqual(digest(client), rewritten)
        self.assertEqual(digest(self.stock), stock)
        self.assertFalse(client.samefile(self.stock))
        with ZipFile(server) as archive:
            self.assertEqual(archive.namelist(), sorted(self.original))
            self.assertTrue(all(entry.compress_type == ZIP_STORED for entry in archive.infolist()))
            self.assertEqual({name: archive.read(name) for name in archive.namelist()},
                             self.original | {VALOR: self.canonical})

    def test_refuses_noncanonical_overlay_and_initialized_world(self):
        make_zip(self.overlay, {"pack.mcmeta": b"{}", VALOR: b"{}"})
        trial = self.link_pair("bad-recipe")
        with self.fixture_pins(), self.assertRaisesRegex(ValueError, "canonical replacement"):
            MATERIALIZE(trial)
        make_zip(self.overlay, {"pack.mcmeta": b"{}", VALOR: self.canonical})
        trial = self.link_pair("started")
        (trial / "server" / COMPACT["COMBINED"]["WORLD"] / "level.dat").touch()
        with self.fixture_pins(), self.assertRaisesRegex(ValueError, "uninitialized Workshop world"):
            MATERIALIZE(trial)

    def test_both_stock_archives_and_both_world_pins_are_checked(self):
        for entry in (Path("server/horizon-mods") / self.stock.name,
                      Path("client/saves") / COMPACT["COMBINED"]["WORLD"] / "datapacks" / self.overlay.name):
            with self.subTest(entry=entry):
                trial = self.link_pair(f"bad-{entry.suffix[1:]}")
                bad = trial / entry
                bad.unlink()
                bad.write_bytes(b"wrong package")
                with self.fixture_pins(), self.assertRaisesRegex(ValueError, "reviewed Workshop input"):
                    MATERIALIZE(trial)
                self.assertTrue(self.copies(trial)[0].samefile(self.stock))

    def test_rollback_keeps_original_links_on_injected_server_failure(self):
        trial = self.link_pair("rollback")
        client, server = self.copies(trial)
        link = Path.hardlink_to

        def fail(path, target):
            if path == server and target.name == server.name:
                self.assertFalse(client.samefile(self.stock))
                raise OSError("injected final link failure")
            link(path, target)

        with self.fixture_pins(), patch.object(Path, "hardlink_to", fail):
            with self.assertRaisesRegex(OSError, "injected final link failure"):
                MATERIALIZE(trial)
        self.assertTrue(all(path.samefile(self.stock) for path in (client, server)))
        self.assertFalse(list(trial.glob(".valor-*")))

    def test_real_linked_workshop_pair_when_available(self):
        location = os.getenv("INFINITY_WORKSHOP_FULL_FIXTURE")
        if not location:
            self.skipTest("Set INFINITY_WORKSHOP_FULL_FIXTURE for a full Workshop stage")
        profile = Path(location).resolve()
        stock = profile / "client/horizon-mods" / self.stock.name
        if not stock.is_file() or digest(stock) != COMPACT["CATALOG"]["vaststar"]["sha256"]:
            stock = ROOT / ".cache" / self.stock.name
        overlay = profile / "server" / COMPACT["COMBINED"]["WORLD"] / "datapacks" / COMPACT["NAME"]
        if not stock.is_file() or not overlay.is_file():
            self.fail("Original Vast Star and Workshop overlay fixture unavailable")
        trial = self.link_pair("reviewed", stock, overlay)
        original = digest(stock)
        self.assertEqual(MATERIALIZE(trial), "92ff0a911696ec57fb987fbda48d44d06e5453024ca7aa516446873d25b4130f")
        self.assertEqual(digest(stock), original)


if __name__ == "__main__":
    unittest.main()
