"""Test offline staging and config precedence for optional Workshop Mekanism."""

from hashlib import sha256
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
OPTION = runpy.run_path(str(TOOLS / "workshop-mekanism.py"))
stage_project = OPTION["stage_project"]
verify_source = OPTION["verify_source"]
resolve_config = OPTION["resolve_config"]
plan_fallback = OPTION["plan_fallback"]
seed_fallback = OPTION["seed_fallback"]
SETTINGS = OPTION["CONFIG_BYTES"]
RELATIVE = OPTION["CONFIG"]
LOCAL_ARCHIVE = os.getenv("INFINITY_WORKSHOP_MEKANISM_ARCHIVE")


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.dest = self.root / "mekanism"
        target, _ = OPTION["CHECK"]["native_pins"](foundry_jei=True)
        self.manifest = (
            f'id = "mekanism"\nversion = "{OPTION["VERSION"]}"\napi = "{target["api"]}"\n'
            'side = "both"\n[native]\n'
            + "".join(f'{key} = "{target[key]}"\n' for key in ("game", "horizon", "mixins"))
        )

    def archive(self, *, manifest=None, extra=None):
        path = self.root / "local.hmod"
        files = {"horizon-mod.toml": (self.manifest if manifest is None else manifest).encode(),
                 "Cargo.toml": b'[package]\nname = "mekanism-horizon"\n', "LICENSE": b"MIT\n",
                 "uses.json": b"{\"apis\": []}\n", "src/lib.rs": b"pub fn staged() {}\n"}
        files.update(extra or {})
        with ZipFile(path, "w") as archive:
            for name, contents in files.items():
                archive.writestr(name, contents)
        source = sha256()
        for name in sorted(files.keys() - {"uses.json"}):
            contents = files[name]
            source.update(name.encode() + len(contents).to_bytes(8, "little") + contents)
        pins = {"ARCHIVE_SHA256": sha256(path.read_bytes()).hexdigest(), "ARCHIVE_SIZE": path.stat().st_size,
                "CANDIDATE": source.hexdigest(), "USES_SHA256": sha256(files["uses.json"]).hexdigest()}
        return path, pins

    def test_staged_source_matches_and_existing_destination_is_preserved(self):
        source, pins = self.archive()
        with patch.dict(stage_project.__globals__, pins):
            self.assertEqual(stage_project(source, self.dest), self.dest)
            self.assertEqual(verify_source(self.dest), pins["CANDIDATE"])
            self.assertEqual((self.dest / "src/lib.rs").read_bytes(), b"pub fn staged() {}\n")
            with self.assertRaises(FileExistsError):
                stage_project(source, self.dest)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"local.hmod", "mekanism"})

    def test_each_bad_hash_fails_before_publish(self):
        source, pins = self.archive()
        for field, error in (("ARCHIVE_SHA256", "archive SHA-256"),
                             ("CANDIDATE", "Changed source"),
                             ("USES_SHA256", "Changed SDK usage report")):
            with self.subTest(field=field), patch.dict(stage_project.__globals__, pins | {field: "0" * 64}):
                with self.assertRaisesRegex(ValueError, error):
                    stage_project(source, self.dest)
                self.assertEqual(list(self.root.iterdir()), [source])

    def test_archive_rejects_bad_manifest_identity_and_target(self):
        for old, new in (('id = "mekanism"', 'id = "lookalike"'),
                         (OPTION["VERSION"], "0.4.1"), ('side = "both"', 'side = "client"'),
                         ('game = "26.4.1"', 'game = "26.4.2"'),
                         ('[native]', 'wasm = {}\n[native]')):
            with self.subTest(old=old):
                source, pins = self.archive(manifest=self.manifest.replace(old, new))
                with patch.dict(stage_project.__globals__, pins), self.assertRaisesRegex(ValueError, "manifest"):
                    stage_project(source, self.dest)
                self.assertFalse(self.dest.exists())

    def test_archive_rejects_unsafe_entries_before_extracting(self):
        for name in ("../escaped.rs", "src/CON.txt", "SRC/LIB.RS"):
            with self.subTest(name=name):
                source, pins = self.archive(extra={name: b"invalid"})
                with patch.dict(stage_project.__globals__, pins), self.assertRaisesRegex(ValueError, "Unsafe source path"):
                    stage_project(source, self.dest)
                self.assertEqual(list(self.root.iterdir()), [source])

    @unittest.skipUnless(LOCAL_ARCHIVE, "requires the reviewed local Mekanism .hmod")
    def test_reviewed_archive_stages_exact_candidate(self):
        stage_project(Path(LOCAL_ARCHIVE), self.dest)
        self.assertEqual(verify_source(self.dest), OPTION["CANDIDATE"])


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.fallback = self.root / "config" / RELATIVE

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_missing_config_resolves_default_then_seeds_idempotently(self):
        self.assertEqual(resolve_config(self.root), (10, "default", None))
        self.assertEqual(plan_fallback(self.root), self.fallback)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(seed_fallback(self.root), self.fallback)
        self.assertEqual(self.fallback.read_bytes(), SETTINGS)
        self.assertEqual(resolve_config(self.root), (16, "profile", self.fallback))
        before = self.fallback.stat().st_mtime_ns
        self.assertIsNone(seed_fallback(self.root))
        self.assertEqual(self.fallback.stat().st_mtime_ns, before)

    def test_dedicated_and_solo_use_selected_world_override_first(self):
        self.write(self.root / "server.toml", b'[world]\nname = "Workshop Custom"\n')
        self.write(self.fallback, b'{"maxUpgradeMultiplier":10}\n')
        server_override = self.root / "Workshop Custom" / "serverconfig" / RELATIVE
        solo_override = self.root / "saves" / "Different Camp" / "serverconfig" / RELATIVE
        self.write(server_override, SETTINGS)
        self.write(solo_override, b'{"maxUpgradeMultiplier":1}\n')
        self.assertEqual(resolve_config(self.root, server=True), (16, "world", server_override))
        self.assertIsNone(seed_fallback(self.root, server=True))
        self.assertEqual(resolve_config(self.root), (10, "profile", self.fallback))
        self.assertEqual(resolve_config(self.root, world="Different Camp"), (1, "world", solo_override))
        with self.assertRaisesRegex(ValueError, "Existing Mekanism multiplier is 1"):
            seed_fallback(self.root, world="Different Camp")
        self.assertEqual(server_override.read_bytes(), SETTINGS)
        self.assertEqual(solo_override.read_bytes(), b'{"maxUpgradeMultiplier":1}\n')
        self.assertEqual(self.fallback.read_bytes(), b'{"maxUpgradeMultiplier":10}\n')

    def test_dedicated_missing_config_creates_profile_fallback_only(self):
        self.write(self.root / "server.toml", b'[world]\nname = "InfinityHarvest"\n')
        self.assertEqual(seed_fallback(self.root, server=True), self.fallback)
        self.assertFalse((self.root / "InfinityHarvest").exists())
        self.assertEqual(resolve_config(self.root, server=True), (16, "profile", self.fallback))

    def test_existing_conflict_and_malformed_override_are_preserved(self):
        self.write(self.fallback, b'{"maxUpgradeMultiplier":12}\n')
        with self.assertRaisesRegex(ValueError, "Existing Mekanism multiplier is 12"):
            seed_fallback(self.root)
        self.assertEqual(self.fallback.read_bytes(), b'{"maxUpgradeMultiplier":12}\n')
        self.write(self.fallback, SETTINGS)
        override = self.root / "saves/InfinityHarvest/serverconfig" / RELATIVE
        for contents in (b'{bad}', b'{"maxUpgradeMultiplier": true}', b'{"maxUpgradeMultiplier": "16"}',
                         b'{"maxUpgradeMultiplier": 16.0}', b'{"maxUpgradeMultiplier":17}',
                         b'{"maxUpgradeMultiplier":0}', b'{"maxUpgradeMultiplier":16,"other":1}',
                         b'{"maxUpgradeMultiplier":16,"maxUpgradeMultiplier":10}', b'[16]', b'{}'):
            with self.subTest(contents=contents):
                self.write(override, contents)
                with self.assertRaises(ValueError):
                    seed_fallback(self.root)
                self.assertEqual(override.read_bytes(), contents)
                self.assertEqual(self.fallback.read_bytes(), SETTINGS)

    def test_rejects_unsafe_world_or_non_directory_config_path(self):
        for world in ("..", "../outside", "world\\subdir", "world:stream", "NUL", "trailing.", ""):
            with self.subTest(world=world), self.assertRaisesRegex(ValueError, "Invalid Workshop world name"):
                resolve_config(self.root, world=world)
        self.write(self.root / "server.toml", b'[world]\nname = "../outside"\n')
        with self.assertRaisesRegex(ValueError, "Invalid Workshop world name"):
            seed_fallback(self.root, server=True)
        self.write(self.root / "config", b"ordinary file")
        with self.assertRaisesRegex(ValueError, "Expected a Mekanism config directory"):
            seed_fallback(self.root)

    def test_rejects_redirected_config_path(self):
        real = self.root / "elsewhere" / RELATIVE
        self.write(real, SETTINGS)
        try:
            (self.root / "config").symlink_to(real.parent.parent, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Local filesystem cannot create test symlinks: {error.strerror}")
        with self.assertRaisesRegex(ValueError, "Unexpected redirected Mekanism path"):
            seed_fallback(self.root)
        self.assertEqual(real.read_bytes(), SETTINGS)
