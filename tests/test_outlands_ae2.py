"""Exercise the stopped-profile AE2 swap without launching Horizon."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/outlands-ae2.py"))
STOCK_VERSION = "0.8.7-preview.12.1"
PATCHED_VERSION = STOCK_VERSION + "+infinity.4"
CONTROLS_VERSION = STOCK_VERSION + "+infinity.7"
LEGACY_CONTROLS_VERSION = STOCK_VERSION + "+infinity.6"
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
        self.stock, self.patched, self.controls = map(archive, (STOCK_VERSION, PATCHED_VERSION, CONTROLS_VERSION))
        self.legacy = archive(LEGACY_CONTROLS_VERSION)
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
        self.controls_path = self.root / "controls.hmod"
        self.controls_path.write_bytes(self.controls)
        self.controls_pin = {"file": NAME, "version": CONTROLS_VERSION, "original": digest(self.stock),
                             "sha256": digest(self.controls), "delta_sha256": "a" * 64}
        self.controls_pin_path = self.root / "pack/outlands-controls.json"
        self.controls_pin_path.parent.mkdir()
        self.controls_pin_path.write_text(json.dumps(self.controls_pin), encoding="utf-8")
        self.scope = TOOL["check"].__globals__
        scope = patch.dict(self.scope, TERMINAL=self.reviewed, ROOT=self.root)
        scope.start()
        self.addCleanup(scope.stop)

    def profile(self, name):
        home = self.root / name
        (home / "horizon-mods").mkdir(parents=True)
        (home / "horizon-mods.txt").write_text("mod.ae2_horizon:true\nmod.infinity_local_world_registrations:true\n")
        installed = home / "horizon-mods" / NAME
        os.link(self.stock_path, installed)
        return home, installed

    def stage_legacy(self, home, installed, backup):
        legacy_pin = self.controls_pin | {"version": LEGACY_CONTROLS_VERSION, "sha256": digest(self.legacy)}
        (self.controls_pin_path.parent / "outlands-controls-v6.json").write_text(
            json.dumps(legacy_pin), encoding="utf-8")
        staged = home / "legacy.hmod"
        staged.write_bytes(self.legacy)
        staged.replace(installed)
        if backup is not None:
            (home / TOOL["CONTROLS_BACKUP"]).write_bytes(backup)

    def repair(self, homes, *, restore=False, controls=False):
        def resolve(cache, pin, *, controls=False):
            return ((self.controls_path, digest(self.controls)) if controls
                    else (self.patch_path, digest(self.patched)))

        with patch.dict(self.scope, resolve=resolve):
            return TOOL["repair"](homes, self.cache, self.pin, restore=restore, controls=controls)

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

    def test_controls_delta_is_bound_to_reviewed_stock_payload_and_cache(self):
        delta_tool = ROOT / "integrations/wasm/delta.py"
        payload, _ = runpy.run_path(str(delta_tool))["make_delta"](self.stock, self.controls)
        self.controls_pin["delta_sha256"] = digest(payload)
        self.controls_pin_path.write_text(json.dumps(self.controls_pin), encoding="utf-8")
        delta_path = self.root / "integrations/terminal/ae2-controls.delta"
        delta_path.parent.mkdir(parents=True)
        delta_path.write_bytes(b"wrong delta")

        def load(path):
            if Path(path).name == "build-pack.py":
                return {"registry_file": lambda *_: self.stock_path}
            self.assertEqual(Path(path).name, "delta.py")
            return runpy.run_path(str(delta_tool))

        with patch.dict(self.scope, runpy=type("Tools", (), {"run_path": staticmethod(load)})):
            with self.assertRaisesRegex(ValueError, "controls delta"):
                TOOL["resolve"](self.cache, self.pin, controls=True)
            delta_path.write_bytes(payload)
            output, expected = TOOL["resolve"](self.cache, self.pin, controls=True)
            self.assertEqual(output, self.cache / "outlands-ae2" / CONTROLS_VERSION / NAME)
            self.assertEqual(output.read_bytes(), self.controls)
            self.assertEqual(TOOL["inspect"](output, self.pin), (expected, CONTROLS_VERSION))
            self.assertEqual(expected, digest(self.controls))
            self.assertEqual(self.stock_path.read_bytes(), self.stock)
        with patch.dict(self.scope, runpy=None):
            self.assertEqual(TOOL["resolve"](self.cache, self.pin, controls=True), (output, expected))

    def test_controls_undo_restores_each_baseline_and_keeps_stock_repair_backup(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.repair([server])
        self.assertEqual(self.repair([client, server], controls=True), 2)
        self.assertEqual(self.repair([client, server], controls=True), 0)
        for home, active, previous in ((client, guest_archive, self.stock), (server, host_archive, self.patched)):
            self.assertEqual(active.read_bytes(), self.controls)
            self.assertEqual((home / TOOL["CONTROLS_BACKUP"]).read_bytes(), previous)
        self.assertFalse((client / TOOL["BACKUP"]).exists())
        self.assertEqual((server / TOOL["BACKUP"]).read_bytes(), self.stock)
        for restore in (False, True):
            with self.assertRaisesRegex(ValueError, "--undo-controls first"):
                self.repair([client, server], restore=restore)
        self.assertEqual(self.repair([client, server], controls=True, restore=True), 2)
        self.assertEqual(self.repair([client, server], controls=True, restore=True), 0)
        self.assertEqual(guest_archive.read_bytes(), self.stock)
        self.assertEqual(host_archive.read_bytes(), self.patched)
        self.assertEqual(self.stock_path.read_bytes(), self.stock)
        self.assertEqual(self.repair([server], restore=True), 1)
        self.assertEqual(self.repair([server], controls=True), 1)
        self.assertEqual(self.repair([server], controls=True, restore=True), 1)
        self.assertEqual(host_archive.read_bytes(), self.stock)

    def test_controls_undo_refuses_missing_or_unverified_backup_before_a_pair_changes(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.repair([client, server], controls=True)
        backup = server / TOOL["CONTROLS_BACKUP"]
        backup.unlink()
        with self.assertRaisesRegex(ValueError, "Missing verified AE2 controls backup"):
            self.repair([client, server], controls=True, restore=True)
        backup.write_bytes(self.controls)
        with self.assertRaisesRegex(ValueError, "controls backup"):
            self.repair([client, server], controls=True, restore=True)
        self.assertEqual(host_archive.read_bytes(), self.controls)
        self.assertEqual(guest_archive.read_bytes(), self.controls)

    def test_controls_undo_rolls_back_to_trial_if_second_profile_cannot_be_replaced(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.repair([server])
        self.repair([client, server], controls=True)
        replace = Path.replace

        def fail_second(path, target):
            if path.name == "next.hmod" and target == host_archive:
                raise PermissionError("host archive remained open")
            return replace(path, target)

        with patch.object(Path, "replace", fail_second):
            with self.assertRaisesRegex(PermissionError, "remained open"):
                self.repair([client, server], controls=True, restore=True)
        self.assertEqual(host_archive.read_bytes(), self.controls)
        self.assertEqual(guest_archive.read_bytes(), self.controls)
        self.assertEqual((server / TOOL["BACKUP"]).read_bytes(), self.stock)
        self.assertEqual((server / TOOL["CONTROLS_BACKUP"]).read_bytes(), self.patched)

    def test_legacy_controls_are_recognized_only_with_the_exact_optional_pin(self):
        candidate = self.root / "old.hmod"
        candidate.write_bytes(self.legacy)
        with self.assertRaisesRegex(ValueError, "Unrecognized AE2"):
            TOOL["inspect"](candidate, self.pin)
        home, installed = self.profile("guest")
        self.stage_legacy(home, installed, self.stock)
        self.assertEqual(TOOL["inspect"](candidate, self.pin), (digest(self.legacy), LEGACY_CONTROLS_VERSION))
        candidate.write_bytes(self.legacy + b"changed")
        with self.assertRaisesRegex(ValueError, "Unrecognized AE2"):
            TOOL["inspect"](candidate, self.pin)

    def test_legacy_upgrade_preserves_first_backups_and_undo_handles_both_releases(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.repair([server])
        self.stage_legacy(client, guest_archive, self.stock)
        self.stage_legacy(server, host_archive, self.patched)
        for restore in (False, True):
            with self.assertRaisesRegex(ValueError, "--undo-controls first"):
                self.repair([client, server], restore=restore)
        self.assertEqual(self.repair([client, server], controls=True), 2)
        self.assertEqual(self.repair([client, server], controls=True), 0)
        for home, installed, original in ((client, guest_archive, self.stock),
                                          (server, host_archive, self.patched)):
            self.assertEqual(installed.read_bytes(), self.controls)
            self.assertEqual((home / TOOL["CONTROLS_BACKUP"]).read_bytes(), original)
        self.assertEqual((server / TOOL["BACKUP"]).read_bytes(), self.stock)
        self.stage_legacy(client, guest_archive, None)
        self.assertEqual(self.repair([client, server], controls=True, restore=True), 2)
        self.assertEqual(guest_archive.read_bytes(), self.stock)
        self.assertEqual(host_archive.read_bytes(), self.patched)

    def test_legacy_upgrade_and_undo_refuse_missing_or_unverified_backups(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.stage_legacy(server, host_archive, None)
        backup = server / TOOL["CONTROLS_BACKUP"]
        for bad in (None, self.legacy, self.controls, b"unexpected"):
            if bad is not None:
                backup.write_bytes(bad)
            for restore in (False, True):
                with self.subTest(bad=bad is not None, restore=restore), self.assertRaises(ValueError):
                    self.repair([client, server], controls=True, restore=restore)
                self.assertEqual(host_archive.read_bytes(), self.legacy)
                self.assertEqual(guest_archive.read_bytes(), self.stock)
                self.assertFalse((client / TOOL["CONTROLS_BACKUP"]).exists())

    def test_failed_legacy_upgrade_restores_both_legacy_archives(self):
        client, guest_archive = self.profile("guest")
        server, host_archive = self.profile("host")
        self.stage_legacy(client, guest_archive, self.stock)
        self.stage_legacy(server, host_archive, self.patched)
        replace = Path.replace

        def fail_second(source, target):
            if source.name == "next.hmod" and target == host_archive:
                raise PermissionError("host archive remained open")
            return replace(source, target)

        with patch.object(Path, "replace", fail_second), self.assertRaisesRegex(PermissionError, "remained open"):
            self.repair([client, server], controls=True)
        for home, installed, original in ((client, guest_archive, self.stock),
                                          (server, host_archive, self.patched)):
            self.assertEqual(installed.read_bytes(), self.legacy)
            self.assertEqual((home / TOOL["CONTROLS_BACKUP"]).read_bytes(), original)

    def test_outlands_audits_both_patches_and_compares_actual_versions(self):
        audit = runpy.run_path(str(ROOT / "tools/check-outlands.py"))
        pair = runpy.run_path(str(ROOT / "tools/check-outlands-pair.py"))
        host, _ = self.profile("host")
        client, guest_archive = self.profile("client")
        companion = "infinity_local_world_registrations"
        companion_payload = archive("0.1.0", mod=companion)
        for world in (host / "InfinityOutlandsPlus", client / "saves/InfinityOutlandsPlus"):
            (world / "datapacks").mkdir(parents=True)
        for home in (host, client):
            (home / "horizon-mods" / (companion + ".hmod")).write_bytes(companion_payload)

        def load(path):
            if Path(path).name == "outlands-ae2.py":
                return TOOL
            if Path(path).name == "check-outlands.py":
                return audit
            self.assertEqual(Path(path).name, "world-registrations.py")
            return {"prepare_reviewed": lambda *_: (companion_payload, {})}

        loader = type("Tools", (), {"run_path": staticmethod(load)})
        with patch.dict(audit["check"].__globals__, expected=lambda server=False: {"ae2_horizon": self.pin},
                        world_pins=dict, runpy=loader), patch.dict(pair["check_pair"].__globals__, runpy=loader):
            for kwargs in ({"ae2_terminal": True}, {"ae2_controls": True}):
                with self.assertRaisesRegex(ValueError, "Expected the AE2"):
                    audit["check"](host, server=True, **kwargs)
            self.repair([host, client])
            self.assertEqual(audit["check"](host, server=True, ae2_terminal=True), [])
            with self.assertRaisesRegex(ValueError, "controls trial"):
                audit["check"](host, server=True, ae2_controls=True)
            self.stage_legacy(client, guest_archive, self.patched)
            self.assertEqual(audit["check"](client, ae2_terminal=True), [])
            with self.assertRaisesRegex(ValueError, "Expected the AE2 controls trial"):
                audit["check"](client, ae2_controls=True)
            out = StringIO()
            with patch.object(sys, "argv", ["check-outlands.py", str(client), "--files-only"]), redirect_stdout(out):
                audit["main"]()
            self.assertIn(f"Legacy AE2 +infinity.6 verified ({LEGACY_CONTROLS_VERSION})", out.getvalue())
            self.repair([host], controls=True)
            self.assertEqual(audit["check"](host, server=True, ae2_controls=True, ae2_terminal=True), [])
            message, = pair["check_pair"](host, [client], "InfinityOutlandsPlus", "InfinityOutlandsPlus")
            self.assertIn(f"Host has {NAME} ({CONTROLS_VERSION}, SHA-256 {digest(self.controls)[:12]}", message)
            self.assertIn(f"Client has {NAME} ({LEGACY_CONTROLS_VERSION}, SHA-256 {digest(self.legacy)[:12]}", message)
            self.repair([client], controls=True)
            self.assertEqual(pair["check_pair"](host, [client], "InfinityOutlandsPlus", "InfinityOutlandsPlus"), [])
            out = StringIO()
            argv = ["check-outlands.py", str(host), "--server", "--files-only", "--ae2-controls"]
            with patch.object(sys, "argv", argv), redirect_stdout(out):
                audit["main"]()
            self.assertIn(f"AE2 +infinity.7 verified ({CONTROLS_VERSION})", out.getvalue())


class CachedAe2ReleaseTest(unittest.TestCase):
    def test_controls_patch_and_delta_match_their_distinct_bases(self):
        original = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["ae2_horizon"]
        pin = TOOL["_controls"](original)
        folder = ROOT / "integrations/terminal"
        self.assertEqual(pin["patch_base"], TOOL["TERMINAL"]["ae2"]["sha256"])
        self.assertEqual(pin["patch_sha256"], digest((folder / "ae2-controls.patch").read_bytes()))
        delta = (folder / "ae2-controls.delta").read_bytes()
        self.assertEqual(pin["delta_sha256"], digest(delta))
        header = runpy.run_path(str(ROOT / "integrations/wasm/delta.py"))["HEADER"]
        _, source, target, _ = header.unpack_from(delta)
        self.assertEqual(source.hex(), original["sha256"])
        self.assertEqual(target.hex(), pin["sha256"])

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
            controls, checksum = TOOL["resolve"](cache, pin, controls=True)
            self.assertEqual(TOOL["inspect"](controls, pin), (checksum, CONTROLS_VERSION))
            self.assertEqual(checksum, TOOL["_controls"](pin)["sha256"])
            self.assertEqual(TOOL["check"](output, pin), expected)
            self.assertEqual(stock.read_bytes(), (cache / NAME).read_bytes())

            # Compare the incremental source patch to the exact files shipped in the WASM archive.
            source = cache / "source"
            (source / "src").mkdir(parents=True)
            changed = {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "src/autocrafting.rs",
                       "src/lib.rs", "src/pattern_terminal.rs", "src/terminal.rs", "src/transfer_index.rs"}
            with ZipFile(output) as old, ZipFile(controls) as new:
                self.assertEqual(set(old.namelist()), set(new.namelist()))
                for path in changed:
                    (source / path).write_bytes(old.read(path))
                # Preserve empty Git config entries after Windows environment mocks.
                subprocess.run(["git", "-c", "core.autocrlf=false", "apply",
                                ROOT / "integrations/terminal/ae2-controls.patch"], cwd=source, check=True, env=os.environ.copy())
                for path in new.namelist():
                    if path in {"uses.json", "mod.wasm"}:
                        continue
                    before = (source / path).read_bytes() if path in changed else old.read(path)
                    self.assertEqual(before, new.read(path), path)


if __name__ == "__main__":
    unittest.main()
