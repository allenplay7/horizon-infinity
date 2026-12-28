"""Verify the active Workshop recipe model and its packaged silver repair."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-workshop-economy.py"))
SILVER = runpy.run_path(str(ROOT / "tools/workshop-silver.py"))
PIN = json.loads((ROOT / "pack/workshop-silver.json").read_bytes())
REPORT = json.loads((ROOT / "tests/workshop-economy.json").read_bytes())
CACHE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
REGIONS = CACHE / "regions_unexplored.hmod"
ORES = CACHE / "vastores-0.4.1.hmod"
QA = os.getenv("INFINITY_OUTLANDS_CPU_DIR")


def parsed(name, inputs, pattern=None):
    row = {"type": "crafting_shapeless", "ingredients": inputs, "result": name}
    if pattern:
        row = {"type": "crafting_shaped", "key": inputs, "pattern": pattern, "result": name}
    result, status = TOOL["E"]["parse_recipe"](name, "fixture", row, set())
    assert status == "active"
    return result


class WorkshopEconomyTests(unittest.TestCase):
    def test_infusion_uses_exact_grid_and_resolved_catalysts(self):
        ns = "mysticalagriculture:"
        item = ns + "prudentium_essence"
        regular, master = ns + "infusion_crystal", ns + "master_infusion_crystal"
        keys = {"E": ns + "inferium_essence", "X": "#test:crystals"}
        grid = [" E ", "EXE", " E "]
        upgrade = parsed(item, keys, grid)
        bad = [parsed(item, keys, ["E E", " X ", "E E"]),
               parsed(item, keys, ["EE", "EX"]),
               parsed(item, [keys["E"]] * 4 + [keys["X"]])]
        check = TOOL["infusion_recipes"]
        self.assertFalse(any(check([upgrade], {})["tiers"][item]["with_crystal"].values()))
        tags = {"test:crystals": {regular}}
        found = check([upgrade] + bad, tags)["tiers"][item]
        self.assertEqual(found["with_crystal"], {regular: [item], master: []})
        tags["test:crystals"].add(master)
        self.assertEqual(check([upgrade], tags)["tiers"][item]["with_crystal"][master], [item])

    def test_crystal_recipes_distinguish_the_gemstone_and_diamond(self):
        ns = "mysticalagriculture:"
        regular, master = ns + "infusion_crystal", ns + "master_infusion_crystal"
        pattern = ["ESE", "SXS", "ESE"]
        keys = {"E": ns + "inferium_essence", "S": ns + "prosperity_shard", "X": "#c:gems/diamond"}
        higher = dict(keys, E=ns + "supremium_essence", X=ns + "supremium_gemstone")
        recipes = [parsed(regular, keys, pattern), parsed(master, higher, pattern),
                   parsed(master, dict(higher, X=regular), pattern)]
        check = TOOL["infusion_recipes"]
        self.assertEqual(check(recipes, {})["crystals"], {regular: [], master: [master]})
        tags = {"c:gems/diamond": {"minecraft:diamond"}}
        self.assertEqual(check(recipes, tags)["crystals"], {regular: [regular], master: [master]})

    def test_installed_essence_recipes_only_go_down(self):
        data = REPORT["infusion_recipes"]
        self.assertFalse(any(data["crystals"].values()))
        self.assertEqual(len(data["tiers"]), 4)
        for higher, row in data["tiers"].items():
            self.assertFalse(any(row["with_crystal"].values()))
            self.assertEqual(row["reverse"], [higher + "_uncraft"])
            expected = [recipe for other in data["tiers"].values() if other["from"] == higher
                        for recipe in other["reverse"]]
            self.assertEqual(row["all_output_recipes"], expected)

    def test_concrete_overlap_matching_and_mirroring(self):
        tags = {"c:metal": {"m:a", "m:b"}}
        mixed = parsed("m:1", ["#c:metal", "m:a"])
        same = parsed("m:2", {"X": "m:a", "Y": "m:b"}, ["YX"])
        vertical = parsed("m:3", {"A": "m:a", "B": "m:b"}, ["A", "B"])
        horizontal = parsed("m:4", {"A": "#c:metal", "B": "m:b"}, ["AB"])
        incompatible = parsed("m:5", ["m:b", "m:b"])
        pairs = TOOL["shared_inputs"]([mixed, same, vertical, horizontal, incompatible], tags)
        self.assertEqual({tuple(p["recipes"]) for p in pairs},
                         {("m:1", "m:2"), ("m:1", "m:3"), ("m:1", "m:4"), ("m:2", "m:4"), ("m:4", "m:5")})
        self.assertEqual(pairs[0]["items"], {"m:a": 1, "m:b": 1})
        self.assertFalse(TOOL["shared_inputs"]([mixed, same], {}))

    def test_record_requires_positive_answers_for_every_id_and_membership(self):
        plan = {"items": ["m:output"], "tags": {"c:metal": ["m:a", "m:b"]}}
        ids = {"m:output": True, "#c:metal": True}
        matches = {"m:a": {"c:metal": True}, "m:b": {"c:metal": True}}
        record = TOOL["probe_record"](plan, {}, (ids, matches))
        self.assertEqual(record["memberships"], 2)
        self.assertNotEqual(record, TOOL["probe_record"](plan, {"world": "different"}))
        for bad_ids, bad_matches in [
            ({}, matches), (dict(ids, **{"#c:metal": False}), matches),
            (ids, {"m:a": {"c:metal": True}}),
            (ids, {**matches, "m:b": {"c:metal": "absent"}}),
            (ids, {**matches, "m:a": {"c:metal": False}}),
        ]:
            with self.assertRaises(ValueError):
                TOOL["probe_record"](plan, {}, (bad_ids, bad_matches))

    def test_only_the_reviewed_client_model_filter_can_reuse_server_probes(self):
        pin = json.loads((ROOT / "pack/workshop-xnet-models.json").read_bytes())
        original = {"native": {"xnet": pin["xnet"]}, "resources": {pin["file"]: pin["original"]}}
        filtered = {"native": original["native"], "resources": {pin["file"]: pin["sha256"]}}
        plan = {}
        TOOL["analyze"]([], set(), {}, evidence=({}, None), plan_out=plan)
        record = TOOL["probe_record"](plan, {"profile": original})

        def check(profile):
            return TOOL["analyze"]([], set(), {}, evidence=({"profile": profile}, record))["recorded_server_checks"]

        self.assertNotIn("client_resource_difference", check(original))
        self.assertEqual(check(filtered)["client_resource_difference"], "XNet blockstate filters only")
        self.assertEqual(filtered["resources"][pin["file"]], pin["sha256"])
        self.assertIsNone(check(filtered | {"native": {"xnet": "other"}}))
        self.assertIsNone(check(filtered | {"server": {"extra": "other"}}))
        self.assertIsNone(check(filtered | {"resources": {pin["file"]: "unreviewed"}}))

    def test_confirmed_optional_tag_exposes_conflict_only_in_matching_profile(self):
        rows = [("test", "data/c/tags/item/metal.json", {"values": [{"id": "m:a", "required": False}]})]
        for name, term in (("one", "m:a"), ("two", "#c:metal")):
            rows.append(("test", f"data/m/recipe/{name}.json",
                         {"type": "crafting_shapeless", "ingredients": [term], "result": "m:" + name}))
        plan = {}
        TOOL["analyze"](rows, {"m"}, {}, evidence=({}, None), plan_out=plan)
        self.assertEqual(plan["tags"], {"c:metal": ["m:a"]})
        record = TOOL["probe_record"](plan, {})
        found = TOOL["analyze"](rows, {"m"}, {}, evidence=({}, record))
        self.assertEqual(len(found["recorded_server_checks"]["shared_inputs"]), 1)
        self.assertIsNone(TOOL["analyze"](rows, {"m"}, {}, evidence=({"profile": 1}, record))["recorded_server_checks"])

    def test_stopped_audit_uses_reviewed_native_options(self):
        workshop = TOOL["load"]("tools/install-workshop.py")
        for seeds in (False, True):
            for quarry in (False, True):
                projects = workshop["projects"](atm_seeds=seeds, safe_quarry=quarry)
                hashes = {k: v["sha256"] for k, v in projects.items()}
                receipt = {"native": hashes.copy()}
                self.assertEqual(workshop["installed_projects"](receipt["native"]), projects)
                self.assertEqual(receipt["native"], hashes)
        with self.assertRaisesRegex(ValueError, "reviewed build"):
            workshop["installed_projects"]({**hashes, "xnet": "0" * 64})
        for option in ("SEEDS", "QUARRY"):
            key = workshop[option]["MOD"]
            for invalid in ({**hashes, key: "0" * 64},
                            {k: v for k, v in hashes.items() if k != key}):
                with self.assertRaises(ValueError):
                    workshop["installed_projects"](invalid)

    def test_saved_order_wins_before_conditions(self):
        path = "data/m/recipe/part.json"
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp)
            packs = world / "datapacks"
            packs.mkdir()
            pins = {}
            for name in ("first.zip", "last.zip"):
                row = {"type": "crafting_shapeless", "ingredients": ["m:a"], "result": "m:b"}
                if name == "first.zip":
                    row["neoforge:conditions"] = [{"type": "neoforge:mod_loaded", "modid": "absent"}]
                with ZipFile(packs / name, "w") as archive:
                    archive.writestr("pack.mcmeta", "{}")
                    archive.writestr(path, json.dumps(row))
                pins[name] = hashlib.sha256((packs / name).read_bytes()).hexdigest()
            saved = ["vanilla", "file/last.zip", "file/first.zip"]
            with patch.dict(TOOL["WORLD"], world_packs=lambda _: saved):
                ordered = TOOL["ordered_zips"](world, pins)
                docs, replaced = TOOL["layer_world"]([], ordered)
                self.assertEqual(replaced, {"first.zip": 1})
                self.assertEqual(TOOL["analyze"](docs, set(), {})["recipes_checked"], 0)
                saved.pop()
                with self.assertRaisesRegex(ValueError, "every Workshop"):
                    TOOL["ordered_zips"](world, pins)

    def test_unmodeled_layers_do_not_get_a_clean_report(self):
        tag = "data/c/tags/item/gems/ruby.json"
        with self.assertRaisesRegex(ValueError, "replacement"):
            TOOL["layer_world"]([("test", tag, {"replace": True, "values": []})], [])
        with self.assertRaisesRegex(ValueError, "condition"):
            TOOL["analyze"]([("test", tag, {"conditions": ["custom"]})], set(), {})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            path = "data/m/recipe/part.json"
            TOOL["layer_world"]([("a", path, {}), ("b", path, {"result": "other"})], [])

    def test_salt_upgrade_appends_only_the_block_tag(self):
        encoded = b'{"replace": false, "values": ["expandeddelight:salt_ore", "expandeddelight:deepslate_salt_ore"]}'
        original = BytesIO()
        with ZipFile(original, "w") as archive:
            archive.writestr("pack.mcmeta", b"existing metadata")
            archive.writestr("data/c/tags/item/ores/salt.json", encoded)
        after = SILVER["_append_salt_tag"](original.getvalue())
        with ZipFile(original) as old, ZipFile(BytesIO(after)) as new:
            self.assertEqual(new.namelist(), old.namelist() + [SILVER["SALT_TAG"]])
            self.assertEqual(after[:old.start_dir], original.getvalue()[:old.start_dir])
            for name in old.namelist():
                self.assertEqual(new.read(name), old.read(name))
            self.assertEqual(new.read(SILVER["SALT_TAG"]), encoded)
            self.assertEqual(new.getinfo(SILVER["SALT_TAG"]).create_system, 0)
        with self.assertRaisesRegex(ValueError, "already has the salt ore block tag"):
            SILVER["_append_salt_tag"](after)

    @unittest.skipUnless(REGIONS.is_file() and ORES.is_file(), "needs the two pinned archive inputs")
    def test_stock_and_silver_upgrade_preserve_regions_recipes(self):
        generate = runpy.run_path(str(ROOT / "integrations/recipes/resolve-regions.py"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / PIN["file"]
            generate["write"](REGIONS, path)
            before = path.read_bytes()
        SILVER["verify_inputs"](ORES.read_bytes())
        after = SILVER["payload"](before)
        middle = SILVER["build"](before, anchors=False)
        self.assertEqual(hashlib.sha256(middle).hexdigest(), PIN["silver_only"])
        previous = SILVER["build"](before)
        self.assertEqual(hashlib.sha256(previous).hexdigest(), PIN["silver_anchors"])
        self.assertEqual(after, SILVER["payload"](previous))
        self.assertEqual(after, SILVER["payload"](middle))
        self.assertEqual(hashlib.sha256(after).hexdigest(), PIN["sha256"])
        with ZipFile(BytesIO(before)) as old, ZipFile(BytesIO(after)) as new:
            changes = set(SILVER["recipes"]() | SILVER["anchor_changes"]()) | {SILVER["SALT_TAG"]}
            self.assertEqual(set(new.namelist()) - set(old.namelist()), changes)
            anchor = json.loads(new.read(SILVER["ANCHOR_RECIPE"]))
            self.assertEqual(anchor["ingredients"][0], "#ae2:knife")
            self.assertEqual(len(anchor["ingredients"][1]), 6)
            self.assertNotIn("minecraft:iron_ingot", anchor["ingredients"][1])
            self.assertEqual(anchor["result"]["count"], 4)
            for path in generate["CHANGES"]:
                self.assertEqual(new.read(path), old.read(path))
        with self.assertRaises(ValueError):
            SILVER["payload"](after)

    @unittest.skipUnless(QA, "needs the local Workshop Regions ZIP fixtures")
    def test_stopped_regions_archives_match_reviewed_upgrade(self):
        qa = Path(QA)
        relative = Path("InfinityHarvest/datapacks") / PIN["file"]
        # The paired host and guest were staged from the same verified ZIP.
        # An archived host world can leave only the unstarted guest fixture.
        compact = qa / "workshop-compact011"
        source = compact / "server" / relative
        if not source.exists():
            source = compact / "guest/saves" / relative
        original = source.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(), PIN["silver_anchors"])
        upgraded = SILVER["payload"](original)
        self.assertEqual(hashlib.sha256(upgraded).hexdigest(), PIN["sha256"])
        west = qa / "workshop-core-pair/west"
        for directory in (west / "saves", west / "Workshop/server"):
            with self.subTest(world=directory.name):
                observed = (directory / relative).read_bytes()
                if hashlib.sha256(observed).hexdigest() == PIN["silver_anchors"]:
                    observed = SILVER["payload"](observed)
                self.assertEqual(observed, upgraded)

    @unittest.skipUnless(all(os.getenv(k) for k in ("INFINITY_WORKSHOP_INSTANCE", "INFINITY_ECONOMY_JAR",
                                                   "INFINITY_ECONOMY_TAGS")), "needs stopped Workshop and vanilla inputs")
    def test_stopped_workshop_report(self):
        client, vanilla, tags = (Path(os.environ[k]) for k in (
            "INFINITY_WORKSHOP_INSTANCE", "INFINITY_ECONOMY_JAR", "INFINITY_ECONOMY_TAGS"))
        self.assertEqual(TOOL["audit"](client, vanilla, tags), REPORT)

    def test_every_knife_and_ingot_combination_returned_the_tool(self):
        evidence = json.loads((ROOT / "tests/workshop-anchors.json").read_bytes())
        self.assertEqual(evidence["before_zip"], PIN["silver_only"])
        self.assertEqual(evidence["after_zip"], PIN["silver_anchors"])
        knives = {"ae2:certus_quartz_cutting_knife", "ae2:nether_quartz_cutting_knife"}
        iron = "minecraft:iron_ingot"
        non_iron = set(evidence["previous_metal_tag"]) - {iron}
        self.assertEqual(non_iron, set(SILVER["ANCHOR_ITEMS"]))
        for stage, metals in [("before", {iron, "minecraft:copper_ingot"}), ("after", non_iron | {iron})]:
            rows = evidence[stage]
            self.assertCountEqual([(r["knife"], r["ingredient"]) for r in rows],
                                  [(knife, metal) for knife in knives for metal in metals])
            for row in rows:
                metal = row["ingredient"]
                press = stage == "after" and metal == iron
                expected = ["ae2:name_press", 1] if press else ["ae2:cable_anchor", 4]
                self.assertEqual(row["result"], expected)
                self.assertEqual(row["inventory_change"], {metal: -1, expected[0]: expected[1]})
                self.assertEqual(row["remainder"], [row["knife"], 1])

    def test_report_preserves_measured_world_revision(self):
        self.assertEqual(REPORT["world_packs"][PIN["file"]], PIN["silver_anchors"])
        self.assertEqual(REPORT["filters"]["swap_rules"], 260)
        self.assertFalse(REPORT["filters"]["skipped_rules"])
        self.assertFalse(REPORT["conversion_check"]["positive_gain_circuits"])
        self.assertFalse(REPORT["exact_input_conflicts"])
        self.assertEqual(len(REPORT["shared_inputs"]), 14)
        proof = REPORT["recorded_server_checks"]
        self.assertEqual(proof["shared_inputs"], REPORT["shared_inputs"])
        self.assertFalse(proof["conversion_check"]["positive_gain_circuits"])
        self.assertEqual(proof["memberships"], 2716)
