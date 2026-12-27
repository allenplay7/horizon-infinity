import contextlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-outlands-pair.py"))
AUDIT = runpy.run_path(str(ROOT / "tools/check-outlands.py"))
WORLD = TOOL["DEFAULT_WORLD"]


class OutlandsPairCheckTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp)
        self.audit = Mock(return_value=[])
        self.loader = self.enterContext(patch.object(
            runpy, "run_path", return_value={**AUDIT, "check": self.audit},
        ))

    def profile(self, name, server=False, world=WORLD):
        profile = self.root / name
        (profile / "horizon-mods").mkdir(parents=True)
        (profile / "horizon-mods.txt").touch()
        worlds = profile if server else profile / "saves"
        packs = worlds / world / "datapacks"
        packs.mkdir(parents=True)
        return profile, packs

    def mod(self, profile, mod_id, version, *, filename=None, wasm=b"fixture"):
        path = profile / "horizon-mods" / (filename or f"{mod_id}-{version}.hmod")
        with ZipFile(path, "w") as archive:
            archive.writestr(ZipInfo("horizon-mod.toml"), f'id = "{mod_id}"\nversion = "{version}"\n')
            archive.writestr(ZipInfo("code.wasm"), wasm)
        return path

    def pack(self, folder, filename, body=b"fixture"):
        with ZipFile(folder / filename, "w") as archive:
            archive.writestr(ZipInfo("pack.mcmeta"), body)

    def check(self, host, *clients):
        return TOOL["check_pair"](host, clients, WORLD, WORLD)

    def test_multiple_clients_allow_reviewed_client_only_archives(self):
        host, host_packs = self.profile("host", True)
        one, one_packs = self.profile("client one")
        two, two_packs = self.profile("client two")
        for profile, packs in [(host, host_packs), (one, one_packs), (two, two_packs)]:
            self.mod(profile, "ae2_horizon", "0.8.7-preview.12.1+infinity.4")
            self.pack(packs, "infinity.zip")
        self.mod(one, "durabilityviewer", "0.3.1")
        self.mod(two, "fps_overlay", "0.1.1")
        # A parked JEI backup is outside the active .hmod inventory.
        self.mod(two, "jei_horizon", "0.5.0+infinity.3", filename="parked.hmod.keep")
        self.assertEqual(self.check(host, one, two), [])
        self.loader.assert_called_once_with(str(ROOT / "tools/check-outlands.py"))
        for path, server in [(host, True), (one, False), (two, False)]:
            self.audit.assert_any_call(path, server=server, world=WORLD, require_defaults=False, native_jei=False)

    def test_same_filename_ae2_and_different_jei_filenames_report_editions(self):
        host, _ = self.profile("host", True)
        guest, _ = self.profile("guest")
        base = "0.8.7-preview.12.1"
        filename = f"ae2_horizon-{base}.hmod"
        self.mod(host, "ae2_horizon", base, filename=filename)
        self.mod(guest, "ae2_horizon", base + "+infinity.4", filename=filename)
        self.mod(host, "jei_horizon", "0.5.0+infinity.3")
        self.mod(guest, "jei_horizon", "0.5.0+infinity.5")
        self.mod(host, "chunkmap", "0.1.0")
        self.mod(guest, "chunkmap", "0.1.0", wasm=b"changed with unchanged manifest and name")
        ae2, chunkmap, jei = self.check(host, guest)
        self.assertIn("Shared mod ae2_horizon differs", ae2)
        self.assertIn(f"Host has {filename} ({base}, SHA-256 ", ae2)
        self.assertIn(f"Client has {filename} ({base}+infinity.4, SHA-256 ", ae2)
        self.assertIn("Shared mod chunkmap differs", chunkmap)
        self.assertIn("Shared mod jei_horizon differs", jei)
        self.assertIn("jei_horizon-0.5.0+infinity.3.hmod", jei)
        self.assertIn("jei_horizon-0.5.0+infinity.5.hmod", jei)

    def test_only_mismatched_client_is_reported(self):
        host, _ = self.profile("host", True)
        matching, _ = self.profile("matching")
        mismatch, _ = self.profile("mismatch")
        for profile in (host, matching):
            self.mod(profile, "jei_horizon", "0.5.0+infinity.3")
        self.mod(mismatch, "jei_horizon", "0.5.0+infinity.5")
        errors = self.check(host, matching, mismatch)
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith(f"Client {mismatch}: Shared mod jei_horizon differs"))

    def test_optional_shared_mods_and_world_pack_names_and_hashes(self):
        host, host_packs = self.profile("host", True)
        guest, guest_packs = self.profile("guest")
        self.mod(guest, "compact_blocks", "0.1.0")
        self.mod(host, "infinity_quests", "0.1.0")
        self.pack(host_packs, "host-only.zip")
        self.pack(guest_packs, "client-only.zip")
        self.pack(host_packs, "shared.zip", b"host edition")
        self.pack(guest_packs, "shared.zip", b"guest edition")
        errors = self.check(host, guest)
        self.assertEqual(len(errors), 5)
        for expected in ["compact_blocks missing on host", "infinity_quests missing on client",
                         "client-only.zip missing on host", "host-only.zip missing on client", "shared.zip differs"]:
            self.assertTrue(any(expected in error for error in errors), errors)

    def test_profile_failures_are_reported_before_inventory(self):
        host, _ = self.profile("host", True)
        one, _ = self.profile("one")
        two, _ = self.profile("two")
        (host / "horizon-mods" / "broken.hmod").touch()
        self.audit.side_effect = [["Missing JEI package"], ValueError("Expected one AE2 edition"), []]
        errors = self.check(host, one, two)
        self.assertEqual(self.audit.call_count, 3)
        self.assertEqual(errors, [f"Host {host}: Missing JEI package", f"Client {one}: Expected one AE2 edition"])

    def test_duplicate_mod_id_is_not_hidden_by_filename(self):
        host, _ = self.profile("host", True)
        guest, _ = self.profile("guest")
        self.mod(guest, "jei_horizon", "0.5.0+infinity.3")
        self.mod(guest, "jei_horizon", "0.5.0+infinity.5")
        errors = self.check(host, guest)
        self.assertEqual(len(errors), 1)
        self.assertIn("Duplicate mod ID jei_horizon", errors[0])

    def test_malformed_manifest_has_an_actionable_error(self):
        host, _ = self.profile("host", True)
        guest, _ = self.profile("guest")
        with ZipFile(guest / "horizon-mods" / "broken.hmod", "w") as archive:
            archive.writestr("horizon-mod.toml", 'id = "missing_version"\n')
        self.assertEqual(self.check(host, guest), [
            f"Client {guest}: Missing or invalid package ID or version in broken.hmod",
        ])

    def test_cli_world_overrides_and_defaults_switch(self):
        host, _ = self.profile("host", True, "Host Copy")
        guest, _ = self.profile("guest", world="Guest Copy")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = TOOL["main"](["--server", str(host), "--client", str(guest), "--defaults",
                                   "--world", "Host Copy", "--client-world", "Guest Copy"])
        self.assertEqual(status, 0)
        self.audit.assert_any_call(host, server=True, world="Host Copy", require_defaults=True, native_jei=False)
        self.audit.assert_any_call(guest, server=False, world="Guest Copy", require_defaults=True, native_jei=False)
        self.assertIn("1 client profile(s) match", out.getvalue())

    def test_cli_exit_status_and_world_override_defaults_to_host_name(self):
        host, _ = self.profile("host", True, "Copy")
        guest, _ = self.profile("guest", world="Copy")
        self.mod(host, "ae2_horizon", "0.8.7-preview.12.1")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = TOOL["main"](["--server", str(host), "--client", str(guest), "--world", "Copy"])
        self.assertEqual(status, 1)
        self.audit.assert_any_call(guest, server=False, world="Copy", require_defaults=False, native_jei=False)
        self.assertIn("ae2_horizon missing on client", out.getvalue())

    def test_different_world_folders_on_two_clients(self):
        host, _ = self.profile("host", True)
        first, _ = self.profile("first", world="First World")
        second, _ = self.profile("second", world="Second World")
        with contextlib.redirect_stdout(io.StringIO()):
            status = TOOL["main"](["--server", str(host), "--client", str(first), "--client", str(second),
                                   "--client-world", "First World", "--client-world", "Second World"])
        self.assertEqual(status, 0)
        self.assertEqual(self.audit.call_count, 3)

    def test_native_checks_each_role_and_reports_parked_viewer_and_shared_mismatches(self):
        host, _ = self.profile("host", True)
        matching, _ = self.profile("matching")
        mismatch, _ = self.profile("mismatch")
        for profile in (host, matching):
            self.mod(profile, "compact_blocks", "0.1.0")
        different_archive = self.mod(mismatch, "compact_blocks", "0.1.1")
        parked = {host: "0.5.0+infinity.5", matching: "0.5.0+infinity.5", mismatch: "0.5.0+infinity.3"}
        check_viewer = Mock(side_effect=lambda home, *, native: parked[home])
        self.loader.side_effect = [
            {**AUDIT, "check": self.audit}, {"check": check_viewer},
            {**AUDIT, "check": self.audit}, {"check": check_viewer},
        ]
        args = ("--server", str(host), "--client", str(matching), "--client", str(mismatch), "--native-jei")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(TOOL["main"](args), 1)
        messages = output.getvalue().splitlines()
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0],
                         f"Client {mismatch}: Parked WASM JEI differs. Host has 0.5.0+infinity.5. "
                         "Client has 0.5.0+infinity.3.")
        self.assertIn(f"Client {mismatch}: Shared mod compact_blocks differs", messages[1])
        for home in (host, matching, mismatch):
            self.audit.assert_any_call(home, server=home == host, world=WORLD, require_defaults=False, native_jei=True)
            check_viewer.assert_any_call(home, native=True)

        parked[mismatch] = parked[host]
        different_archive.unlink()
        self.mod(mismatch, "compact_blocks", "0.1.0")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(TOOL["main"](args), 0)
        self.assertIn("Parked WASM JEI editions match. Native executables require a separate check.",
                      output.getvalue())

    def test_incomplete_world_list_never_skips_a_client(self):
        with contextlib.redirect_stdout(io.StringIO()):
            status = TOOL["main"](["--server", "host", "--client", "one", "--client", "two", "--client", "three",
                                   "--client-world", "A", "--client-world", "B"])
        self.assertEqual(status, 1)
        self.audit.assert_not_called()

    def test_cli_rejects_traversal_before_visiting_profiles(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
            TOOL["main"](["--server", "host", "--client", "guest", "--client-world", "..\\Elsewhere"])
        self.assertEqual(failure.exception.code, 2)
        self.audit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
