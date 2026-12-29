"""Exercise the offline patch trial verifier without including game data."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_patch_features.py"))


def zip_bytes(entries):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return stream.getvalue()


def legacy_feature(block):
    return {"type": "minecraft:random_patch", "config": {
        "tries": 96, "xz_spread": 7, "y_spread": 3,
        "feature": {
            "feature": {"type": "minecraft:simple_block", "config": {
                "to_place": {"type": "minecraft:simple_state_provider", "state": {"Name": block}},
            }},
            "placement": [{"type": "minecraft:block_predicate_filter", "predicate": TOOL["AIR"]}],
        },
    }}


class PatchFeatureTrialTests(unittest.TestCase):
    def test_inputs_pinned_before_repacking(self):
        build = TOOL["build_trial"]
        with self.assertRaisesRegex(ValueError, "exact Apiary"):
            build(b"bad baseline", b"anything", None, ROOT)
        with patch.dict(build.__globals__, {"PROVIDER_17": sha256(b"baseline").hexdigest()}):
            with self.assertRaisesRegex(ValueError, "signed Repurposed Structures"):
                build(b"baseline", b"wrong archive", None, ROOT)

    def test_exact_vanilla_member_or_rejection(self):
        member = TOOL["VANILLA"] + "configured_feature/patch_fixture.json"
        data = b'{"type":"fixture"}'
        expected = sha256(data).hexdigest()
        with ZipFile(BytesIO(zip_bytes([(member, data)]))) as archive:
            self.assertEqual(TOOL["read_pinned_vanilla"](archive, "fixture", expected), {"type": "fixture"})
            with self.assertRaisesRegex(ValueError, "Unexpected pinned"):
                TOOL["read_pinned_vanilla"](archive, "fixture", "0" * 64)
            with self.assertRaisesRegex(ValueError, "Missing or duplicate"):
                TOOL["read_pinned_vanilla"](archive, "absent", expected)
        with self.assertWarns(UserWarning):
            duplicate = zip_bytes([(member, data), (member, data)])
        with ZipFile(BytesIO(duplicate)) as archive, self.assertRaisesRegex(ValueError, "Missing or duplicate"):
            TOOL["read_pinned_vanilla"](archive, "fixture", expected)

    def test_wrapper_references_prepared_child_and_rejects_changed_provider(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            name = "brown_mushroom"
            source = legacy_feature("example:test_block")
            path = root / f"{name}.json"
            modern = {"type": "minecraft:simple_block", "to_place": {"id": "example:test_block"}}
            path.write_text(json.dumps(modern), encoding="utf-8")
            wrapper = TOOL["wrapper"](name, source, root)
            self.assertEqual(wrapper["type"], "minecraft:overlay")
            self.assertEqual(wrapper["features"][0]["feature"], f"minecraft:{name}")
            self.assertEqual(wrapper["features"][0]["placement"][0], {"type": "minecraft:count", "count": 96})
            modern["to_place"]["id"] = "example:other_block"
            path.write_text(json.dumps(modern), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                TOOL["wrapper"](name, source, root)

    def test_cactus_wrong_legacy_shape_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unexpected cactus column"):
            TOOL["cactus_child"]({"feature": {"type": "minecraft:block_column"}, "placement": []})

    def test_trial_material_checks_after_identity(self):
        source_manifest = b'version = "0.1.7"\n'
        trial_manifest = b'version = "0.1.8"\n'
        manifest = TOOL["MANIFEST"]
        inherited = "data/fixture/not_a_game_asset.txt"
        baseline = zip_bytes([(manifest, source_manifest), (inherited, b"original")])
        records = [(name, b"{}") for name in sorted(TOOL["expected_members"]())]
        verify = TOOL["verify_trial"]
        self.assertEqual(len(records), 15)
        for payload, error in (
            (zip_bytes([(manifest, trial_manifest), (inherited, b"original"), *records]), None),
            (zip_bytes([(manifest, trial_manifest), (inherited, b"changed"), *records]), "Changed inherited"),
            (zip_bytes([(manifest, trial_manifest), (inherited, b"original"), *records[:-1]]), "Unexpected .*members"),
            (zip_bytes([(manifest, source_manifest), (inherited, b"original"), *records]), "Changed trial manifest"),
        ):
            with self.subTest(error=error), patch.dict(verify.__globals__, {
                "PROVIDER_17": sha256(baseline).hexdigest(), "TRIAL_18": sha256(payload).hexdigest(),
            }):
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        verify(baseline, payload)
                else:
                    verify(baseline, payload)
