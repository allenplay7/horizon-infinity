"""Offline tests for the pinned JEI batch patch and its ZIP delta."""
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/jei-batches.py"))
DELTA = runpy.run_path(str(ROOT / "integrations/wasm/delta.py"))
PREPARE = runpy.run_path(str(ROOT / "integrations/jei/prepare.py"))


def digest(payload):
    return sha256(payload).hexdigest()


def archive(members, compression=ZIP_DEFLATED):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as zipper:
        for name, data in members.items():
            info = ZipInfo(name)
            info.compress_type = compression
            zipper.writestr(info, data)
    return buffer.getvalue()


class ZipDeltaTests(unittest.TestCase):
    def test_exact_deterministic_round_trip_reuses_compressed_asset_bytes(self):
        stock = archive({"icon.png": b"stock asset" * 100, "code": b"old"})
        revised = archive({"code": b"new", "icon.png": b"stock asset" * 100})
        delta, stats = DELTA["make_delta"](stock, revised)
        self.assertEqual(DELTA["make_delta"](stock, revised), (delta, stats))
        self.assertEqual(DELTA["apply_delta"](stock, delta), revised)
        self.assertEqual(stats["target_sha256"], digest(revised))
        self.assertEqual(stats["reused_assets"], 1)
        with ZipFile(io.BytesIO(stock)) as package:
            self.assertEqual(stats["reused_asset_bytes"], package.getinfo("icon.png").compress_size)

    def test_refuses_removed_changed_and_recompressed_assets(self):
        stock = archive({"assets/mod/lang/en_us.json": b"translation" * 100})
        for changed in (
            archive({"other": b"removed"}),
            archive({"assets/mod/lang/en_us.json": b"changed"}),
            archive({"assets/mod/lang/en_us.json": b"translation" * 100}, compression=0),
        ):
            with self.subTest(changed=digest(changed)), self.assertRaisesRegex(ValueError, "[Aa]sset"):
                DELTA["make_delta"](stock, changed)

    def test_rejects_invalid_headers_lengths_and_pointers(self):
        stock = archive({"code": b"old"})
        revised = archive({"code": b"new"})
        delta, _ = DELTA["make_delta"](stock, revised)
        header = DELTA["HEADER"]
        chunk = DELTA["CHUNK"]
        wrong_range = delta[:header.size] + chunk.pack(len(stock) + 1, 1)
        zero_length = delta[:header.size] + chunk.pack(0, 0)
        for source, patch_bytes in (
            (b"wrong input", delta), (stock, delta[:8]), (stock, delta[:-1]),
            (stock, wrong_range), (stock, zero_length), (stock, delta + b"x"),
            (stock, delta[:-1] + bytes([delta[-1] ^ 1])),
        ):
            with self.subTest(patch_bytes=digest(patch_bytes)), self.assertRaises(ValueError):
                DELTA["apply_delta"](source, patch_bytes)


class BatchPatchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.cache = base / "cache"
        self.cache.mkdir()
        self.patch = base / "patch"
        self.patch.mkdir()
        self.uses = b'{"made_for":"fixture-sdk"}'
        self.license = b"synthetic license fixture"
        stock_data = archive({"uses.json": self.uses, "icon.png": b"test asset", "code": b"old"})
        self.target_data = archive({"uses.json": self.uses, "icon.png": b"test asset", "code": b"new",
                                    "LICENSE": self.license})
        delta, _ = DELTA["make_delta"](stock_data, self.target_data)
        self.stock = self.cache / "stock.hmod"
        self.stock.write_bytes(stock_data)
        self.delta = self.patch / "viewer.delta"
        self.delta.write_bytes(delta)
        (self.patch / "LICENSE").write_bytes(self.license)
        self.stock_pin = {"url": "https://example.test/stock.hmod", "version": "1", "sha256": digest(stock_data)}
        self.pin = {
            "source": {"file": self.stock.name, "version": "1", "sha256": digest(stock_data)},
            "delta_sha256": digest(delta), "id": "jei_horizon", "version": "2",
            "file": "jei_horizon-2.hmod", "size": len(self.target_data), "sha256": digest(self.target_data),
            "horizon": "fixture-engine", "uses_sha256": digest(self.uses), "sdk": "fixture-sdk",
        }
        self.target = self.cache / self.pin["file"]
        self.calls = {"calls": [{"key": "Host::recipes_of_type", "export": False}]}
        self.frontier = {
            "BASE": {"read": Mock(return_value={
                "horizon": "fixture-engine", "sdk_files": {"calls.json": {}, "surface.json": {}},
            })},
            "check_archive": Mock(), "load_sdk": Mock(side_effect=self.load_sdk),
            "surface_hashes": Mock(return_value=[("fixture-api", "hash")]), "check_sdk": Mock(),
        }
        self.apply = Mock(side_effect=DELTA["apply_delta"])
        patcher = patch.dict(TOOL["materialize"].__globals__, {
            "PIN": self.pin, "PATCH": self.patch, "runpy": SimpleNamespace(run_path=self.load_worker),
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def load_worker(self, path):
        return {"apply_delta": self.apply} if Path(path).name == "delta.py" else self.frontier

    def load_sdk(self, _cache, name, _pin):
        return self.calls if name == "calls.json" else {"fixture": "surface"}

    def test_published_patch_pins_match_stock_lock_and_delta_header(self):
        root_pin = TOOL["PIN"]
        stock_pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())["jei_horizon"]
        self.assertEqual(root_pin["source"], {
            "file": Path(stock_pin["url"]).name, "version": stock_pin["version"], "sha256": stock_pin["sha256"],
        })
        delta = (ROOT / "integrations/jei/viewer.delta").read_bytes()
        magic, source_sha, target_sha, size = DELTA["HEADER"].unpack_from(delta)
        self.assertEqual((magic, source_sha.hex(), target_sha.hex(), size),
                         (DELTA["MAGIC"], stock_pin["sha256"], root_pin["sha256"], root_pin["size"]))
        self.assertEqual(digest(delta), root_pin["delta_sha256"])

    def test_materialize_reuses_verified_cache_and_replaces_corrupt_cache(self):
        materialize = TOOL["materialize"]
        self.assertEqual(materialize(self.cache, self.stock_pin), self.target)
        self.assertEqual(self.target.read_bytes(), self.target_data)
        self.assertEqual(materialize(self.cache, self.stock_pin), self.target)
        self.apply.assert_called_once()
        self.target.write_bytes(b"corrupt cached target")
        self.assertEqual(materialize(self.cache, self.stock_pin).read_bytes(), self.target_data)
        self.assertEqual(self.apply.call_count, 2)
        self.assertEqual(digest(self.stock.read_bytes()), self.stock_pin["sha256"])
        self.assertEqual({p.name for p in self.cache.iterdir()}, {self.stock.name, self.target.name})

    def test_bad_pin_inputs_and_output_are_rejected_before_reconstruction(self):
        materialize = TOOL["materialize"]
        with self.assertRaisesRegex(ValueError, "Unsupported stock JEI release"):
            materialize(self.cache, dict(self.stock_pin, version="unexpected"))
        with patch.dict(self.pin, {"file": "../jei_horizon-2.hmod"}):
            with self.assertRaisesRegex(ValueError, "Invalid JEI output path"):
                materialize(self.cache, self.stock_pin)
        saved_delta = self.delta.read_bytes()
        self.delta.write_bytes(b"bad patch")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            materialize(self.cache, self.stock_pin)
        self.delta.write_bytes(saved_delta)
        self.stock.unlink()
        with self.assertRaisesRegex(ValueError, "stock JEI archive"):
            materialize(self.cache, self.stock_pin)
        self.apply.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_failed_reconstruction_does_not_publish_or_overwrite_target(self):
        self.apply.side_effect = None
        self.apply.return_value = b"bad reconstructed archive"
        self.target.write_bytes(b"existing incompatible file")
        with self.assertRaisesRegex(ValueError, "differs from tested bytes"):
            TOOL["materialize"](self.cache, self.stock_pin)
        self.assertEqual(self.target.read_bytes(), b"existing incompatible file")

    def test_verify_checks_target_metadata_license_and_sdk(self):
        verify = TOOL["verify"]
        self.assertEqual(verify(self.cache, self.stock_pin), (self.target, digest(self.target_data)))
        self.frontier["check_archive"].assert_called_once_with("jei_horizon", self.pin, self.target)
        self.frontier["check_sdk"].assert_called_once_with(
            "jei_horizon", json.loads(self.uses), "fixture-sdk", {"fixture-sdk"}, {"fixture-api": "hash"},
        )
        for field, value, message in (
            ("horizon", "wrong-engine", "target differs"),
            ("uses_sha256", digest(b"wrong"), "usage metadata or license"),
            ("sdk", "wrong-sdk", "SDK differs from stock"),
        ):
            with self.subTest(field=field), patch.dict(self.pin, {field: value}):
                with self.assertRaisesRegex(ValueError, message):
                    verify(self.cache, self.stock_pin)
        (self.patch / "LICENSE").write_bytes(b"changed license")
        with self.assertRaisesRegex(ValueError, "license differs"):
            verify(self.cache, self.stock_pin)
        (self.patch / "LICENSE").write_bytes(self.license)
        self.calls["calls"][0]["export"] = True
        with self.assertRaisesRegex(ValueError, "Missing recipe import"):
            verify(self.cache, self.stock_pin)


class ViewerSourceTests(unittest.TestCase):
    def setUp(self):
        self.stock = PREPARE["STOCK"]
        if not self.stock.is_file():
            self.skipTest("The pinned stock archive is not in the local cache")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        self.legacy = folder / "legacy"
        self.candidate = folder / "candidate"
        PREPARE["prepare"](self.stock, self.legacy, revision=3)
        PREPARE["prepare"](self.stock, self.candidate, revision=4)

    def test_release_delta_matches_logout_source_and_preserves_assets(self):
        pin = TOOL["PIN"]
        delta = (ROOT / "integrations/jei/viewer.delta").read_bytes()
        published = DELTA["apply_delta"](self.stock.read_bytes(), delta)
        self.assertEqual(digest(published), pin["sha256"])
        archive = self.legacy.parent / pin["file"]
        archive.write_bytes(published)
        TOOL["verify_sources"](self.stock.parent, archive)
        with ZipFile(io.BytesIO(published)) as package, ZipFile(self.stock) as stock:
            for name in {n for n in package.namelist() if n.startswith("assets/") or n in {"LICENSE", "icon.png"}}:
                with self.subTest(member=name):
                    self.assertEqual(stock.read(name), package.read(name))
        self.assertIn(b'version = "0.5.0+infinity.3"', (self.legacy / "horizon-mod.toml").read_bytes())
        self.assertFalse((self.legacy / "src/recipe_settle.rs").exists())
        self.assertTrue((self.candidate / "src/recipe_settle.rs").is_file())
        for name in ("Cargo.toml", "Cargo.lock", "horizon-mod.toml"):
            self.assertIn(b'version = "0.5.0+infinity.4"', (self.candidate / name).read_bytes())

    def test_original_paged_pin_keeps_the_exact_reviewed_archive(self):
        legacy, = TOOL["PIN"]["legacy"]
        self.assertEqual(legacy, {
            "version": "0.5.0+infinity.3",
            "file": "jei_horizon-0.5.0+infinity.3.hmod",
            "sha256": "8ae4103af44b401310fd0b7c1ba147bc85ad9a78f70ae8d0c77f85ce1ca66862",
            "size": 4631247,
        })

    def test_crafting_read_is_tick_only_and_lookups_survive_recipe_updates(self):
        lib = (self.candidate / "src/lib.rs").read_text(encoding="utf8")
        index = (self.candidate / "src/index.rs").read_text(encoding="utf8")
        tick = lib.split("    fn tick_work(", 1)[1].split("    fn refresh_view(", 1)[0]
        draw = lib.split("        self.pump(host, DRAW_BUDGET_MS);", 1)[1]
        reload = lib.split("    fn recipes_received(", 1)[1].split("    fn client_tick_post(", 1)[0]
        wasm_reload = reload.split('#[cfg(not(target_arch = "wasm32"))]', 1)[0]
        self.assertEqual(lib.count("index.advance_crafting(host)"), 1)
        self.assertIn("self.recipe_settle.ready_on_tick() && index.advance_crafting(host)", tick)
        self.assertNotIn("advance_crafting(host)", draw)
        self.assertEqual(index.count("crate::pages::Pending::start("), 1)
        self.assertIn("RECIPE_STAGES[0]", index.split("    pub fn advance_crafting(", 1)[1]
                      .split("    fn crafting_error(", 1)[0])
        self.assertIn("return None; // Until the client tick publishes", index)
        self.assertNotIn(".expect(\"invalid crafting", index)
        self.assertIn("s.recipe_settle = recipe_settle::Settle::default();", wasm_reload)
        self.assertIn("s.recipes = Some(index::build_recipes(&s.registry));", wasm_reload)
        self.assertNotIn("s.recipe_work.clear()", wasm_reload)
        self.assertNotIn("s.pending = None", wasm_reload)

    def test_logout_successor_changes_only_version_and_logout(self):
        successor = self.candidate.parent / "logout"
        PREPARE["prepare"](self.stock, successor)
        originals = {p.relative_to(self.candidate): p.read_bytes()
                     for p in self.candidate.rglob("*") if p.is_file()}
        revised = {p.relative_to(successor): p.read_bytes()
                   for p in successor.rglob("*") if p.is_file()}
        self.assertEqual(originals.keys(), revised.keys())
        self.assertEqual({p.as_posix() for p in originals if originals[p] != revised[p]},
                         {"Cargo.toml", "Cargo.lock", "horizon-mod.toml", "src/lib.rs"})
        for name in ("Cargo.toml", "Cargo.lock", "horizon-mod.toml"):
            path = Path(name)
            self.assertEqual(revised[path], originals[path].replace(
                b'version = "0.5.0+infinity.4"', b'version = "0.5.0+infinity.5"'))
        original, updated = (files[Path("src/lib.rs")].decode() for files in (originals, revised))
        hook = "    fn client_player_logging_out("
        before, after = (lib.split(hook, 1) for lib in (original, updated))
        self.assertEqual(before[0], after[0])
        original_logout, original_rest = before[1].split("    fn item_tooltip(", 1)
        logout, rest = after[1].split("    fn item_tooltip(", 1)
        self.assertEqual(original_rest, rest)
        self.assertNotIn("s.outbox.clear()", original_logout)
        self.assertNotIn("INBOX.lock()", original_logout)
        self.assertIn("if let Ok(mut replies) = INBOX.lock() {\n            replies.clear();\n        }", logout)
        self.assertIn("with_state(|s| {\n            s.outbox.clear();\n            s.cheat = Cheat::Off;", logout)
        self.assertIn("s.recipe_work.clear();\n                s.pending = None;", logout)


if __name__ == "__main__":
    unittest.main()
