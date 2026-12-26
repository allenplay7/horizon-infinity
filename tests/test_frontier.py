"""Offline checks for the Frontier archive and its compatibility gates."""

import hashlib
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FRONTIER = runpy.run_path(str(ROOT / "tools/build-frontier.py"))
READ = FRONTIER["BASE"]["read"]


class FrontierTests(unittest.TestCase):
    def test_manifest_preserves_e2_and_adds_only_reviewed_standalone_pins(self):
        previous = READ("pack/pack.lock.json") | READ("pack/expansion.lock.json")["mods"]
        lock = READ("pack/frontier.json")["packages"]
        manifest = tomllib.loads(FRONTIER["render_manifest"](previous | lock).decode())
        self.assertEqual((manifest["version"], manifest["game"]), ("0.1.0-experimental.3", "26.4.1"))
        packaged = {mod["id"]: mod for mod in manifest["mods"]}
        self.assertEqual(len(packaged), 43)
        self.assertTrue({
            "additional_lights", "betterfortresses", "mostructures", "right_click_crops",
            "mcwpaths", "mcwfences", "silentgems", "vastores", "vastunify", "underground_villages",
        } <= packaged.keys())
        self.assertTrue({
            "betterendisland", "cratedelight", "ends_delight", "nethersdelight", "oceansdelight",
        }.isdisjoint(packaged))
        for mod_id, pin in previous.items():
            if mod_id != "papillon_combat":
                self.assertEqual(packaged[mod_id]["sha256"], pin["sha256"])
        self.assertEqual(packaged["papillon_combat"]["version"], "1.1.0")
        self.assertEqual(lock["right_click_crops"]["game"], "26.3")

    def test_catalog_gate_rejects_native_dependency_and_changed_pin(self):
        frontier = READ("pack/frontier.json")
        previous = READ("pack/pack.lock.json") | READ("pack/expansion.lock.json")["mods"]
        catalog = READ("database/content-catalog.json")["packages"]
        validate = FRONTIER["check_content_scope"]
        validate(frontier, previous, catalog)
        changed = catalog | {"mcwpaths": catalog["mcwpaths"] | {"dependencies": {"native_only": "*"}}}
        with self.assertRaisesRegex(ValueError, "requires non-standalone package"):
            validate(frontier, previous, changed)
        changed = catalog | {"mcwpaths": catalog["mcwpaths"] | {"sha256": "0" * 64}}
        with self.assertRaisesRegex(ValueError, "does not match its audited"):
            validate(frontier, previous, changed)

    def test_stonecutter_choices_are_allowed_and_other_recipe_collisions_fail(self):
        Package = FRONTIER["EXPAND"]["Package"]
        def recipe(name, signature, output):
            return Package(Path(name), {"id": name, "version": "1.0.0"}, {}, [(signature, output, name)])
        stone = '["stonecutting","stone",null]'
        FRONTIER["verify"]([recipe("a", stone, "one"), recipe("b", stone, "two")], {"b": {}})
        shaped = '["crafting_shaped",["stone"],null]'
        with self.assertRaisesRegex(ValueError, "Conflicting recipe"):
            FRONTIER["verify"]([recipe("a", shaped, "one"), recipe("b", shaped, "two")], {"b": {}})

    def test_registry_gate_rejects_unknown_game_unpinned_and_revoked_release(self):
        pin = READ("pack/frontier.json")["packages"]["additional_lights"]
        authorize = FRONTIER["check_registry"]
        project = {"kind": "mod", "versions": [pin]}
        authorize("additional_lights", pin, project)
        for changed, registry in (
            (pin | {"game": "26.2"}, project),
            (pin | {"sha256": "0" * 64}, project),
            (pin, {"kind": "mod", "versions": [pin | {"revoked": "blocked"}]}),
        ):
            with self.subTest(pin=changed, project=registry):
                with self.assertRaises(ValueError):
                    authorize("additional_lights", changed, registry)

    def test_previous_game_rejects_internals_and_unreviewed_wasm(self):
        pin = {"game": "26.3"}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.hmod"
            for manifest, reason in (
                ('[internals]\ngame = "26.3"', "relies on game internals"),
                ('[wasm]\nsha512 = "test"', "missing a reviewed cross-game WASM SDK"),
            ):
                with self.subTest(manifest=manifest):
                    with ZipFile(path, "w") as archive:
                        archive.writestr("horizon-mod.toml", manifest)
                    with self.assertRaisesRegex(ValueError, reason):
                        FRONTIER["check_archive"]("test", pin | {"size": path.stat().st_size}, path)

    def test_sdk_gate_rejects_unlisted_sdk_or_changed_usage(self):
        uses = {"schema": 1, "made_for": "older", "entries": [{"id": "type:Item", "hash": "exact"}]}
        check_sdk = FRONTIER["check_sdk"]
        check_sdk("test", uses, "older", {"older"}, {"type:Item": "exact"})
        with self.assertRaisesRegex(ValueError, "compatible SDK"):
            check_sdk("test", uses, "older", {"current"}, {"type:Item": "exact"})
        with self.assertRaisesRegex(ValueError, "changed SDK surface"):
            check_sdk("test", uses, "older", {"older"}, {"type:Item": "changed"})

    def test_dist_contains_only_manifest_and_matching_checksum(self):
        path = ROOT / "dist/horizon-infinity-0.1.0-experimental.3.hpack"
        checksum = path.with_suffix(".hpack.sha256").read_text().split()
        self.assertEqual(checksum, [hashlib.sha256(path.read_bytes()).hexdigest(), path.name])
        pins = READ("pack/pack.lock.json") | READ("pack/expansion.lock.json")["mods"]
        pins |= READ("pack/frontier.json")["packages"]
        with ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), ["horizon-modpack.toml"])
            self.assertEqual(archive.read("horizon-modpack.toml"), FRONTIER["render_manifest"](pins))


if __name__ == "__main__":
    unittest.main()
