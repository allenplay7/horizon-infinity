"""Check the Max content expansion against the original progression and sprite sources."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_registry_content.py"))
VERSIONS = TOOL["VERSIONS"]


def unpack(data):
    with ZipFile(BytesIO(data)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Damaged archive")
        return {name: archive.read(name) for name in archive.namelist()}


class MaxContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mods = TOOL["build"]()
        cls.pack, cls.payload = TOOL["candidate"](cls.mods)
        cls.original, cls.old = next(
            (p, data) for p, data in TOOL["EDITION"]["editions"]() if p["id"] == TOOL["MAX"])

    def test_exact_release_inherits_56_pins_and_six_overrides(self):
        self.assertEqual(self.mods, TOOL["build"]())
        self.assertEqual(self.pack["id"], "horizon_infinity_max")
        self.assertEqual(self.pack["version"], "0.1.0-rc.2")
        self.assertEqual(len(self.pack["mods"]), 59)
        self.assertEqual(self.pack["mods"][:56], self.original["mods"])
        base = unpack(self.old)
        expanded = unpack(self.payload)
        self.assertEqual(tomllib.loads(expanded.pop("horizon-modpack.toml").decode()), self.pack)
        del base["horizon-modpack.toml"]
        self.assertEqual(len(base), 6)
        self.assertEqual(expanded, base)
        for pin in self.pack["mods"][56:]:
            self.assertEqual(pin["version"], VERSIONS[pin["id"]])
            self.assertEqual(pin["sha256"], sha256(self.mods[pin["id"]]).hexdigest())

    def test_original_core_items_with_bundled_art(self):
        source = ROOT / "mods/infinity-core"
        content = unpack(self.mods["infinity_core"])
        for rel in ("recipe/relay", "recipe/infinity_core", "horizon/item/relay",
                    "horizon/item/infinity_core"):
            name = f"data/infinity_core/{rel}.json"
            self.assertEqual(json.loads(content[name]), json.loads((source / name).read_bytes()))
        art = unpack(TOOL["ART"]["prepare"]())
        for item in ("infinity_core", "relay"):
            for rel in (f"items/{item}.json", f"models/item/{item}.json", f"textures/item/{item}.png"):
                name = f"assets/infinity_core/{rel}"
                self.assertEqual(content[name], art[name])
        self.assertEqual(sum(name.endswith(".png") for name in content), 2)

    def test_all_fifteen_rewards_keep_save_ids_and_values(self):
        quests = TOOL["QUESTS"]
        goals = quests["build_advancements"](quests["load_catalog"]())
        expected = {k: v for k, v in goals.items() if k.split(":")[0] in VERSIONS}
        actual = {}
        for key in ("infinity_expedition", "infinity_expedition_core"):
            for name, content in unpack(self.mods[key]).items():
                if name.endswith(".json"):
                    self.assertTrue(name.startswith(f"data/{key}/advancement/"))
                    actual[f"{key}:{Path(name).stem}"] = json.loads(content)
        self.assertEqual(expected, actual)
        rewards = [item["rewards"]["experience"] for item in actual.values() if "rewards" in item]
        self.assertEqual((len(rewards), sum(rewards)), (15, 261))

    def test_reject_missing_content_or_unsupported_dependency(self):
        with self.assertRaises(ValueError):
            TOOL["candidate"]({k: v for k, v in self.mods.items() if k != TOOL["CORE"]})
        docs = unpack(self.mods[TOOL["CORE"]])
        docs["horizon-mod.toml"] += b'other = "^1"\n'
        with self.assertRaisesRegex(ValueError, "other"):
            TOOL["candidate"]({**self.mods, TOOL["CORE"]: TOOL["archive"](docs)})

    def base_index(self):
        index = {"schema": 1, "generated": "2026-12-28T10:00:00Z", "revoked": [], "projects": []}
        for pin in self.original["mods"]:
            version = dict(api="0.2", game="26.4.1", version=pin["version"], file={"sha256": pin["sha256"]})
            index["projects"].append(dict(id=pin["id"], kind="mod", versions=[version]))
        return index

    def public_index(self):
        index = self.base_index()
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "review"
            TOOL["stage"](directory, index=index)
            index = json.loads((directory / "index.json").read_bytes())
        for entry in index["projects"][-4:]:
            record = entry["versions"][0]
            name = record["file"]["name"]
            tag = f"{entry['id']}-{record['version']}"
            record["file"]["url"] = f"https://github.com/horizon-rust/horizon-mods/releases/download/{tag}/{name}"
        return index

    def test_public_checks_preserve_index_and_require_original_dependency_policy(self):
        index = self.public_index()
        projects = {p["id"]: p for p in index["projects"]}
        record = projects[TOOL["CHAPTER"]]["versions"][0]
        record["dependencies"].reverse()
        record["file"]["signature"] = "optional"
        before = deepcopy(index)
        self.assertTrue(TOOL["verify_max_index"](self.pack, index))
        self.assertEqual(index, before)
        with self.assertRaisesRegex(ValueError, "dependencies"):
            TOOL["EDITION"]["BUILD"]["verify_index"](self.pack, index)
        index["projects"].pop()
        self.assertFalse(TOOL["verify_max_index"](self.pack, index))
        index["projects"][0]["versions"][0]["dependencies"] = record["dependencies"]
        with self.assertRaisesRegex(ValueError, "dependencies"):
            TOOL["verify_max_index"](self.pack, index)

    def test_file_and_dependency_records_must_match_data_mod_manifests(self):
        index = self.public_index()
        projects = {p["id"]: p for p in index["projects"]}
        core = projects[TOOL["CORE"]]["versions"][0]
        exp = projects[TOOL["BASE"]]["versions"][0]
        chapter = projects[TOOL["CHAPTER"]]["versions"][0]
        dep = chapter["dependencies"][0]
        for obj, key, value in (
            (core, "game", "26.3"), (exp, "side", "client"), (chapter, "api", "0.3"),
            (core, "capabilities", ["registries", "files"]), (exp, "wasm", {}),
            (chapter, "native", {}), (exp, "requires", [self.pack["mods"][0]]),
            (core, "dependencies", []), (exp, "dependencies", None),
            (chapter, "dependencies", [dep, dep]), (core, "dependencies", [dep]),
            (dep, "version", "^1"), (dep, "id", "other"), (dep, "sha256", "0" * 64),
            (core["file"], "url", "file:///not-published.hmod"),
            (core["file"], "name", "other.hmod"), (exp["file"], "size", 0),
            (chapter["file"], "sha256", "0" * 64),
            (projects[TOOL["MAX"]]["versions"][0], "requires", self.original["mods"]),
        ):
            with self.subTest(key=key, value=value):
                previous = obj.copy()
                obj[key] = value
                with self.assertRaises(ValueError):
                    TOOL["verify_max_index"](self.pack, index)
                obj.clear()
                obj.update(previous)

    def test_reject_revoked_or_duplicate_projects_and_substituted_pins(self):
        index = self.public_index()
        core = next(p for p in index["projects"] if p["id"] == TOOL["CORE"])
        for project in (core, index["projects"][-1]):
            for revocation in ({"id": project["id"]},
                               {"id": project["id"], "sha256": project["versions"][0]["file"]["sha256"]}):
                with self.subTest(revocation=revocation), self.assertRaisesRegex(ValueError, "revoked"):
                    TOOL["verify_max_index"](self.pack, dict(index, revoked=[revocation]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            TOOL["verify_max_index"](self.pack, dict(index, projects=index["projects"] + [core]))
        with self.assertRaisesRegex(ValueError, "manifest"):
            TOOL["verify_max_index"](dict(self.pack, mods=self.pack["mods"][:-1]), index)
        core["versions"] *= 2
        with self.assertRaisesRegex(ValueError, "one matching version"):
            TOOL["verify_max_index"](self.pack, index)
        index["projects"].remove(core)
        with self.assertRaisesRegex(ValueError, "Unpublished"):
            TOOL["verify_max_index"](self.pack, index)

    def test_read_only_checks_local_files_and_separates_public_urls(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "private"
            TOOL["stage"](folder, index=self.base_index())
            public = self.public_index()
            private = json.loads((folder / "index.json").read_bytes())
            self.assertIn("private", TOOL["check"](folder))
            self.assertIn("is listed", TOOL["check"](folder, index=public))
            with self.assertRaisesRegex(ValueError, "archive metadata"):
                TOOL["check"](folder, index=private)
            private["projects"][-1]["versions"][0]["file"]["url"] = "file:///another.hpack"
            with self.assertRaisesRegex(ValueError, "private Max"):
                TOOL["verify_max_index"](self.pack, private, files=folder / "files")
            for archive in (folder / "files").iterdir():
                original = archive.read_bytes()
                archive.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Staged file"):
                    TOOL["check"](folder)
                self.assertEqual(archive.read_bytes(), b"changed")
                archive.write_bytes(original)

    def test_private_index_is_scoped_and_leaves_original_folder_intact(self):
        index = self.base_index()
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Max test"
            TOOL["stage"](folder, index=index, drafts=True)
            preview = json.loads((folder / "index.json").read_bytes())
            projects = {p["id"]: p for p in preview["projects"]}
            self.assertEqual(len(projects), 60)
            self.assertEqual(projects[TOOL["MAX"]]["versions"][0]["requires"], self.pack["mods"])
            for key in VERSIONS:
                record = tomllib.loads((folder / f"registry/mods/{key}.toml").read_text(encoding="utf8"))
                self.assertEqual(record["license"], TOOL["PENDING"])
                self.assertEqual(record["id"], key)
                self.assertTrue((folder / "registry" / record["icon"]).is_file())
                self.assertEqual(record["versions"][0]["sha256"], sha256(self.mods[key]).hexdigest())
                self.assertEqual(projects[key]["versions"][0]["file"]["name"],
                                 record["versions"][0]["file"])
            with self.assertRaises(FileExistsError):
                TOOL["stage"](folder)
            index["revoked"].append({"id": TOOL["CORE"]})
            with self.assertRaisesRegex(ValueError, "revocation"):
                TOOL["stage"](folder / "revoked", index=index)
            self.assertFalse((folder / "revoked").exists())
