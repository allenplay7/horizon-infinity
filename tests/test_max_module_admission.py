"""Offline Max module ordering and registry-checker evidence tests."""
from graphlib import CycleError
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


GATE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_module_admission.py"))


def fixture():
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr("horizon-mod.toml", """id = "chapter"
version = "0.1.1"
api = "0.2"
side = "both"
capabilities = ["registries"]
[dependencies]
base = "=1.0.2-rc.1+art.3"
""")
    payload = buf.getvalue()
    pin = dict(kind="mod", version="0.1.1", sha256=sha256(payload).hexdigest())
    report = dict(**pin, api="0.2", id="chapter", side="both", capabilities=["registries"],
                  requires=[], wasm=False, size=len(payload), game=None,
                  dependencies=[dict(id="base", version="=1.0.2-rc.1")])
    return pin, payload, report


class ModuleAdmission(unittest.TestCase):
    def test_private_import_keeps_the_pack_lock_and_waits_for_native_approval(self):
        receipt = json.loads(Path(__file__).with_name("max-module-admission.json").read_bytes())
        lock = GATE["TAB"]["metadata"]("feedback")
        self.assertEqual(receipt["version"], lock["version"])
        self.assertEqual(receipt["catalog"], "private")
        self.assertEqual(set(receipt["modules"]), GATE["IDS"])
        self.assertEqual(receipt["checked_modules"], len(GATE["IDS"]))
        self.assertEqual((receipt["original_downloads_verified"], receipt["definitions"]), (4, 98))
        batches = receipt["proposed_order_after_clearance"]
        sequence = {key: i for i, batch in enumerate(batches) for key in batch}
        self.assertEqual(set(sequence), GATE["IDS"])
        self.assertEqual(sum(map(len, batches)), len(sequence))
        for key, item in receipt["modules"].items():
            for dep in item["modules"]:
                self.assertLess(sequence[dep], sequence[key])
        cli = receipt["stock_cli"]
        self.assertEqual(cli["sha256"], lock["sha256"])
        self.assertEqual(cli["public_downloads"], receipt["matched"])
        self.assertEqual((cli["verified"], cli["enabled"], cli["held_native"]), (119, 86, 33))
        self.assertEqual(cli["selection_checks"], 2)

    def test_cache_selects_numbered_archives_by_digest(self):
        pin, payload, _ = fixture()
        other = b"another locked Max archive"
        pins = {"chapter": pin, "other": dict(pin, sha256=sha256(other).hexdigest())}
        resolve = GATE["cached_modules"]
        with TemporaryDirectory() as directory, patch.dict(resolve.__globals__, IDS={"chapter"}):
            cache = Path(directory)
            chapter = cache / "043.hmod"
            chapter.write_bytes(payload)
            (cache / "044.HMOD").write_bytes(other)
            (cache / "042.hpack").write_bytes(b"ignored")
            self.assertEqual(resolve(cache, pins), {"chapter": chapter})

    def test_cache_rejects_missing_duplicate_and_changed_archives(self):
        pin, payload, _ = fixture()
        resolve = GATE["cached_modules"]
        with TemporaryDirectory() as directory, patch.dict(resolve.__globals__, IDS={"chapter"}):
            cache = Path(directory)
            pins = {"chapter": pin}
            with self.assertRaisesRegex(ValueError, "Missing exact cached modules: chapter"):
                resolve(cache, pins)
            chapter = cache / "043.hmod"
            chapter.write_bytes(payload)
            duplicate = cache / "044.hmod"
            duplicate.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "Duplicate cached archives for chapter"):
                resolve(cache, pins)
            duplicate.write_bytes(payload + b"changed")
            with self.assertRaisesRegex(ValueError, "does not match any selected Max pin: 044.hmod"):
                resolve(cache, pins)

    def test_normalized_ranges_do_not_relax_the_archive_lock(self):
        pin, payload, report = fixture()

        def verify(raw, **changes):
            return GATE["checked_dependencies"]("chapter", pin, raw, dict(ok=True, report=dict(report, **changes)))

        self.assertEqual(verify(payload), {"base": "=1.0.2-rc.1+art.3"})
        with self.assertRaisesRegex(ValueError, "Archive differs"):
            verify(payload + b"x")
        for changes in (dict(sha256="0" * 64), dict(side="client"), dict(wasm=True), dict(game="26.3"),
                        dict(dependencies=[dict(id="base", version="=1.0.2")]),
                        dict(jars=[dict(id="unexpected")])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify(payload, **changes)

    def test_all_originals_need_a_matching_verdict_and_exact_selection(self):
        original = dict(id="a", sha512="a" * 128, url="https://example.test/a.jar", take=["a", "b"])
        result = dict(original, status="verified")
        check = GATE["verified_references"]
        self.assertTrue(check([original], [result]))
        for changes in (dict(take=["a"]), dict(status="skipped"), dict(sha512="b" * 128)):
            self.assertFalse(check([original], [dict(result, **changes)]))

    def test_public_range_can_fit_while_wrong_bytes_still_block_the_whole_chain(self):
        deps = {"base": {"provider": "^1"}, "chapter": {"base": "=1.0.0"},
                "final": {"chapter": "=1.0.0"}, "free": {}, "extra": {}, "small": {}}
        pins = {key: dict(kind="mod", version="1.0.0", sha256="a" * 64) for key in [*deps, "provider"]}
        release = dict(version="1.0.0", game="26.4.1", file=dict(sha256="b" * 64))
        index = dict(schema=1, projects=[dict(id="provider", kind="mod", versions=[release])], revoked=[])
        plan = GATE["plan"](deps, pins, index)
        self.assertEqual(plan["modules"]["base"]["no_public_version_in_range"], [])
        self.assertEqual(plan["modules"]["final"]["including_inherited"], ["provider"])
        batches = plan["proposed_order_after_clearance"]
        self.assertTrue(all(1 <= len(batch) <= 3 for batch in batches))
        sequence = {key: i for i, batch in enumerate(batches) for key in batch}
        self.assertEqual(set(sequence), set(deps))
        self.assertLess(sequence["base"], sequence["chapter"])
        self.assertLess(sequence["chapter"], sequence["final"])
        index["revoked"] = [dict(id="provider", sha256="b" * 64)]
        plan = GATE["plan"](deps, pins, index)
        self.assertEqual(plan["modules"]["base"]["no_public_version_in_range"], ["provider"])
        release["file"]["sha256"] = pins["provider"]["sha256"]
        plan = GATE["plan"](deps, pins, index)
        self.assertEqual(plan["modules"]["final"]["including_inherited"], [])
        with self.assertRaisesRegex(ValueError, "outside Max"):
            GATE["plan"](dict(deps, base={"provider": "^2"}), pins, index)
        with self.assertRaises(CycleError):
            GATE["plan"](dict(deps, base={"final": "*"}), pins, index)
