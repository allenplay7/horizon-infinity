from hashlib import sha256
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from zipfile import ZipFile


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_registry_plan.py"))
PACK = TOOL["PACK"]
SHA = "a" * 64
PIN = dict(kind="mod", version="1.0.0", sha256=SHA)
PACK_PIN = dict(PIN, kind="modpack")


def project(key="sample", version="1.0.0", sha=SHA, **extra):
    row = dict(version=version, file=dict(sha256=sha, url="https://example.invalid/file"), game="26.4.1")
    return dict(id=key, kind="mod", versions=[row], owners=["Maintainer"], **extra)


def index(*projects):
    return dict(schema=1, projects=list(projects), revoked=[])


def classify(registry, **pin):
    return TOOL["classify"]({"sample": PIN | pin}, registry)


class TestReleasePlan(unittest.TestCase):
    def test_exact_signed_file(self):
        p = project()
        p["key"] = "publisher"
        p["versions"][0]["file"]["signature"] = "fixture-signature"
        report = classify(index(p))
        self.assertEqual((report["matched"], report["signed_matches"]), (1, 1))
        self.assertFalse(report["missing"])

    def test_replacement_needs_publisher(self):
        p = project()
        p["key"] = "publisher"
        result = classify(index(p), version="1.0.1")
        self.assertEqual(result["owner_signatures"], ["sample"])
        self.assertEqual(result["missing"]["sample"]["owners"], ["Maintainer"])
        self.assertEqual(result["reasons"], {"version": 1})

    def test_a_local_delivery_index_cannot_count_as_public(self):
        p = project()
        p["versions"][0]["file"]["url"] = "file:///sample.hmod"
        with self.assertRaisesRegex(ValueError, "public download URL"):
            classify(index(p))
        pack = dict(project(PACK), kind="modpack")
        del pack["versions"][0]["file"]["url"]
        with self.assertRaisesRegex(ValueError, "public download URL"):
            TOOL["pack_problem"]({"sample": PIN}, PACK_PIN, index(project(), pack))

    def test_missing_signature_on_exact_match(self):
        p = project()
        p["key"] = "publisher"
        with self.assertRaisesRegex(ValueError, "missing publisher signature"):
            classify(index(p))

    def test_same_version_conflict(self):
        result = classify(index(project(sha="f" * 64)))
        self.assertEqual(result["occupied_versions"], ["sample"])
        self.assertEqual(result["matched"], 0)

    def test_suffix_even_if_unlisted(self):
        report = classify(index(), version="0.1.0+private.1")
        self.assertEqual(report["build_suffixes"], ["sample"])
        self.assertEqual(report["reasons"], {"unlisted": 1})

    def test_bad_game_and_bad_kind_are_not_exact(self):
        p = project()
        p["versions"][0]["game"] = "26.2"
        self.assertEqual(classify(index(p))["matched"], 0)
        self.assertEqual(classify(index(project()), kind="native-mod")["matched"], 0)

    def test_revoked_project_and_archive(self):
        for item in [dict(id="sample"), dict(id="sample", sha256=SHA)]:
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, "Revoked"):
                classify(dict(index(project()), revoked=[item]))

    def test_ambiguous_row(self):
        p = project()
        p["versions"] *= 2
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            classify(index(p))

    def test_lock_needs_every_id_exactly_once(self):
        row = dict(id="sample", version="1.0.0", sha256=SHA)
        doc = dict(id=PACK, format=1, game="26.4.1", mods=[row])
        kinds = dict(sample="mod")
        self.assertEqual(TOOL["lock"](doc, kinds), {"sample": PIN})
        for rows in ([], [row, row], [dict(row, id="other")], [dict(row, sha256="0")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                TOOL["lock"](dict(doc, mods=rows), kinds)

    def test_pack_required_even_if_all_mods_available(self):
        self.assertEqual(TOOL["pack_problem"]({"sample": PIN}, PACK_PIN, index(project())), "unlisted")

    def test_release_must_list_exact_requirements(self):
        pack = dict(project(PACK), kind="modpack")
        pins = {"sample": PIN}
        def problem(rows):
            pack["versions"][0]["requires"] = rows
            return TOOL["pack_problem"](pins, PACK_PIN, index(project(), pack))
        dep = dict(id="sample", version="1.0.0", sha256=SHA)
        self.assertIsNone(problem([dep]))
        self.assertEqual(problem([]), "requires")
        self.assertEqual(problem([dep, dep]), "requires")
        self.assertTrue(problem([dict(dep, sha256="f" * 64)]))
        pack["key"] = "publisher"
        self.assertEqual(problem([dep]), "signature")

    def test_digest_checked_before_opening_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index.json"
            path.write_text(json.dumps(index()), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest"):
                TOOL["plan"](path.with_name("missing.hpack"), path, "0" * 64)


class RegisteredPackSelection(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home = Path(root.name) / "home"
        self.home.mkdir()
        self.current = self.home.parent / f"{PACK}-1.1.0.hpack"
        self.old = self.home.parent / f"{PACK}-1.0.0.hpack"
        self.old.write_bytes(b"previous")
        self.current.write_bytes(b"active")
        self.row = {"version": "1.1.0", "sha256": sha256(b"active").hexdigest()}
        self.read = runpy.run_path(str(Path(TOOL["__file__"]).with_name("max_registered.py")))["registered_archive"]

    def test_old_archive_does_not_obscure_the_selected_one(self):
        self.assertEqual(self.read(self.home, self.row), b"active")
        self.assertEqual(self.old.read_bytes(), b"previous")

    def test_in_place_update_checks_live_pack_and_mod_despite_old_archive(self):
        mods = self.home / "horizon-mods"
        mods.mkdir()
        with ZipFile(self.current, "w") as pack:
            pack.writestr("overrides/options.txt", "test")
        (self.home / "options.txt").write_text("test", encoding="utf-8")
        mod = mods / "sample.hmod"
        with ZipFile(mod, "w") as archive:
            archive.writestr("horizon-mod.toml", 'id="sample"\nversion="1.0.0"\n')
        digest = sha256(mod.read_bytes()).hexdigest()
        data = self.current.read_bytes()
        row = dict(self.row, id=PACK, mods=["sample 1.0.0"], sha256=sha256(data).hexdigest())
        (self.home.parent / "pack.json").write_text(json.dumps(row), encoding="utf-8")
        entries = [dict(project="sample", verdict="Unsigned")]
        (self.home / "mod-browser.json").write_text(json.dumps(dict(entries=entries)), encoding="utf-8")
        args = (self.home, {"sample": dict(PIN, sha256=digest)}, index(project(sha=digest)),
                dict(version="1.1.0", missing={}, signed_matches=0), data)
        self.assertEqual(TOOL["check_install"](*args)["verified_files"], 1)
        mod.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "Changed file: sample"):
            TOOL["check_install"](*args)

    def test_other_file_cannot_mask_a_missing_or_corrupt_install(self):
        self.old.write_bytes(b"active")
        self.current.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "archive differs"):
            self.read(self.home, self.row)
        self.current.unlink()
        with self.assertRaises(ValueError):
            self.read(self.home, self.row)

    def test_version_is_a_label_not_a_path(self):
        for value in ("../1.1.0", "nested/1", "1:2", None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "archive version"):
                self.read(self.home, dict(self.row, version=value))
