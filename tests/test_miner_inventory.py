"""Exercise the matched Infinity Nexus patch verifier entirely offline."""
from hashlib import sha256, sha512
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/miner-inventory.py"))
DELTA = runpy.run_path(str(ROOT / "integrations/wasm/delta.py"))
CORE, MINER = TOOL["KEYS"]
SDK = "fixture-sdk"


def archive(files):
    result = io.BytesIO()
    with ZipFile(result, "w") as out:
        for name, data in files.items():
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            out.writestr(info, data)
    return result.getvalue()


def source_files(key, version, sdk=SDK):
    return {
        "horizon-mod.toml": (f'id = "{key}"\nversion = "{version}"\napi = "0.2"\nside = "both"\n\n').encode(),
        "Cargo.toml": f'[package.metadata.horizon]\nsdk = "{sdk}"\n'.encode(),
        "LICENSE": b"fixture license",
        "assets/sample/lang/en_us.json": b"{}",
        "src/lib.rs": b"// fixture",
    }


class MinerInventoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.patch = self.root / "integrations/miner"
        self.patch.mkdir(parents=True)
        self.pinfile = self.root / "pack/miner-inventory.json"
        self.pinfile.parent.mkdir()
        self.source_pins = {}
        self.release = {}
        self.reviewed = {}
        self.target_files = {}
        self.stock_bytes = {}
        self.prepare = {
            "SDK": SDK,
            "PINS": {},
            "sources": Mock(side_effect=lambda _stock, key: self.reviewed[key]),
        }
        self.frontier = {
            "BASE": {"read": Mock(return_value={
                "horizon": SDK, "game": "26.4.1", "sdk_files": {"surface.json": {}},
            })},
            "check_archive": runpy.run_path(str(ROOT / "tools/build-frontier.py"))["check_archive"],
            "load_sdk": Mock(return_value={"fixture": "surface"}),
            "surface_hashes": Mock(return_value=[("fixture-item", "hash")]),
            "check_sdk": Mock(),
        }
        workers = {
            "prepare.py": self.prepare,
            "build-frontier.py": self.frontier,
            "materialize.py": runpy.run_path(str(ROOT / "integrations/wasm/materialize.py")),
            "delta.py": DELTA,
        }
        patcher = patch.dict(TOOL["verify"].__globals__, {
            "ROOT": self.root, "PATCH": self.patch,
            "tool": lambda path: workers[path.name],
        })
        patcher.start()
        self.addCleanup(patcher.stop)

        for key, version in ((CORE, "1.0.1"), (MINER, "1.0.2")):
            old = archive(source_files(key, version))
            stock = self.cache / f"{key}.hmod"
            stock.write_bytes(old)
            self.stock_bytes[key] = old
            checksum = sha256(old).hexdigest()
            self.prepare["PINS"][key] = (version, checksum)
            self.source_pins[key] = {"url": f"https://example.test/{stock.name}", "version": version,
                                     "sha256": checksum, "api": "0.2"}
            self.reviewed[key] = source_files(key, version + "+infinity.1")
            # A small header fixture, never executed. Runtime code is covered by the published pin.
            module = b"\0asm\x01\0\0\0" + key.encode()
            link = {} if key == CORE else {CORE: self.release[CORE]["wasm_sha512"]}
            wasm_sha = sha512(module).hexdigest()
            self.release[key] = {
                "id": key, "file": f"{key}-{version}+infinity.1.hmod", "version": version + "+infinity.1",
                "source": {"file": stock.name, "version": version, "sha256": checksum},
                "sdk": SDK, "horizon": SDK, "game": "26.4.1", "side": "both", "kind": "wasm", "api": "0.2",
                "linked": link, "uses_sha256": None, "wasm_sha512": wasm_sha,
            }
            wasm_table = f'[wasm]\nsha512 = "{wasm_sha}"\ntoolchain = "fixture compiler"\n'
            if link:
                wasm_table += f'[wasm.linked]\n{CORE} = "{link[CORE]}"\n'
            self.target_files[key] = {
                **self.reviewed[key],
                "horizon-mod.toml": self.reviewed[key]["horizon-mod.toml"] + wasm_table.encode(),
                "mod.wasm": module,
            }
            self.write_delta(key)
        self.write_lock()

    def write_lock(self):
        self.pinfile.write_text(json.dumps(self.release), encoding="utf-8")

    def write_delta(self, key):
        target = archive(self.target_files[key])
        delta, _ = DELTA["make_delta"](self.stock_bytes[key], target)
        self.release[key].update(size=len(target), sha256=sha256(target).hexdigest(),
                                 delta_sha256=sha256(delta).hexdigest())
        (self.patch / f"{key}.delta").write_bytes(delta)

    def verify(self):
        return TOOL["verify"](self.cache, self.source_pins)

    def test_published_pair_and_world_zip_match_harvest_evidence(self):
        group = json.loads((ROOT / "pack/miner-inventory.json").read_bytes())
        results = json.loads((ROOT / "tests/outlands-drops.json").read_bytes())
        self.assertEqual(results["group"], {key: group[key]["sha256"] for key in (CORE, MINER)})
        self.assertEqual(results["feature_zip"], json.loads((ROOT / "pack/block-drops.json").read_bytes()))
        for key in (CORE, MINER):
            patch = (ROOT / f"integrations/miner/{key}.delta").read_bytes()
            self.assertEqual(sha256(patch).hexdigest(), group[key]["delta_sha256"])
            self.assertEqual(results["build"], group[key]["sdk"])
        self.assertEqual(group[MINER]["linked"], {CORE: group[CORE]["wasm_sha512"]})
        self.assertEqual(sum(results["checks"]["loot_tables"].values()), results["checks"]["direct_rolls"])
        self.assertEqual(results["checks"]["failed_rolls"], 0)
        for name in ("miner", "compact_miner"):
            row = results["player_breaks"][name]
            self.assertEqual(row["after"], row["loaded"])
            self.assertEqual(row["ground_stacks_after"], 0)
            self.assertEqual(row["machine_count_after"], 1)

    def test_materializes_both_then_reuses_verified_cache_without_sdk_reads(self):
        result = self.verify()
        self.assertEqual(set(result), {CORE, MINER})
        for key, (archive_path, digest) in result.items():
            self.assertEqual(archive_path.name, self.release[key]["file"])
            self.assertEqual(sha256(archive_path.read_bytes()).hexdigest(), digest)
            self.assertEqual((self.cache / self.release[key]["source"]["file"]).read_bytes(), self.stock_bytes[key])
        self.assertEqual(self.verify(), result)
        self.frontier["load_sdk"].assert_not_called()

    def test_refuses_missing_members_wrong_target_and_wrong_link_pin_before_materialization(self):
        with patch.dict(self.release[MINER], {"linked": {CORE: "wrong"}}):
            self.write_lock()
            with self.assertRaisesRegex(ValueError, "group link pin"):
                self.verify()
        with patch.dict(self.release[CORE], {"sdk": "wrong"}):
            self.write_lock()
            with self.assertRaisesRegex(ValueError, "identity or SDK pin"):
                self.verify()
        self.write_lock()
        with patch.dict(self.source_pins[MINER], {"sha256": "wrong"}):
            with self.assertRaisesRegex(ValueError, "Unexpected stock"):
                self.verify()
        self.release.pop(MINER)
        self.write_lock()
        with self.assertRaisesRegex(ValueError, "two pinned"):
            self.verify()
        self.prepare["sources"].assert_not_called()

    def test_refuses_rehashed_archive_with_wrong_embedded_link(self):
        files = self.target_files[MINER]
        files["horizon-mod.toml"] = files["horizon-mod.toml"].replace(
            self.release[CORE]["wasm_sha512"].encode(), b"0" * 128,
        )
        self.write_delta(MINER)
        self.write_lock()
        with self.assertRaisesRegex(ValueError, "Embedded WASM group link"):
            self.verify()

    def test_refuses_rehashed_archive_with_unreviewed_member_content(self):
        self.target_files[CORE]["LICENSE"] = b"different"
        self.write_delta(CORE)
        self.write_lock()
        with self.assertRaisesRegex(ValueError, "Unexpected Infinity Nexus rebuild input: LICENSE"):
            self.verify()

    def test_optional_usage_requires_exact_bytes_and_target_surface(self):
        usage = b'{"schema":1,"made_for":"fixture-sdk","entries":[{"id":"fixture-item","hash":"hash"}]}'
        self.target_files[MINER]["uses.json"] = usage
        self.write_delta(MINER)
        self.write_lock()
        with self.assertRaisesRegex(ValueError, "package members differ"):
            self.verify()
        self.release[MINER]["uses_sha256"] = "wrong"
        self.write_lock()
        with self.assertRaisesRegex(ValueError, "SDK usage record"):
            self.verify()
        self.release[MINER]["uses_sha256"] = sha256(usage).hexdigest()
        self.write_lock()
        self.verify()
        self.frontier["check_sdk"].assert_called_once_with(
            MINER, json.loads(usage), SDK, {SDK}, {"fixture-item": "hash"},
        )


if __name__ == "__main__":
    unittest.main()
