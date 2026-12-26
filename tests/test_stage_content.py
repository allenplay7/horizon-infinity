"""Offline synthetic staging tests. No game profiles are used."""

import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/stage-content.py"))
PACKAGE = TOOL["EXPAND"]["Package"]
PROFILE = TOOL["Profile"]


def pkg(mod_id, *, side="both", dependencies=None, resources=None, recipes=None):
    manifest = {"id": mod_id, "side": side, "version": "1.0.0", "dependencies": dependencies or {}}
    return PACKAGE(Path(f"{mod_id}.hmod"), manifest, resources or {}, recipes or [])


class ContentTrial(unittest.TestCase):
    def test_side_dependencies_and_alternatives(self):
        client = PROFILE("client", Path("guest"), {}, {}, b"")
        server = PROFILE("server", Path("dedicated"), {}, {}, b"")
        candidates = {
            "consumer": pkg("consumer", dependencies={"library": "^1.0"}),
            "library": pkg("library"),
            "client_only": pkg("client_only", side="client"),
            "server_addon": pkg("server_addon", side="server", dependencies={"client_only": "*"}),
            "alternate": pkg("alternate"),
        }
        records = {key: {} for key in candidates}
        records["library"]["alternatives"] = ["alternate"]
        accepted, rejected = TOOL["select_packages"](
            candidates, records, [client, server], {}, lambda key: (key == "alternate", key)
        )
        self.assertEqual(set(accepted), {"consumer", "library", "client_only"})
        self.assertIn("alternative already selected: library", rejected["alternate"])
        self.assertIn("dedicated: server_addon needs client_only", rejected["server_addon"])

    def test_conflicting_registration_recipe_and_cycle(self):
        recipe_a = ("shaped:one", "old_output", "old.json")
        recipe_b = ("shaped:one", "new_output", "new.json")
        resource = "data/example/horizon/item/sample.json"
        ordinary_tag = "data/minecraft/tags/item/example.json"
        old = pkg("old", resources={resource: False, ordinary_tag: True}, recipes=[recipe_a, ('["stonecutting", "stone", null]', "old_cut", "stone_a.json")])
        client = PROFILE("client", Path("guest"), {"old": old}, {"old": True}, b"")
        candidates = {
            "duplicate": pkg("duplicate", resources={resource: False}),
            "recipe": pkg("recipe", recipes=[recipe_b]),
            "merged": pkg("merged", resources={ordinary_tag: True}),
            "stone_variant": pkg("stone_variant", recipes=[
                ('["stonecutting", "stone", null]', "new_cut", "stone_b.json"),
            ]),
            "cycle_a": pkg("cycle_a", dependencies={"cycle_b": "*"}),
            "cycle_b": pkg("cycle_b", dependencies={"cycle_a": "*"}),
        }
        accepted, rejected = TOOL["select_packages"](
            candidates, {key: {} for key in candidates}, [client], {}, str
        )
        self.assertEqual(set(accepted), {"merged", "stone_variant"})
        self.assertIn("duplicate resource or registration", rejected["duplicate"])
        self.assertIn("conflicting recipe outputs", rejected["recipe"])
        self.assertIn("dependency cycle", rejected["cycle_a"])
        self.assertIn("dependency cycle", rejected["cycle_b"])

    def create_archive(self, directory, mod_id, *, side="both", extra=None):
        path = directory / f"{mod_id}.hmod"
        with ZipFile(path, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id="{mod_id}"\nversion="1.0.0"\napi="0.2"\nside="{side}"\n')
            if extra:
                archive.writestr(extra, "test")
        pin = {
            "id": mod_id, "game": "26.3", "api": "0.2", "side": side, "kind": "content",
            "file": path.name, "version": "1.0.0", "size": path.stat().st_size,
            "url": f"https://github.com/horizon-rust/horizon-mods/releases/download/{mod_id}-1.0.0/{path.name}",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "status": "feasible",
        }
        return path, pin

    def test_candidate_rejects_code_and_changed_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path, pin = self.create_archive(Path(directory), "blocked", extra="data/payload.class")
            with self.assertRaisesRegex(ValueError, "executable payload"):
                TOOL["inspect_candidate"]("blocked", pin, path)
            with self.assertRaisesRegex(ValueError, "registry pin"):
                TOOL["inspect_candidate"]("blocked", pin | {"sha256": "0" * 64}, path)

    def test_preflight_apply_and_idempotence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache, server, client, source = (root / name for name in ("cache", "server", "client", "source"))
            cache.mkdir()
            source.mkdir()
            for profile in (server, client):
                (profile / "horizon-mods").mkdir(parents=True)
                (profile / "horizon-mods.txt").write_bytes(b"# existing\r\nmod.disabled_old:false")
            required = {key: self.create_archive(cache, key)[1] for key in TOOL["REQUIRED"]}
            optional = dict([
                ("client_only", self.create_archive(cache, "client_only", side="client")[1]),
                ("disabled_old", self.create_archive(cache, "disabled_old")[1]),
            ])
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({
                "schema": 1, "target": {"game": TOOL["GAME"], "horizon": TOOL["BUILD"]},
                "packages": required | optional,
            }), encoding="utf8")
            profiles = [("server", server), ("client", client)]
            stage = TOOL["stage"]
            with patch.dict(stage.__globals__, {
                "read": lambda _: {"packages": required},
                "expected_base": lambda: ({}, {}, {}),
            }):
                before = stage(catalog, source, profiles, cache, offline=True)
                self.assertEqual(before["mode"], "preflight")
                self.assertFalse(list((client / "horizon-mods").glob("*.hmod")))
                self.assertIn("explicitly disables", before["rejected"]["disabled_old"])
                result = stage(catalog, source, profiles, cache, offline=True, apply=True)
                self.assertEqual(result["mode"], "applied")
                self.assertTrue((client / "horizon-mods/client_only.hmod").exists())
                self.assertFalse((server / "horizon-mods/client_only.hmod").exists())
                self.assertTrue((client / "horizon-mods/client_only.hmod").samefile(cache / "client_only.hmod"))
                flags = (client / "horizon-mods.txt").read_bytes()
                self.assertTrue(flags.startswith(b"# existing\r\nmod.disabled_old:false\r\n"))
                self.assertIn(b"mod.client_only:true\r\n", flags)
                repeated = stage(catalog, source, profiles, cache, offline=True, apply=True)
                self.assertEqual(set(repeated["new_archives_by_profile"].values()), {0})
                self.assertEqual((client / "horizon-mods.txt").read_bytes(), flags)


if __name__ == "__main__":
    unittest.main()
