from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import json
from pathlib import Path
import runpy
import tomllib
import unittest


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_registry_trial.py"))
TAB = TOOL["TAB"]
TRIAL = TOOL["TRIAL"]


def engine():
    pins = TOOL["pins"]()
    native = TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"]
    return dict(horizon=TAB["metadata"]("apiary")["sdk"], target="client",
                external_source=False, left_out=[], mods=[
                    dict(id=k, version=pins[k]["version"], sha256=v) for k, v in native.items()
                ])


class TestRegistryTrial(unittest.TestCase):
    def test_quest_atlas_preserves_jade_pins_except_world_registrations(self):
        key = TOOL["WORLD_REGISTRATIONS"]
        previous = TAB["pins"]("jade")
        current = TAB["pins"]("quest-atlas")
        self.assertEqual(len(previous), 119)
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual({name for name in previous if current[name] != previous[name]}, {key})
        self.assertEqual(previous[key]["version"], "0.1.8")
        self.assertEqual(current[key]["version"], "0.1.9")
        self.assertEqual(current[key]["kind"], "mod")
        self.assertEqual(TAB["native_sources"]("quest-atlas"), TAB["native_sources"]("jade"))
        jade = TAB["metadata"]("jade")
        atlas = TAB["metadata"]("quest-atlas")
        self.assertEqual(jade["sha256"], TOOL["QUEST_ATLAS"]["parent_sha256"])
        self.assertEqual(atlas, jade | {field: TOOL["QUEST_ATLAS"][field] for field in ("version", "sha256")})
        with self.assertRaisesRegex(ValueError, "exact Jade pack"):
            TOOL["quest_atlas_pack"](b"wrong archive")
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", jade=True, quest_atlas=True)

    def test_atlas_resource_trial_only_updates_world_registrations(self):
        key = TOOL["WORLD_REGISTRATIONS"]
        previous = TAB["pins"]("quest-atlas")
        current = TAB["pins"]("atlas-resources")
        lock = TOOL["ATLAS_RESOURCES"]
        self.assertEqual(len(previous), 119)
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual({name for name in previous if current[name] != previous[name]}, {key})
        self.assertEqual(current[key]["version"], "0.1.10")
        self.assertEqual(current[key], lock["world_registrations"])
        self.assertEqual(TAB["native_sources"]("atlas-resources"), TAB["native_sources"]("quest-atlas"))
        self.assertEqual(lock["parent_sha256"], TAB["metadata"]("quest-atlas")["sha256"])
        self.assertEqual(TAB["metadata"]("atlas-resources")["sha256"], lock["sha256"])
        with self.assertRaisesRegex(ValueError, "exact Atlas"):
            TOOL["quest_atlas_pack"](b"wrong archive", resources=True)
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_resources=True, quest_atlas=True)

    def test_atlas_resources_import_and_saved_milestones(self):
        report = json.loads(Path(__file__).with_name("max-atlas-resources.json").read_bytes())
        harvest = json.loads(Path(__file__).with_name("max-harvest.json").read_bytes())
        lock = TOOL["ATLAS_RESOURCES"]
        for key in ("version", "sha256", "world_registrations"):
            self.assertEqual(report[key], lock[key])
        stock = report["stock_cli"]
        self.assertEqual((stock["verified"], stock["enabled"], stock["native_held"]), (119, 86, 33))
        self.assertEqual(stock["namespaces_verified"], 126)
        atlas, drawers = report["upgrades"]
        for upgrade, source in ((atlas, "quest-atlas"), (drawers, "drawers")):
            self.assertEqual(upgrade["parent"], TAB["metadata"](source)["version"])
            self.assertEqual(upgrade["pin"], stock["instance_pin"])
            self.assertEqual((upgrade["installed"], upgrade["enabled"], upgrade["held"]), (119, 86, 33))
            self.assertTrue(upgrade["selection_kept"])
        self.assertEqual(atlas["defaults_changed"], [])
        self.assertEqual(atlas["layers_sha256"], harvest["reimport"]["retained_layer_sha256"])
        self.assertEqual(drawers["defaults_changed"], ["resourcepacks/infinity-layers.zip"])
        self.assertEqual(drawers["layers_sha256"], harvest["layer_sha256"])
        self.assertEqual(report["after_reload"], harvest["after_reload"])
        self.assertEqual(len(report["sessions"]), 2)
        for session in report["sessions"]:
            self.assertTrue(session["clean_exit"] and session["inventory_counts_unchanged"])
            self.assertEqual(session["xp"], report["after_reload"]["xp"])
            self.assertEqual(session["missing_icons"], [0, 0, 0])
            self.assertEqual(session["chest_slots"], harvest["models"]["chest_sizes"])
            self.assertTrue(session["jade_drawer_icon"])
            self.assertIn(session["jei_recipe"], harvest["jei_recipes"])

    def test_atlas_resource_rebuild_if_private_parent_is_available(self):
        parent = Path(__file__).resolve().parents[2] / "Max119-Preview/119.8.26/files/042.hpack"
        if not parent.is_file():
            self.skipTest("Private .26 preview is not installed")
        data = TOOL["quest_atlas_pack"](parent.read_bytes(), resources=True)
        self.assertEqual(sha256(data).hexdigest(), TOOL["ATLAS_RESOURCES"]["sha256"])
        with ZipFile(parent) as before, ZipFile(BytesIO(data)) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual([path for path in before.namelist()
                              if before.read(path) != after.read(path)], ["horizon-modpack.toml"])

    def test_atlas_drops_only_updates_world_registrations(self):
        key = TOOL["WORLD_REGISTRATIONS"]
        previous = TAB["pins"]("atlas-resources")
        lock = TOOL["ATLAS_DROPS"]
        self.assertEqual(TAB["pins"]("atlas-drops"), previous | {key: lock["world_registrations"]})
        self.assertEqual(lock["world_registrations"]["version"], "0.1.11")
        self.assertEqual(TAB["native_sources"]("atlas-drops"), TAB["native_sources"]("atlas-resources"))
        parent = TAB["metadata"]("atlas-resources")
        self.assertEqual(lock["parent_sha256"], parent["sha256"])
        self.assertEqual(TAB["metadata"]("atlas-drops"),
                         parent | {field: lock[field] for field in ("version", "sha256")})
        with self.assertRaisesRegex(ValueError, "exact Atlas resource pack"):
            TOOL["build"](b"wrong archive", atlas_drops=True)
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_drops=True, atlas_resources=True)

    def test_atlas_drops_rebuild_if_private_parent_is_available(self):
        parent = Path(__file__).resolve().parents[2] / "Max119-Preview/119.8.29/files/042.hpack"
        if not parent.is_file():
            self.skipTest("Private .29 preview is not installed")
        data = TOOL["build"](parent.read_bytes(), atlas_drops=True)
        self.assertEqual(sha256(data).hexdigest(), TOOL["ATLAS_DROPS"]["sha256"])
        with ZipFile(parent) as before, ZipFile(BytesIO(data)) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual([path for path in before.namelist()
                              if before.read(path) != after.read(path)], ["horizon-modpack.toml"])
            manifest = tomllib.loads(after.read("horizon-modpack.toml").decode())
            self.assertEqual(manifest["version"], TOOL["ATLAS_DROPS"]["version"])
            self.assertEqual({row["id"]: (row["version"], row["sha256"]) for row in manifest["mods"]},
                             {key: (row["version"], row["sha256"])
                              for key, row in TAB["pins"]("atlas-drops").items()})

    def test_atlas_storage_only_updates_world_registrations(self):
        key = TOOL["WORLD_REGISTRATIONS"]
        previous = TAB["pins"]("atlas-drops")
        lock = TOOL["ATLAS_STORAGE"]
        self.assertEqual(len(previous), 119)
        self.assertEqual(TAB["pins"]("atlas-storage"), previous | {key: lock["world_registrations"]})
        self.assertEqual(previous[key]["version"], "0.1.11")
        self.assertEqual(lock["world_registrations"]["version"], "0.1.12")
        self.assertEqual(TAB["native_sources"]("atlas-storage"), TAB["native_sources"]("atlas-drops"))
        parent = TAB["metadata"]("atlas-drops")
        self.assertEqual(lock["parent_sha256"], parent["sha256"])
        self.assertRegex(lock["base_members_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(TAB["metadata"]("atlas-storage"),
                         parent | {field: lock[field] for field in ("version", "sha256")})
        with self.assertRaisesRegex(ValueError, "exact Atlas drops pack"):
            TOOL["build"](b"wrong archive", atlas_storage=True)
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_storage=True, atlas_drops=True)

    def test_atlas_storage_rebuilds_from_direct_parent_and_apiary(self):
        previews = Path(__file__).resolve().parents[2] / "Max119-Preview"
        parent = previews / "119.8.30/files/042.hpack"
        if not parent.is_file():
            self.skipTest("Private .30 preview is not installed")
        data = TOOL["build"](parent.read_bytes(), atlas_storage=True)
        self.assertEqual(sha256(data).hexdigest(), TOOL["ATLAS_STORAGE"]["sha256"])
        with ZipFile(parent) as before, ZipFile(BytesIO(data)) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual([path for path in before.namelist()
                              if before.read(path) != after.read(path)], ["horizon-modpack.toml"])
            manifest = tomllib.loads(after.read("horizon-modpack.toml").decode())
            self.assertEqual(manifest["version"], TOOL["ATLAS_STORAGE"]["version"])
            self.assertEqual({row["id"]: (row["version"], row["sha256"]) for row in manifest["mods"]},
                             {key: (row["version"], row["sha256"])
                              for key, row in TAB["pins"]("atlas-storage").items()})
        apiary = previews / "119.8.18/files/horizon_infinity_max-0.1.0-experimental.119.8.18.hpack"
        if apiary.is_file():
            self.assertEqual(TOOL["build"](apiary.read_bytes(), atlas_storage=True), data)

    def test_atlas_terminal_only_updates_ae2_and_consumers(self):
        key = TOOL["AE2"]
        previous = TAB["pins"]("atlas-storage")
        lock = TOOL["ATLAS_TERMINAL"]
        current = TAB["pins"]("atlas-terminal")
        self.assertEqual(len(previous), 119)
        self.assertEqual(len(lock["consumers"]), 7)
        self.assertEqual(current, previous | {key: lock["ae2"]} | lock["consumers"])
        for project, pin in lock["consumers"].items():
            self.assertEqual(pin["version"], previous[project]["version"].removesuffix("-ae2qa.1") + "-ae2qa.2")
            self.assertNotEqual(pin["sha256"], previous[project]["sha256"])
        self.assertEqual(previous[key]["version"], "0.8.7-preview.13.3")
        self.assertEqual(lock["ae2"]["version"], "0.8.7-preview.13.4")
        self.assertEqual(current[TOOL["WORLD_REGISTRATIONS"]]["version"], "0.1.12")
        self.assertEqual(TAB["native_sources"]("atlas-terminal"), TAB["native_sources"]("atlas-storage"))
        parent = TAB["metadata"]("atlas-storage")
        self.assertEqual(lock["parent_sha256"], parent["sha256"])
        self.assertEqual(TAB["metadata"]("atlas-terminal"),
                         parent | {field: lock[field] for field in ("version", "sha256")})
        with self.assertRaisesRegex(ValueError, "exact Atlas storage pack"):
            TOOL["build"](b"wrong archive", atlas_terminal=True)
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_terminal=True, atlas_storage=True)

    def test_atlas_terminal_rejects_missing_consumers_and_wrong_versions(self):
        pins = TOOL["atlas_terminal_pins"]
        lock = TOOL["ATLAS_TERMINAL"]
        for changes, error in (
            ({}, "consumer set"),
            (lock["consumers"] | {"infinity_core": lock["consumers"]["infinity_core"] | {"version": "0.1.99"}},
             "consumer lock: infinity_core"),
        ):
            with self.subTest(error=error), patch.dict(pins.__globals__, ATLAS_TERMINAL=lock | {"consumers": changes}):
                with self.assertRaisesRegex(ValueError, error):
                    pins()

    def test_atlas_terminal_rebuilds_from_direct_parent_and_apiary(self):
        previews = Path(__file__).resolve().parents[2] / "Max119-Preview"
        parent = previews / "119.8.31/files/042.hpack"
        if not parent.is_file():
            self.skipTest("Private .31 preview is not installed")
        data = TOOL["build"](parent.read_bytes(), atlas_terminal=True)
        self.assertEqual(sha256(data).hexdigest(), TOOL["ATLAS_TERMINAL"]["sha256"])
        with ZipFile(parent) as before, ZipFile(BytesIO(data)) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual([path for path in before.namelist()
                              if before.read(path) != after.read(path)], ["horizon-modpack.toml"])
            manifest = tomllib.loads(after.read("horizon-modpack.toml").decode())
            self.assertEqual(manifest["version"], TOOL["ATLAS_TERMINAL"]["version"])
            self.assertEqual({row["id"]: (row["version"], row["sha256"]) for row in manifest["mods"]},
                             {key: (row["version"], row["sha256"])
                              for key, row in TAB["pins"]("atlas-terminal").items()})
        apiary = previews / "119.8.18/files/horizon_infinity_max-0.1.0-experimental.119.8.18.hpack"
        if apiary.is_file():
            self.assertEqual(TOOL["build"](apiary.read_bytes(), atlas_terminal=True), data)

    def test_atlas_trail_lock_changes_only_the_world_registrations_pin(self):
        previous = TAB["pins"]("atlas-terminal")
        key = TOOL["WORLD_REGISTRATIONS"]
        lock = {
            "version": TOOL["ATLAS_TRAIL_VERSION"],
            "parent_sha256": TOOL["ATLAS_TERMINAL"]["sha256"],
            "sha256": "a" * 64,
            "world_registrations": {"kind": "mod", "version": "0.1.13", "sha256": "b" * 64},
            "base_members_sha256": "c" * 64,
        }
        self.assertEqual(TOOL["atlas_trail_pins"](lock), previous | {key: lock["world_registrations"]})
        self.assertEqual(TAB["native_sources"]("atlas-trail"), TAB["native_sources"]("atlas-terminal"))
        for fields in (
            {"parent_sha256": "0" * 64},
            {"sha256": lock["parent_sha256"]},
            {"base_members_sha256": "not a digest"},
            {"world_registrations": previous[key]},
            {"world_registrations": lock["world_registrations"] | {"kind": "native-mod"}},
        ):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "Invalid Atlas Trail lock"):
                TOOL["atlas_trail_pins"](lock | fields)
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_terminal=True, atlas_trail=True)

    def test_atlas_trail_requires_its_own_review_lock(self):
        read_lock = TOOL["atlas_trail_lock"]
        missing = TOOL["ATLAS_TRAIL_LOCK"].with_name("missing-atlas-trail-lock.json")
        with patch.dict(read_lock.__globals__, ATLAS_TRAIL_LOCK=missing):
            with self.assertRaisesRegex(ValueError, "Supply the reviewed Max .33 lock"):
                read_lock()
        with self.assertRaisesRegex(ValueError, "exact Atlas terminal pack"):
            TOOL["prepare_atlas_trail"](b"wrong pack", b"", b"", "0" * 64)

    def test_atlas_trail_pack_rewrites_only_the_manifest(self):
        provider = TOOL["WORLD_REGISTRATIONS"]
        manifest = (f'version = "{TOOL["ATLAS_TERMINAL"]["version"]}"\n\n[[mods]]\n'
                    f'id = "{provider}"\nversion = "0.1.12"\nsha256 = "{"1" * 64}"\n')
        overlay = "overrides/resourcepacks/example.zip"
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.comment = b"example"
            archive.writestr("horizon-modpack.toml", manifest)
            archive.writestr(overlay, b"unchanged override")
        previous = {provider: {"kind": "mod", "version": "0.1.12", "sha256": "1" * 64}}
        new_pin = {"kind": "mod", "version": "0.1.13", "sha256": "2" * 64}
        result = TOOL["rewrite_atlas_pack"](buffer.getvalue(), TOOL["ATLAS_TERMINAL"]["version"],
                                           TOOL["ATLAS_TRAIL_VERSION"], previous, {provider: new_pin})
        with ZipFile(BytesIO(result)) as archive:
            self.assertEqual(archive.namelist(), ["horizon-modpack.toml", overlay])
            self.assertEqual(archive.comment, b"example")
            self.assertEqual(archive.read(overlay), b"unchanged override")
            expected = {"version": TOOL["ATLAS_TRAIL_VERSION"],
                        "mods": [{"id": provider, "version": "0.1.13", "sha256": "2" * 64}]}
            self.assertEqual(tomllib.loads(archive.read("horizon-modpack.toml").decode()), expected)

    def test_ae2_fuel_updates_only_the_reviewed_definitions(self):
        members = TOOL["AE2_FUEL_MEMBERS"]
        self.assertEqual(list(members.values()).count("minecraft:barrel"), 10)
        self.assertEqual(list(members.values()).count("minecraft:stick"), 7)
        before = {name: {"template": template, "components": {"test:retained": 1}}
                  for name, template in members.items()}
        after = deepcopy(before)
        for row in after.values():
            row["components"]["!minecraft:cooking_fuel"] = {}
        TOOL["check_ae2_fuel_data"](before, after)
        key = next(iter(before))
        altered = deepcopy(after)
        altered[key]["components"]["test:retained"] = 2
        with self.assertRaisesRegex(ValueError, "changed beyond the component removal"):
            TOOL["check_ae2_fuel_data"](before, altered)
        with self.assertRaisesRegex(ValueError, "exact seventeen"):
            TOOL["check_ae2_fuel_data"](before, {name: row for name, row in after.items() if name != key})

    def test_ae2_fuel_relocks_only_data_consumer_metadata(self):
        key, ae2 = "infinity_core", TOOL["AE2"]
        version, target = "0.1.2-ae2qa.2", "0.1.2-ae2qa.3"
        parent_ae2, target_ae2 = "0.8.7-preview.13.4", TOOL["AE2_FUEL_MOD_VERSION"]
        source = BytesIO()
        manifest = "\n".join((f'id = "{key}"', f'version = "{version}"', "",
                              "[dependencies]", f'{ae2} = "={parent_ae2}"', 'infinity_nexus_core = "^1"'))
        with ZipFile(source, "w") as original:
            original.comment = b"reviewed"
            original.writestr("horizon-mod.toml", manifest)
            original.writestr("data/infinity_core/example.json", b"original bytes")
        actual = TOOL["relock_fuel_consumer"](
            key, source.getvalue(), {key: {"version": version}, ae2: {"version": parent_ae2}},
            {key: target, ae2: target_ae2}, (ae2,),
        )
        with ZipFile(BytesIO(actual)) as updated:
            self.assertEqual(updated.comment, b"reviewed")
            self.assertEqual(updated.namelist(), ["horizon-mod.toml", "data/infinity_core/example.json"])
            self.assertEqual(updated.read("data/infinity_core/example.json"), b"original bytes")
            self.assertEqual(tomllib.loads(updated.read("horizon-mod.toml").decode()), {
                "id": key, "version": target,
                "dependencies": {ae2: "=" + target_ae2, "infinity_nexus_core": "^1"},
            })

    def test_ae2_fuel_lock_keeps_every_other_atlas_trail_pin(self):
        rebuild = runpy.run_path(str(TOOL["ROOT"] / "tools/max_ae2_rebuild.py"))
        ae2 = TOOL["AE2"]
        provider = TOOL["WORLD_REGISTRATIONS"]
        trail_lock = {
            "version": TOOL["ATLAS_TRAIL_VERSION"], "parent_sha256": TOOL["ATLAS_TERMINAL"]["sha256"],
            "sha256": "a" * 64, "base_members_sha256": "b" * 64,
            "world_registrations": {"kind": "mod", "version": "0.1.13", "sha256": "c" * 64},
        }
        pins = TOOL["ae2_fuel_pins"]
        with patch.dict(pins.__globals__, atlas_trail_lock=lambda trial=None: trail_lock):
            previous = TOOL["atlas_trail_pins"]()
            changes = {key: {"kind": "mod", "version": previous[key]["version"].removesuffix("-ae2qa.2") + "-ae2qa.3",
                             "sha256": f"{i:064x}"} for i, key in enumerate(rebuild["CONSUMERS"], 1)}
            ae2_pin = {"kind": "mod", "version": TOOL["AE2_FUEL_MOD_VERSION"], "sha256": "e" * 64}
            lock = {"version": TOOL["AE2_FUEL_VERSION"], "parent_sha256": trail_lock["sha256"], "sha256": "d" * 64,
                    "ae2": ae2_pin, "consumers": changes}
            actual = pins(lock)
            self.assertEqual(actual, previous | {ae2: ae2_pin} | changes)
            self.assertEqual(actual[provider], trail_lock["world_registrations"])
            self.assertEqual({key for key in actual if actual[key] != previous[key]}, {ae2, *changes})
            with self.assertRaisesRegex(ValueError, "consumer set"):
                pins(lock | {"consumers": {}})
            with self.assertRaisesRegex(ValueError, "Invalid AE2 fuel package lock"):
                pins(lock | {"parent_sha256": "0" * 64})
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", atlas_trail=True, ae2_fuel=True)

    def test_xnet_items_changes_only_pack_version_and_xnet_override(self):
        prepare = TOOL["prepare_xnet_items"]
        make_models = runpy.run_path(str(TOOL["ROOT"] / "integrations/textures/build-xnet-models.py"))["prepare"]
        original = TOOL["AE2_FUEL_VERSION"]
        overlay = TOOL["XNET_OVERRIDE"]
        before, after = make_models(), make_models(items=True)
        manifest = f'version = "{original}"\nmods = []\n'
        other = "overrides/resourcepacks/keep.zip"

        def fixture(value):
            buffer = BytesIO()
            with ZipFile(buffer, "w") as archive:
                archive.comment = b"parent comment"
                archive.writestr("horizon-modpack.toml", manifest)
                archive.writestr(overlay, value)
                archive.writestr(other, b"preserved")
            return buffer.getvalue()

        parent = fixture(before)
        parent_lock = {"version": original, "sha256": sha256(parent).hexdigest()}
        with patch.dict(prepare.__globals__, ae2_fuel_lock=lambda: parent_lock):
            result, lock = prepare(parent)
            with ZipFile(BytesIO(result)) as archive:
                self.assertEqual(archive.namelist(), ["horizon-modpack.toml", overlay, other])
                self.assertEqual(archive.comment, b"parent comment")
                self.assertEqual(archive.read(overlay), after)
                self.assertEqual(archive.read(other), b"preserved")
                self.assertEqual(tomllib.loads(archive.read("horizon-modpack.toml").decode()),
                                 {"version": TOOL["XNET_ITEMS_VERSION"], "mods": []})
            self.assertEqual(lock, {
                "version": TOOL["XNET_ITEMS_VERSION"], "sha256": sha256(result).hexdigest(),
                "parent_sha256": parent_lock["sha256"], "parent_xnet_sha256": sha256(before).hexdigest(),
                "xnet_sha256": sha256(after).hexdigest(),
            })
            read_lock = TOOL["xnet_items_lock"]
            with patch.dict(prepare.__globals__, xnet_items_lock=lambda proposed=None: read_lock(
                    lock if proposed is None else proposed)):
                self.assertEqual(TOOL["build"](parent, xnet_items=True), result)
            wrong = lock | {"xnet_sha256": "f" * 64}
            with patch.dict(prepare.__globals__, xnet_items_lock=lambda proposed=None: read_lock(
                    wrong if proposed is None else proposed)):
                with self.assertRaisesRegex(ValueError, "reviewed archive"):
                    TOOL["build"](parent, xnet_items=True)
            with self.assertRaisesRegex(ValueError, "exact AE2 fuel pack"):
                prepare(b"unreviewed")
        wrong_parent = fixture(b"unreviewed override")
        with patch.dict(prepare.__globals__, ae2_fuel_lock=lambda: {
                "version": original, "sha256": sha256(wrong_parent).hexdigest()}):
            with self.assertRaisesRegex(ValueError, "reviewed block models"):
                prepare(wrong_parent)

    def test_occultism_art_relocks_only_two_pins_and_rejects_old_native_receipt(self):
        mod, dust = TOOL["OCCULTISM"], TOOL["OCCULTISM_DUSTS"]
        old_version = TOOL["XNET_ITEMS_VERSION"]
        parent_pins = TOOL["xnet_items_pins"]()
        source = TOOL["inscriber_sources"]()
        parent_text = f'version = "{old_version}"\n'
        for key, pin in parent_pins.items():
            parent_text += (f'\n[[mods]]\nid = "{key}"\nversion = "{pin["version"]}"\n'
                            f'sha256 = "{pin["sha256"]}"\n')
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr(TOOL["MANIFEST"], parent_text)
            archive.writestr(TOOL["XNET_OVERRIDE"], b"keep layer")
        parent = stream.getvalue()
        next_mod = {"kind": "native-mod", "version": "0.14.1-alpha.1", "sha256": TOOL["OCCULTISM_ART_SHA"]}
        next_dust = {"kind": "mod", "version": "0.1.1", "sha256": "c" * 64}
        expected = parent_pins | {mod: next_mod, dust: next_dust}
        native_sha = "473e467ea8eec54dd94e0fc61e8394169f7b0a52527513997f67ebbac7f5419d"
        candidate = TOOL["rewrite_atlas_pack"](parent, old_version, TOOL["OCCULTISM_ART_VERSION"],
                                               parent_pins, expected)
        lock = {
            "version": TOOL["OCCULTISM_ART_VERSION"], "parent_sha256": sha256(parent).hexdigest(),
            "sha256": sha256(candidate).hexdigest(), dust: next_dust,
            mod: next_mod | {"source_sha256": native_sha,
                             "uses_sha256": "dd31174dd87c9206ac4765ccedaac94a368dd7e2fd51acf36bae2f1b793e2343"},
            "native_sources": source | {mod: native_sha},
        }
        validate = TOOL["occultism_art_lock"]
        with patch.dict(validate.__globals__, xnet_items_lock=lambda: {"sha256": sha256(parent).hexdigest()},
                        xnet_items_pins=lambda: parent_pins, occultism_art_lock=lambda: validate(lock)):
            self.assertEqual(TOOL["occultism_art_pins"](), expected)
            self.assertEqual(TOOL["build"](parent, occultism_art=True), candidate)
            with ZipFile(BytesIO(candidate)) as archive:
                self.assertEqual(archive.read(TOOL["XNET_OVERRIDE"]), b"keep layer")
            with self.assertRaisesRegex(ValueError, "exact XNet items pack"):
                TOOL["build"](b"wrong pack", occultism_art=True)
            receipt = engine()
            receipt["mods"] = [dict(id=k, version=expected[k]["version"], sha256=digest)
                               for k, digest in lock["native_sources"].items()]
            self.assertEqual(TOOL["check_engine"](receipt, occultism_art=True), 33)
            next(row for row in receipt["mods"] if row["id"] == mod)["sha256"] = source[mod]
            with self.assertRaisesRegex(ValueError, "differs from trial sources"):
                TOOL["check_engine"](receipt, occultism_art=True)
            tampered = deepcopy(lock)
            tampered[mod]["uses_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "Invalid Occultism art release pins"):
                validate(tampered)

    def test_atlas_ritual_preparation_preserves_payload_and_relocks_one_provider(self):
        self.check_world_registrations_preparation(
            "atlas_ritual", "occultism_art", "0.1.13", "0.1.14",
            {}, {"src/lib.rs": "mod ritual;", "src/ritual.rs": "new ritual UI"},
        )

    def test_atlas_crusher_preparation_preserves_payload_and_relocks_one_provider(self):
        self.check_world_registrations_preparation(
            "atlas_crusher", "atlas_ritual", "0.1.14", "0.1.15",
            {"src/ritual.rs": "old ritual UI"}, {"src/lib.rs": "mod ritual; // updated", "src/ritual.rs": "new Crusher UI"},
        )

    def check_world_registrations_preparation(self, trial, parent_trial, old_version, new_version,
                                              old_source, new_source):
        prepare = TOOL[f"prepare_{trial}"]
        key = TOOL["WORLD_REGISTRATIONS"]

        def archive(members):
            data = BytesIO()
            with ZipFile(data, "w") as out:
                for name, payload in members.items():
                    out.writestr(name, payload)
            return data.getvalue()

        cargo = f'name = "infinity-expedition-atlas"\nversion = "{old_version}"\n'
        manifest = f'id = "{key}"\nversion = "{old_version}"\n[wasm]\nsha512 = "old"\n'
        wasm = b"\x00asm\x01\x00\x00\x00"
        old_files = {"horizon-mod.toml": manifest, "Cargo.toml": cargo, "Cargo.lock": cargo,
                     "src/lib.rs": "old", "uses.json": "{}", "mod.wasm": wasm, "data/retain.json": "{}"} | old_source
        old_provider = archive(old_files)
        old_pin = dict(kind="mod", version=old_version, sha256=sha256(old_provider).hexdigest())
        parent_version = TOOL[f"{parent_trial.upper()}_VERSION"]
        unrelated = dict(id="other", version="1.2.3", sha256="f" * 64)
        parent_text = (f'version = "{parent_version}"\n[[mods]]\n'
                       f'id = "{key}"\nversion = "{old_version}"\nsha256 = "{old_pin["sha256"]}"\n'
                       f'[[mods]]\nid = "{unrelated["id"]}"\nversion = "{unrelated["version"]}"\n'
                       f'sha256 = "{unrelated["sha256"]}"\n')
        parent = archive({TOOL["MANIFEST"]: parent_text, "overrides/options.txt": "keep"})
        parent_lock = {"version": parent_version, "sha256": sha256(parent).hexdigest(),
                       "world_registrations": old_pin}
        new_cargo = cargo.replace(old_version, new_version)
        new_files = old_files | {
            "horizon-mod.toml": manifest.replace(old_version, new_version).replace('"old"', '"new"'),
            "Cargo.toml": new_cargo, "Cargo.lock": new_cargo, "mod.wasm": wasm + b"rebuilt",
        } | new_source
        candidate = archive(new_files)
        check_wasm = unittest.mock.Mock()
        refs = {"verify_gem_provider": unittest.mock.Mock(), "gem_additions": unittest.mock.Mock(return_value=set()),
                "member_checksum": unittest.mock.Mock(return_value="c" * 64)}
        namespaces = {"max_import.py": {"check_wasm_metadata": check_wasm}, "max_references.py": refs}
        previous = {key: old_pin, unrelated["id"]: {field: unrelated[field] for field in ("version", "sha256")}}
        with patch.dict(prepare.__globals__, {
            f"{parent_trial}_lock": lambda: parent_lock,
            f"{parent_trial}_pins": lambda: previous,
        }), patch.dict(TAB, metadata=lambda target: {"sdk": "reviewed"}), patch.object(
            runpy, "run_path", side_effect=lambda path: namespaces[Path(path).name],
        ):
            result, lock = prepare(parent, old_provider, candidate, sha256(candidate).hexdigest())
            self.assertEqual(TOOL[f"{trial}_pins"](lock), previous | {key: lock["world_registrations"]})
            self.assertEqual(lock["parent_sha256"], sha256(parent).hexdigest())
            self.assertEqual(lock["sha256"], sha256(result).hexdigest())
            self.assertEqual(lock["version"], TOOL[f"{trial.upper()}_VERSION"])
            with patch.dict(prepare.__globals__, {f"{trial}_lock": lambda proposed=None: lock}):
                self.assertEqual(TOOL["build"](parent, **{trial: True}), result)
            with ZipFile(BytesIO(result)) as output:
                self.assertEqual(output.read("overrides/options.txt"), b"keep")
                self.assertEqual(tomllib.loads(output.read(TOOL["MANIFEST"]).decode())["mods"],
                                 [{"id": key, "version": new_version, "sha256": sha256(candidate).hexdigest()},
                                  unrelated])
            check_wasm.assert_called_once()
            refs["verify_gem_provider"].assert_called_once_with(old_provider)
            self.assertEqual(refs["gem_additions"].call_args.args[1], old_version)
            self.assertEqual(refs["member_checksum"].call_args.args[1], set(new_files) - {"horizon-mod.toml"})
            invalid_changes = [
                ({"data/retain.json": '{"changed": true}'}, "changed the World Registrations data"),
                ({"src/extra.rs": "unexpected"}, "changed the World Registrations data"),
                ({"Cargo.lock": new_cargo + "# changed"}, "changed dependencies"),
                ({"mod.wasm": wasm}, "rebuilt WASM guest"),
                ({"src/lib.rs": old_files["src/lib.rs"]}, "updated UI source"),
            ]
            if "src/ritual.rs" in old_source:
                invalid_changes.append((old_source, "updated UI source"))
            for changes, message in invalid_changes:
                with self.subTest(changes=changes):
                    bad = archive(new_files | changes)
                    with self.assertRaisesRegex(ValueError, message):
                        prepare(parent, old_provider, bad, sha256(bad).hexdigest())
            with self.assertRaisesRegex(ValueError, "reviewed SHA-256"):
                prepare(parent, old_provider, candidate, "0" * 64)
            with self.assertRaisesRegex(ValueError, "exact .* pack"):
                prepare(b"wrong parent", old_provider, candidate, sha256(candidate).hexdigest())
            with self.assertRaisesRegex(ValueError, "exact .* provider"):
                prepare(parent, b"wrong provider", candidate, sha256(candidate).hexdigest())
            with self.assertRaisesRegex(ValueError, "Invalid .* lock"):
                TOOL[f"{trial}_lock"](lock | {"parent_sha256": "0" * 64})
        with self.assertRaisesRegex(ValueError, "Choose one generation"):
            TOOL["build"](parent, occultism_art=True, **{trial: True})

    def test_atlas_crusher_accepts_the_unchanged_ritual_native_build(self):
        check = TOOL["check_engine"]
        native = TAB["native_sources"]("apiary") | TRIAL["changed_native_sources"]
        receipt = engine()
        with patch.dict(check.__globals__, atlas_crusher_pins=TOOL["pins"],
                        occultism_art_lock=lambda: {"native_sources": native}):
            self.assertEqual(check(receipt, atlas_crusher=True), 33)
            invalid = receipt | {"left_out": ["not-compiled"]}
            with self.assertRaisesRegex(ValueError, "Incorrect or incomplete build"):
                check(invalid, atlas_crusher=True)
        with self.assertRaisesRegex(ValueError, "Choose one generation"):
            check(receipt, atlas_ritual=True, atlas_crusher=True)

    def test_xnet_items_keeps_the_ae2_fuel_pins_and_native_sources(self):
        pins = TOOL["xnet_items_pins"]
        with patch.dict(pins.__globals__, xnet_items_lock=lambda: {}):
            self.assertEqual(pins(), TAB["pins"]("ae2-fuel"))
        self.assertEqual(TAB["native_sources"]("xnet-items"), TAB["native_sources"]("ae2-fuel"))
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", ae2_fuel=True, xnet_items=True)

    def test_preserves_the_project_set(self):
        old = TAB["pins"]("apiary")
        new = TOOL["pins"]()
        self.assertEqual(len(new), 119)
        self.assertEqual(set(old), set(new))
        self.assertEqual(sum(v["kind"] == "native-mod" for v in new.values()), 33)
        self.assertEqual(sum(new[k] != old[k] for k in old), 21)
        self.assertEqual(new["jade_horizon"], old["jade_horizon"])
        self.assertEqual(new["jei_hzn"]["version"], "0.10.15")
        self.assertNotEqual(new["jei_hzn"]["sha256"], old["jei_hzn"]["sha256"])
        self.assertFalse(any("+" in p["version"] for p in new.values()))

    def test_trial_evidence_matches_locks_and_launch_results(self):
        report = json.loads(Path(__file__).with_name("max-registry-trial.json").read_bytes())
        case = report["groups"]["current"]
        self.assertEqual(case["pack_sha256"], TRIAL["sha256"])
        self.assertEqual(case["version"], TRIAL["version"])
        self.assertEqual(case["grouped_projects"], 120)
        self.assertFalse(case["public_matches_all"] or report["published"] or report["authorization_claimed"])
        self.assertEqual(case["expected"] - case["matched"], len(report["public_gaps"]))
        self.assertEqual(case["owner_signatures"], ["chunkmap"])
        self.assertEqual(case["build_suffixes"], [])
        self.assertEqual(case["occupied_versions"], [])
        pins = TOOL["pins"]()
        for key, gap in report["public_gaps"].items():
            self.assertEqual(pins[key]["version"], gap["version"])
        ui = report["modpacks"]
        self.assertEqual(ui["verified"], ui["enabled"] + ui["held"])
        self.assertEqual((ui["verified"], ui["enabled"], ui["held"]), (119, 86, 33))
        self.assertEqual((ui["public_downloads"], ui["local_downloads"]), (case["matched"], 26))
        self.assertTrue(ui["record_at_100"] and ui["selected_in_stock_cli"] and ui["sidebar_handler"])
        self.assertFalse(ui["trust_modified"])
        control = report["groups"]["control"]
        self.assertNotEqual(case["pack_sha256"], control["pack_sha256"])
        self.assertEqual(set(control["exit_codes"].values()), {0})
        self.assertEqual(control["matched"], case["matched"] + 1)
        self.assertFalse(control["public_matches_all"])
        self.assertEqual(report["generated_index_install"]["only_changed_dependency"], "chunkmap")
        self.assertEqual(report["generated_index_install"]["installed_archives"], 119)

    def test_aligned_rebuilds_only_change_five_wasm_archives(self):
        original = TOOL["pins"]()
        aligned = TOOL["aligned_pins"]()
        self.assertEqual(TOOL["pins"](), original)
        self.assertEqual(original.keys(), aligned.keys())
        changed = {k for k in original if aligned[k] != original[k]}
        self.assertEqual(changed, set(TRIAL["aligned"]["wasm"]))
        self.assertEqual(len(changed), 5)
        for key in changed:
            guest = TRIAL["aligned"]["wasm"][key]
            self.assertEqual(aligned[key]["kind"], "mod")
            self.assertEqual(aligned[key], dict(original[key], sha256=guest["sha256"]))
        self.assertNotEqual(TRIAL["aligned"]["sha256"], TRIAL["sha256"])
        self.assertEqual(TOOL["check_engine"](engine()), 33)

    def test_aligned_results_preserve_public_and_private_distinction(self):
        report = json.loads(Path(__file__).with_name("max-aligned.json").read_bytes())
        self.assertEqual(report["pack_sha256"], TRIAL["aligned"]["sha256"])
        self.assertEqual(report["version"], TRIAL["aligned"]["version"])
        self.assertFalse(report["published"] or report["authorization_claimed"])
        self.assertEqual(report["changed_archives"], sorted(TRIAL["aligned"]["wasm"]))
        self.assertEqual(list(report["registry"]["stock_admission_conflicts"]), ["chunkmap"])
        self.assertEqual(report["registry"]["exit_codes"]["build"], 1)
        self.assertEqual(set(report["signed_control"]["exit_codes"].values()), {0})
        self.assertNotEqual(report["signed_control"]["pack"]["sha256"], report["pack_sha256"])
        for install in (report["cli"], report["window"]):
            self.assertEqual(install["verified"], 119)
            self.assertEqual((install["enabled"], install["held"]), (86, 33))
            self.assertEqual((install["public_files"], install["local_files"]), (93, 26))
            self.assertFalse(install["trust_modified"])
        for field in ("selected_in_stock_cli", "record_at_100", "sidebar_handler"):
            self.assertTrue(report["window"][field])
        self.assertEqual(report["after_review"]["enabled"], 119)
        self.assertEqual(report["after_review"]["left_out"], [])
        for session in (report["game"], report["previous_game"]):
            self.assertEqual(session["recipe"]["crafted"], 1)
            self.assertEqual(session["recipe"]["output"], "ae2:inscriber")
            self.assertEqual(set(session["visits"]), {"enter", "reload"})
            for evidence in session["visits"].values():
                self.assertEqual((evidence["exit"], evidence["versions"]), (0, 119))
                self.assertTrue(evidence["inventory_unchanged"])
                self.assertGreater(evidence["jade"]["-back"]["title_pixels"], 0)
        server = report["previous_dedicated"]
        self.assertEqual(server["pack_sha256"], TRIAL["sha256"])
        self.assertEqual(server["unchanged_waiting_jobs"], 2)
        for phase in ("delivered", "confirmed"):
            self.assertEqual(server["stages"][phase]["pending"], [0, 0])
            self.assertEqual(server["stages"][phase]["chests"], [1, 1])

    def test_miner_panels_preserve_all_native_pins_and_require_matching_core(self):
        previous = TOOL["aligned_pins"]()
        updated = TOOL["panel_pins"]()
        self.assertEqual(previous.keys(), updated.keys())
        core, miner = "infinity_nexus_core", "infinity_nexus_miner"
        self.assertEqual({k for k in previous if updated[k] != previous[k]}, {core, miner})
        self.assertEqual({k for k in previous if updated[k]["version"] != previous[k]["version"]}, {miner})
        self.assertEqual(updated[miner]["version"], "1.0.5")
        self.assertEqual(updated[core]["version"], "1.0.3")
        self.assertEqual(TOOL["aligned_pins"](), previous)
        self.assertEqual(TOOL["check_engine"](engine()), 33)
        pair = deepcopy(TRIAL["panels"]["wasm"])
        pair[core] = TRIAL["aligned"]["wasm"][core]
        with self.assertRaisesRegex(ValueError, "different Core"):
            TOOL["panel_pins"](pair)
        with self.assertRaisesRegex(ValueError, "matching Core"):
            TOOL["panel_pins"]({miner: pair[miner]})
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", aligned=True, panels=True)

    def test_overlay_and_launcher_evidence(self):
        report = json.loads(Path(__file__).with_name("max-panels.json").read_bytes())
        self.assertEqual(report["pack_sha256"], TRIAL["panels"]["sha256"])
        self.assertEqual(report["changed_pins"], sorted(TRIAL["panels"]["wasm"]))
        self.assertFalse(report["published"] or report["public"]["public_matches_all"])
        self.assertTrue(report["window"]["record_at_100"] and report["window"]["selected_in_stock_cli"])
        self.assertEqual(report["window"]["local_downloads"], 119)
        self.assertEqual(report["cli"]["local_files"], 119)
        self.assertEqual(report["after_review"]["enabled"], report["client"]["saved_versions"])
        self.assertEqual(report["client"]["saved_versions"], 119)
        self.assertTrue(report["client"]["miner_slots_unchanged"])
        pixels = report["client"]["pixel_differences"]
        self.assertGreater(pixels["old"]["status"], 10000)
        for label in ("miner", "compact"):
            for stage in ("clean", "restored"):
                diff = pixels[label + "-" + stage]
                self.assertEqual(diff["status"], 0)
                self.assertGreater(diff["items_below"], 2000)

    def test_zoom_replaces_only_the_public_wasm_pin(self):
        parent = TOOL["inscriber_pins"]()
        trial = TOOL["zoom_pins"]()
        self.assertEqual(trial.keys(), parent.keys())
        self.assertEqual({key for key in parent if parent[key] != trial[key]}, {"zoom"})
        self.assertEqual(trial["zoom"], {
            "kind": "mod",
            "version": "3.1.0",
            "sha256": "25dc3941c5e3b4c4649ae823732d5b8fbb7958e99e7de8c9cb0035d53e1a5b2a",
        })
        self.assertEqual(parent["zoom"]["version"], "3.0.5")
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", inscriber=True, zoom=True)
        with self.assertRaisesRegex(ValueError, "exact Apiary"):
            TOOL["build"](b"", zoom=True)

    def test_zoom_reuses_only_the_exact_inscriber_native_receipt(self):
        old = engine()
        receipt = dict(old, mods=[
            dict(id=key, version=TOOL["inscriber_pins"]()[key]["version"], sha256=digest)
            for key, digest in TOOL["inscriber_sources"]().items()
        ])
        self.assertEqual(TOOL["check_engine"](receipt, zoom=True), 33)
        self.assertEqual(TOOL["check_engine"](receipt, inscriber=True), 33)
        with self.assertRaisesRegex(ValueError, "differs from trial sources"):
            TOOL["check_engine"](old, zoom=True)

    def test_jade_inherits_the_same_119_archives_and_33_native_sources(self):
        self.assertEqual(TAB["pins"]("jade"), TAB["pins"]("zoom"))
        self.assertEqual(TAB["native_sources"]("jade"), TAB["native_sources"]("zoom"))
        self.assertEqual(TAB["metadata"]("jade"), TAB["metadata"]("zoom") | {
            "version": TOOL["JADE"]["version"], "sha256": TOOL["JADE"]["sha256"],
        })
        with self.assertRaisesRegex(ValueError, "exact Zoom"):
            TOOL["jade_default"](b"not a pack")
        with self.assertRaisesRegex(ValueError, "one generation"):
            TOOL["build"](b"", zoom=True, jade=True)

    def test_jade_packs_only_one_new_setting_and_retains_comments(self):
        path = TOOL["JADE_SCALE"]
        manifest = TOOL["MANIFEST"]
        trial = TOOL["JADE"]
        first = ('version = "' + TOOL["ZOOM"]["version"] + '"\n[[mods]]\nid = "jade_horizon"\n').encode()

        def fixture(members):
            data = BytesIO()
            with ZipFile(data, "w") as package:
                package.comment = b"preserve"
                for name, body in members.items():
                    entry = ZipInfo(name, (2026, 12, 29, 0, 0, 0))
                    entry.create_system = 0
                    entry.compress_type = ZIP_DEFLATED
                    entry.external_attr = 0o100644 << 16
                    package.writestr(entry, body)
            return data.getvalue()

        original = {manifest: first, **{f"overrides/setting{i}": bytes([i]) for i in range(10)}}
        expected = original | {manifest: first.replace(b"119.8.24", b"119.8.25"), path: b"0.5\n"}
        old, new = fixture(original), fixture(expected)
        with patch.dict(trial, parent_sha256=sha256(old).hexdigest(), sha256=sha256(new).hexdigest()):
            self.assertEqual(TOOL["jade_default"](old), new)
        existing = fixture(original | {path: b"1.5\n"})
        with patch.dict(trial, parent_sha256=sha256(existing).hexdigest()):
            with self.assertRaisesRegex(ValueError, "members"):
                TOOL["jade_default"](existing)

    def test_mutated_trial(self):
        for field, value in (("kind", "mod"), ("version", "0.10.15+test"), ("sha256", "bad")):
            damaged = deepcopy(TRIAL)
            damaged["replace"]["jei_hzn"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                TOOL["pins"](damaged)

    def test_manifest_rewrite_preserves_order_and_other_fields(self):
        text = 'format = 1\nid = "horizon_infinity_max"\ngame = "26.4.1"\n'
        text += 'version = "0.1.0-experimental.119.8.18"\nauthors = ["fixture"]\n'
        old = TAB["pins"]("apiary")
        for key, p in reversed(old.items()):
            text += f'\n[[mods]]\nid = "{key}"\nversion = "{p["version"]}"\nsha256 = "{p["sha256"]}"\n'
        manifest = tomllib.loads(TOOL["edit"](text, TOOL["pins"]()))
        self.assertEqual(manifest["authors"], ["fixture"])
        self.assertEqual(manifest["version"], TRIAL["version"])
        self.assertEqual([p["id"] for p in manifest["mods"]], list(reversed(old)))
        with self.assertRaises(ValueError):
            TOOL["edit"](text.replace("ae2_horizon", "other"), TOOL["pins"]())

    def test_archive_rejects_unreviewed_input(self):
        with self.assertRaisesRegex(ValueError, "exact Apiary"):
            TOOL["build"](b"not the source pack")

    def test_source_changes_need_new_receipt(self):
        self.assertEqual(TOOL["check_engine"](engine()), 33)
        for key in TRIAL["changed_native_sources"]:
            prior = engine()
            row = next(p for p in prior["mods"] if p["id"] == key)
            row["sha256"] = TAB["native_sources"]("apiary")[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                TOOL["check_engine"](prior)

    def test_wrong_build_or_partial_build(self):
        for patch in (dict(left_out=["jei_hzn"]), dict(target="server"), dict(horizon="other"),
                      dict(mods=[]), dict(external_source=True)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                TOOL["check_engine"](engine() | patch)
