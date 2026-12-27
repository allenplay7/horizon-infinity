"""Exercise the stopped-profile AE2 swap without launching Horizon."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/outlands-ae2.py"))
STOCK_VERSION = "0.8.7-preview.12.1"
PATCHED_VERSION = STOCK_VERSION + "+infinity.4"
NAME = f"ae2_horizon-{STOCK_VERSION}.hmod"


def archive(version, mod="ae2_horizon"):
    data = BytesIO()
    with ZipFile(data, "w") as output:
        output.writestr("horizon-mod.toml", f'id="{mod}"\nversion="{version}"\napi="0.2"\nside="both"\n[wasm]\n')
    return data.getvalue()


def digest(data):
    return sha256(data).hexdigest()


class Ae2RepairTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stock, self.patched = archive(STOCK_VERSION), archive(PATCHED_VERSION)
        self.pin = {"version": STOCK_VERSION, "api": "0.2", "size": len(self.stock),
                    "url": f"https://example.test/{NAME}", "sha256": digest(self.stock)}
        self.reviewed = {"ae2": {"file": NAME, "original_file": NAME, "version": PATCHED_VERSION,
                                 "original": digest(self.stock), "sha256": digest(self.patched)}}
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.stock_path = self.cache / NAME
        self.stock_path.write_bytes(self.stock)
        self.patch_path = self.root / "candidate.hmod"
        self.patch_path.write_bytes(self.patched)
        self.scope = TOOL["check"].__globals__
        scope = patch.dict(self.scope, TERMINAL=self.reviewed)
        scope.start()
        self.addCleanup(scope.stop)

    def profile(self, name):
        home = self.root / name
        (home / "horizon-mods").mkdir(parents=True)
        (home / "horizon-mods.txt").write_text("mod.ae2_horizon:true\nmod.infinity_local_world_registrations:true\n")
        installed = home / "horizon-mods" / NAME
        os.link(self.stock_path, installed)
        return home, installed

    def repair(self, homes, *, restore=False):
        with patch.dict(self.scope, resolve=lambda *_: (self.patch_path, digest(self.patched))):
            return TOOL["repair"](homes, self.cache, self.pin, restore=restore)

    def test_active_check_requires_the_bound_pin_and_exact_bytes(self):
        trusted = TOOL["check"]
        self.assertEqual(trusted(self.stock_path, self.pin), digest(self.stock))
        self.assertEqual(trusted(self.patch_path, self.pin), digest(self.patched))
        with self.assertRaisesRegex(ValueError, "stock input"):
            trusted(self.stock_path, self.pin | {"url": "https://example.test/other.hmod"})
        self.patch_path.write_bytes(archive(STOCK_VERSION + "+infinity.3"))
        with self.assertRaisesRegex(ValueError, "Unrecognized AE2"):
            trusted(self.patch_path, self.pin)

    def test_resolve_materializes_in_separate_cache_and_reuses_reviewed_bytes(self):
        def fetch(key, pin, cache):
            self.assertEqual((key, pin, cache), ("ae2_horizon", self.pin, self.cache))
            return self.stock_path

        def reconstruct(stock, reviewed):
            self.assertEqual((stock, reviewed), (self.stock, self.reviewed))
            return self.patched

        def load(path):
            return {"registry_file": fetch} if Path(path).name == "build-pack.py" else {"ae2_payload": reconstruct}

        with patch.dict(self.scope, runpy=type("Tools", (), {"run_path": staticmethod(load)})):
            output, expected = TOOL["resolve"](self.cache, self.pin)
            self.assertEqual(expected, digest(self.patched))
            self.assertEqual(output.name, NAME)
            self.assertNotEqual(output.parent, self.cache)
            self.assertEqual(output.read_bytes(), self.patched)
            self.assertEqual(self.stock_path.read_bytes(), self.stock)
            with patch.dict(self.scope, runpy=None):
                self.assertEqual(TOOL["resolve"](self.cache, self.pin), (output, expected))

    def test_switch_and_restore_pair_preserve_other_files_and_cached_hardlinks(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        homes = [client, server]
        jei = client / "horizon-mods/jei_horizon.hmod"
        original_jei = archive("0.5.0+infinity.3", mod="jei_horizon")
        jei.write_bytes(original_jei)
        self.assertEqual(self.repair(homes), 2)
        self.assertEqual(self.repair(homes), 0)
        for home, installed in ((client, guest_archive), (server, host_archive)):
            self.assertEqual(installed.read_bytes(), self.patched)
            self.assertEqual((home / TOOL["BACKUP"]).read_bytes(), self.stock)
            self.assertFalse(installed.samefile(self.stock_path))
        self.assertEqual(self.stock_path.read_bytes(), self.stock)
        self.assertEqual(self.repair(homes, restore=True), 2)
        self.assertEqual(self.repair(homes, restore=True), 0)
        for home, installed in ((client, guest_archive), (server, host_archive)):
            self.assertEqual(installed.read_bytes(), self.stock)
            self.assertFalse((home / TOOL["LOCK"]).exists())
        self.assertEqual(jei.read_bytes(), original_jei)

    def test_second_replacement_failure_rolls_back_first_and_retains_backups(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        replace = Path.replace

        def fail_second(path, target):
            if path.name == "next.hmod" and target == host_archive:
                raise PermissionError("host archive remained open")
            return replace(path, target)

        with patch.object(Path, "replace", fail_second):
            with self.assertRaisesRegex(PermissionError, "remained open"):
                self.repair([client, server])
        for home, installed in ((client, guest_archive), (server, host_archive)):
            self.assertEqual(installed.read_bytes(), self.stock)
            self.assertEqual((home / TOOL["BACKUP"]).read_bytes(), self.stock)
            self.assertFalse((home / TOOL["LOCK"]).exists())
        self.assertEqual(self.stock_path.read_bytes(), self.stock)

    def test_refuses_duplicate_active_ae2_and_duplicate_profile(self):
        home, installed = self.profile("guest")
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.repair([home, home])
        (installed.parent / "renamed.hmod").write_bytes(self.patched)
        with self.assertRaisesRegex(ValueError, "second AE2"):
            self.repair([home])
        self.assertEqual(installed.read_bytes(), self.stock)
        self.assertFalse((home / TOOL["BACKUP"]).exists())

    def test_refuses_unrelated_profiles_before_changing_any_archive(self):
        home, installed = self.profile("unrelated")
        (home / "horizon-mods.txt").write_text("mod.ae2_horizon:true\n")
        with self.assertRaisesRegex(ValueError, "full Outlands"):
            self.repair([home])
        self.assertEqual(installed.read_bytes(), self.stock)
        self.assertFalse((home / TOOL["BACKUP"]).exists())

    def test_existing_lock_stops_before_touching_either_profile(self):
        first, guest_archive = self.profile("first")
        second, host_archive = self.profile("second")
        lock = second / TOOL["LOCK"]
        lock.write_text("existing lock", encoding="ascii")
        with self.assertRaises(FileExistsError):
            self.repair([first, second])
        self.assertFalse((first / TOOL["LOCK"]).exists())
        self.assertEqual(lock.read_text(encoding="ascii"), "existing lock")
        self.assertEqual(guest_archive.read_bytes(), self.stock)
        self.assertEqual(host_archive.read_bytes(), self.stock)

    def test_invalid_backup_or_missing_backup_leaves_profiles_untouched(self):
        home, installed = self.profile("guest")
        backup = home / TOOL["BACKUP"]
        backup.write_bytes(self.patched)
        with self.assertRaisesRegex(ValueError, "stock AE2 backup"):
            self.repair([home])
        self.assertEqual(installed.read_bytes(), self.stock)
        backup.unlink()
        installed.unlink()
        installed.write_bytes(self.patched)
        with self.assertRaisesRegex(ValueError, "Missing verified stock AE2 backup"):
            self.repair([home], restore=True)
        self.assertEqual(installed.read_bytes(), self.patched)
        self.assertEqual(self.stock_path.read_bytes(), self.stock)


class CachedAe2ReleaseTest(unittest.TestCase):
    def test_reconstructs_the_workshop_archive_from_the_exact_cached_stock(self):
        pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["ae2_horizon"]
        stock = ROOT / ".cache" / NAME
        if not stock.is_file():
            self.skipTest("The reviewed stock AE2 archive is absent from the local cache")
        with tempfile.TemporaryDirectory() as scratch:
            cache = Path(scratch)
            shutil.copyfile(stock, cache / NAME)
            output, expected = TOOL["resolve"](cache, pin)
            self.assertEqual(expected, "9caea204352f4ae17a6251004f6a2f7d7490dc198c4949b59f15564652ec64c4")
            self.assertEqual(TOOL["check"](output, pin), expected)
            self.assertEqual(TOOL["check"](cache / NAME, pin), pin["sha256"])
            self.assertEqual(stock.read_bytes(), (cache / NAME).read_bytes())


if __name__ == "__main__":
    unittest.main()
