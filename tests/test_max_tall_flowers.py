"""Offline tests for the exact Regions tall-flower migration."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_tall_flowers.py"))
STATE = TOOL["build"].__globals__


def legacy():
    variants = []
    for index, flower in enumerate(TOOL["FLOWERS"]):
        state = {"id": flower}
        if index < 6:
            state["properties"] = {"half": "lower"}
        variants.append({"placement": [], "feature": {
            "type": "minecraft:random_patch" if index < 6 else "minecraft:no_bonemeal_flower",
            "config": {"tries": 96, "xz_spread": 7, "y_spread": 3, "feature": {
                "placement": [deepcopy(TOOL["LOWER_AIR"])],
                "feature": {"type": "minecraft:simple_block", "config": {
                    "to_place": {"type": "minecraft:simple_state_provider", "state": state},
                }},
            }},
        }})
    return {"type": "minecraft:simple_random_selector", "config": {"features": variants}}


def snapshot(manifest, feature, placement):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(TOOL["MANIFEST"], manifest)
        archive.writestr(TOOL["FEATURE"], feature)
        archive.writestr(TOOL["PLACEMENT"], json.dumps(placement))
        archive.writestr("unrelated.bin", b"do not change")
    return stream.getvalue()


class TallFlowersTests(unittest.TestCase):
    def test_recorded_install_and_field_match_flowers_target(self):
        root = Path(__file__).resolve().parents[1]
        target = json.loads((root / "registry/max-tab.json").read_bytes())["flowers"]
        result = json.loads((root / "tests/max-tall-flowers.json").read_bytes())
        self.assertEqual(result["candidate"], target["version"])
        self.assertEqual(result["sha256"], target["sha256"])
        regions = target["replace"]["regions_unexplored"]
        self.assertEqual(regions, {"version": TOOL["NEW_VERSION"], "sha256": TOOL["NEW_SHA"]})
        bound = result["dedicated"]["tall_flowers"]
        self.assertEqual(bound["provider_sha256"], regions["sha256"])
        self.assertTrue(bound["verified"])
        self.assertEqual(result["import_checks"]["only_changed"], ["regions_unexplored"])
        self.assertEqual(result["client"]["enabled"], 119)
        self.assertEqual(result["compiled"], 33)
        self.assertEqual(result["excluded"], [])
        field = result["field"]
        self.assertFalse(field["natural_generation_verified"])
        self.assertTrue(field["unchanged_after_reopen"])
        self.assertEqual(set(field["open"]), set(TOOL["FLOWERS"]))
        self.assertEqual(field["paired"], sum(field["open"][key] for key in TOOL["FLOWERS"][:-1]))
        self.assertEqual(field["paired"], sum(field["paired_per_chunk"].values()))
        self.assertEqual(field["under_glass"], {"minecraft:lily_of_the_valley": 20})

    def test_preserves_order_offsets_attempts_and_both_air_checks(self):
        result = TOOL["migrate"](legacy())
        self.assertEqual(result["type"], "minecraft:simple_random_selector")
        for index, branch in enumerate(result["features"]):
            self.assertEqual(branch["placement"], [])
            self.assertEqual(branch["feature"]["type"], "minecraft:sequence")
            branch, = branch["feature"]["features"]
            state = branch["feature"]["to_place"]
            self.assertEqual(state["id"], TOOL["FLOWERS"][index])
            self.assertEqual(state.get("properties"), {"half": "lower"} if index < 6 else None)
            count, offset, lower, *upper = branch["placement"]
            self.assertEqual(count, {"type": "minecraft:count", "count": 96})
            self.assertEqual([offset[axis]["max"] for axis in "xyz"], [7, 3, 7])
            self.assertEqual([offset[axis]["min"] for axis in "xyz"], [-7, -3, -7])
            self.assertEqual([offset[axis]["plateau"] for axis in "xyz"], [0, 0, 0])
            self.assertEqual(lower, TOOL["LOWER_AIR"])
            self.assertEqual(upper, [TOOL["UPPER_AIR"]] if index < 6 else [])

    def test_rejects_unreviewed_legacy_behavior(self):
        for changed in ("tries", "xz_spread", "filter", "state"):
            with self.subTest(changed=changed):
                original = legacy()
                body = original["config"]["features"][0]["feature"]["config"]
                if changed in {"tries", "xz_spread"}:
                    body[changed] += 1
                elif changed == "filter":
                    body["feature"]["placement"].clear()
                else:
                    body["feature"]["feature"]["config"]["to_place"]["state"]["id"] = "minecraft:rose_bush"
                with self.assertRaisesRegex(ValueError, "Unexpected legacy"):
                    TOOL["migrate"](original)

    def test_archive_exact_hash_gate_and_unrelated_bytes(self):
        manifest = f'id = "regions_unexplored"\nversion = "{TOOL["OLD_VERSION"]}"\n'
        original = legacy()
        placed = {"feature": TOOL["CONFIGURED"], "placement": []}
        before = snapshot(manifest, json.dumps(original), placed)
        after = snapshot(manifest.replace(TOOL["OLD_VERSION"], TOOL["NEW_VERSION"]),
                         json.dumps(TOOL["migrate"](original), indent=2, sort_keys=True) + "\n", placed)
        with self.assertRaisesRegex(ValueError, "Original Regions provider SHA-256 mismatch"):
            TOOL["build"](before)
        with patch.dict(STATE, OLD_SHA=sha256(before).hexdigest(), NEW_SHA=sha256(after).hexdigest()):
            self.assertEqual(TOOL["build"](before), after)
        with patch.dict(STATE, OLD_SHA=sha256(before).hexdigest(), NEW_SHA="0"*64):
            with self.assertRaisesRegex(ValueError, "CPython 3.14 and zlib-ng 2.2.4"):
                TOOL["build"](before)

    def test_server_requires_both_bound_entries_and_no_targeted_warning(self):
        feature = TOOL["migrate"](legacy())
        placed = {"feature": TOOL["CONFIGURED"], "placement": []}
        manifest = f'id = "regions_unexplored"\nversion = "{TOOL["NEW_VERSION"]}"\n'
        candidate = snapshot(manifest, json.dumps(feature), placed)
        with TemporaryDirectory() as temp:
            cache = Path(temp) / "0123456789abcdef"
            worldgen = cache / "worldgen"
            worldgen.mkdir(parents=True)
            registries = {
                "features": {TOOL["CONFIGURED"]: json.dumps(feature)},
                "placed_features": {TOOL["PLACED"]: placed},
                "biomes": {"regions_unexplored:flower_fields": {"features": [[TOOL["PLACED"]]]}},
                "block_tags": {"minecraft:air": {"values": ["minecraft:air", "minecraft:void_air", "minecraft:cave_air"]}},
            }
            for bundle, entries in registries.items():
                (worldgen / (bundle + ".json")).write_text(json.dumps(entries), encoding="utf-8")
            log = (f"Horizon: content from 105 mod(s) in /root/mod-content/{cache.name}\n"
                   '[Server thread/INFO]: Preparing level "Fixture"\n'
                   "[Server thread/INFO]: Done (1s)!\n"
                   "Horizon: feature unrelated:plant cannot be placed: other reason\n"
                   "[Server thread/INFO]: Stopping server\n"
                   "[Server thread/INFO]: Saving players\n")
            with patch.dict(STATE, NEW_SHA=sha256(candidate).hexdigest()):
                self.assertTrue(TOOL["check_bound"](candidate, cache, log)["verified"])
                wrong = log.replace(cache.name, "1111111111111111")
                with self.assertRaisesRegex(ValueError, "does not identify"):
                    TOOL["check_bound"](candidate, cache, wrong)
                for key in (TOOL["CONFIGURED"], TOOL["PLACED"]):
                    with self.assertRaisesRegex(ValueError, "still rejects"):
                        TOOL["check_bound"](candidate, cache, log + f"Horizon: feature {key} cannot be placed: reason")
                (worldgen / "features.json").write_text(json.dumps({TOOL["CONFIGURED"]: {}}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "differs from the candidate"):
                    TOOL["check_bound"](candidate, cache, log)


if __name__ == "__main__":
    unittest.main()
