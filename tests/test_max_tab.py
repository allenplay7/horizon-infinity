"""Keep the release candidate, private 119 import and game verification separate."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_tab.py"))
PINS, BLOCKERS, BUILD = [TOOL[k] for k in ("pins", "blockers", "build")]


class MaxTabTests(unittest.TestCase):
    def test_viewers_retain_all_56_and_six_settings(self):
        old, before = list(TOOL["EDITIONS"]["editions"]())[-1]
        new, data = BUILD("viewers")
        self.assertEqual(new["id"], old["id"])
        self.assertEqual(len(new["mods"]), 58)
        self.assertTrue(all(m in new["mods"] for m in old["mods"]))
        self.assertEqual(set(PINS("viewers")) - {m["id"] for m in old["mods"]},
                         {"jei_horizon", "jade_horizon"})
        with ZipFile(BytesIO(data)) as z, ZipFile(BytesIO(before)) as base:
            self.assertEqual(len(z.namelist()), 7)
            for name in z.namelist():
                if name.startswith("overrides/"):
                    self.assertEqual(z.read(name), base.read(name))

    def test_private_game_and_world_trial_share_all_119_pins(self):
        pins = PINS("full")
        self.assertEqual(pins, PINS("worlds"))
        self.assertEqual(len(pins), 119)
        self.assertEqual(sum(p["kind"] == "native-mod" for p in pins.values()), 33)
        self.assertEqual(pins["jei_hzn"]["kind"], "native-mod")
        self.assertEqual(pins["jade_horizon"], PINS("viewers")["jade_horizon"])
        self.assertFalse({"gearbox_waila", "jei_horizon", "loi"}.intersection(pins))
        overrides = TOOL["LOCK"]["full"]["overrides"]
        self.assertEqual(sum(n.startswith(TOOL["WORLD_PREFIX"]) for n in overrides), 14)
        self.assertEqual(sum(n.startswith(TOOL["RESOURCE_PREFIX"]) for n in overrides), 4)
        with self.assertRaisesRegex(ValueError, "asset pins"):
            BUILD("full")

    def test_only_five_packages_change_for_unprepared_profiles(self):
        prepared = PINS("full")
        cold = PINS("cold")
        self.assertEqual(prepared.keys(), cold.keys())
        changed = {key for key in prepared if prepared[key] != cold[key]}
        self.assertEqual(changed, set(TOOL["LOCK"]["cold"]["replace"]))
        for key in changed:
            self.assertEqual(cold[key]["kind"], "mod")
            self.assertEqual(cold[key]["version"], prepared[key]["version"] + "+infinity.1")
        self.assertEqual(set(TOOL["LOCK"]["native_sources"]),
                         {k for k, p in cold.items() if p["kind"] == "native-mod"})

    def test_preflight_only_changes_jei_from_the_references_trial(self):
        previous = PINS("references")
        current = PINS("preflight")
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual({key for key in current if current[key] != previous[key]}, {"jei_hzn"})
        self.assertEqual(current["jei_hzn"]["version"], "0.10.12+foundry.17.4")
        self.assertEqual(current["jei_hzn"]["kind"], "native-mod")
        baseline_sources = TOOL["native_sources"]("references")
        locked_sources = TOOL["native_sources"]("preflight")
        self.assertEqual(locked_sources.keys(), baseline_sources.keys())
        self.assertEqual({key for key in locked_sources if locked_sources[key] != baseline_sources[key]},
                         {"jei_hzn"})
        self.assertEqual(TOOL["metadata"]("preflight")["version"], "0.1.0-experimental.119.8.4")
        self.assertIn("preflight", TOOL["STOCK_TARGETS"])
        self.assertIn("preflight", TOOL["REFERENCE_TARGETS"])

    def test_flowers_only_changes_regions_from_the_preflight_trial(self):
        previous = PINS("preflight")
        current = PINS("flowers")
        self.assertEqual(len(current), 119)
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual({key for key in current if current[key] != previous[key]}, {"regions_unexplored"})
        self.assertEqual(current["regions_unexplored"]["kind"], "mod")
        self.assertEqual(TOOL["native_sources"]("flowers"), TOOL["native_sources"]("preflight"))
        self.assertEqual(TOOL["metadata"]("flowers")["version"], "0.1.0-experimental.119.8.4.flowers.2")
        self.assertIn("flowers", TOOL["STOCK_TARGETS"])
        self.assertIn("flowers", TOOL["HYACINTH_TARGETS"])
        self.assertIn("flowers", TOOL["REFERENCE_TARGETS"])

    def test_atlas_only_replaces_three_archive_and_native_source_hashes(self):
        previous = PINS("preflight")
        current = PINS("atlas")
        expected = {"expandeddelight", "farmersdelight", "toms_storage"}
        self.assertEqual(len(current), 119)
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual({key for key in current if current[key] != previous[key]}, expected)
        for key in expected:
            self.assertEqual(current[key]["version"], previous[key]["version"])
            self.assertEqual(current[key]["kind"], "native-mod")
        prior_sources = TOOL["native_sources"]("preflight")
        current_sources = TOOL["native_sources"]("atlas")
        self.assertEqual(current_sources.keys(), prior_sources.keys())
        self.assertEqual({key for key in current_sources if current_sources[key] != prior_sources[key]}, expected)
        self.assertEqual(TOOL["metadata"]("atlas")["version"], "0.1.0-experimental.119.8.4.atlas.1")
        self.assertIn("atlas", TOOL["STOCK_TARGETS"])
        self.assertIn("atlas", TOOL["REFERENCE_TARGETS"])

    def test_unified_combines_only_atlas_and_flowers_package_changes(self):
        base = PINS("preflight")
        atlas = PINS("atlas")
        flowers = PINS("flowers")
        unified = PINS("unified")
        self.assertEqual(len(unified), 119)
        self.assertEqual(unified.keys(), base.keys())
        self.assertEqual({key for key in unified if unified[key] != atlas[key]}, {"regions_unexplored"})
        self.assertEqual(unified["regions_unexplored"], flowers["regions_unexplored"])
        self.assertEqual({key for key in unified if unified[key] != flowers[key]}, TOOL["ATLAS_PROVIDERS"])
        self.assertEqual(TOOL["native_sources"]("unified"), TOOL["native_sources"]("atlas"))
        self.assertEqual(TOOL["metadata"]("unified")["version"], "0.1.0-experimental.119.8.5")
        self.assertIn("unified", TOOL["STOCK_TARGETS"])

    def test_nightly_refresh_replaces_nine_native_sources_and_harvest(self):
        prior, current = PINS("unified"), PINS("nightly")
        self.assertEqual(len(current), 119)
        self.assertEqual(current.keys(), prior.keys())
        changed = {key for key in current if current[key] != prior[key]}
        self.assertEqual(changed, TOOL["NIGHTLY_PORTS"] | {TOOL["NIGHTLY_HARVEST"]})
        baseline = TOOL["native_sources"]("unified")
        sources = TOOL["native_sources"]("nightly")
        self.assertEqual(len(sources), 33)
        self.assertEqual(sources.keys(), baseline.keys())
        self.assertEqual({key for key in sources if sources[key] != baseline[key]}, TOOL["NIGHTLY_PORTS"])
        row = TOOL["metadata"]("nightly")
        self.assertEqual(row["version"], "0.1.0-experimental.119.8.7")
        self.assertEqual(row["base"], "nightly-2026-12-28-a397cae")
        self.assertTrue(row["sdk"].startswith("a397cae"))
        for target in ("preflight", "atlas", "flowers", "unified"):
            self.assertTrue(TOOL["metadata"](target)["sdk"].startswith("0ee5716"))

    def test_atlas_rejects_unreviewed_provider_set_version_or_overlay(self):
        row = TOOL["LOCK"]["atlas"]
        replacements = row["replace"]
        for bad in (dict(replacements, jei_hzn=PINS("preflight")["jei_hzn"]),
                    replacements | {"farmersdelight": dict(replacements["farmersdelight"], version="0.0.1")}):
            with patch.dict(row, replace=bad), self.assertRaisesRegex(ValueError, "three public native atlas"):
                PINS("atlas")
        with patch.dict(row["native_sources"], farmersdelight="bad"):
            with self.assertRaisesRegex(ValueError, "Invalid native atlas source hash"):
                TOOL["native_sources"]("atlas")
        with self.assertRaisesRegex(ValueError, "Changed Max atlas overlay"):
            TOOL["atlas_overlay"](b"not the reviewed input")

    def test_native_receipt_rejects_partial_build_or_a_changed_source(self):
        pins = PINS("cold")
        native = TOOL["LOCK"]["native_sources"]
        mods = [dict(id=k, version=pins[k]["version"], sha256=v) for k, v in native.items()]
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            ids = list(pins)
            enabled = dict.fromkeys(ids[:104], "both") | dict.fromkeys(ids[104:], "client")
            (cache / "horizon-enabled-mods.json").write_bytes(json.dumps(enabled).encode())
            (cache / "biome-modifiers.json").write_bytes(json.dumps(dict(enabled_mods=ids[:104])).encode())
            for rows, skipped in [(mods[:-1], []), (mods, ["jei_hzn"]), (mods + mods[:1], []),
                                  (mods[:-1] + [dict(mods[-1], sha256="0" * 64)], [])]:
                with self.assertRaisesRegex(ValueError, "native build"):
                    TOOL["runtime_files"](cache, cache, dict(mods=rows, left_out=skipped), "cold")

    def test_catalog_checks_hash_kind_version_ambiguity_and_revocation(self):
        expected = PINS("full")
        projects = [dict(id=k, kind=p["kind"], versions=[dict(version=p["version"], game="26.4.1", file={"sha256": p["sha256"]})])
                    for k, p in expected.items()]
        index = dict(schema=1, projects=projects, revoked=[])
        self.assertEqual(BLOCKERS(expected, index), {})
        a, b, c, d, e = projects[:5]
        projects.remove(a)
        b["kind"] = "modpack"
        c["versions"][0]["version"] = "9.9"
        d["versions"][0]["file"]["sha256"] = "0" * 64
        self.assertEqual(BLOCKERS(expected, index),
                         {a["id"]: "unlisted", b["id"]: "kind", c["id"]: "version", d["id"]: "sha256"})
        for record in (dict(id=e["id"]), dict(id=e["id"], sha256=expected[e["id"]]["sha256"])):
            index["revoked"] = [record]
            with self.assertRaisesRegex(ValueError, "Revoked"):
                BLOCKERS(expected, index)
        index["revoked"] = []
        e["versions"] *= 2
        with self.assertRaisesRegex(ValueError, "Duplicate version"):
            BLOCKERS(expected, index)

    def test_import_cannot_be_mistaken_for_activation(self):
        data = BytesIO()
        with ZipFile(data, "w") as archive:
            archive.writestr("overrides/options.txt", b"settings")
        data = data.getvalue()
        expected = {}
        entries = []
        with TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            home.mkdir()
            for name, folder, kind in (("jade", "horizon-mods", "mod"), ("jei", "horizon-native-mods", "native-mod")):
                filename = f"{folder}/{name}.hmod"
                (home / folder).mkdir()
                (home / filename).write_bytes(name.encode())
                digest = sha256(name.encode()).hexdigest()
                expected[name] = dict(kind=kind, version="1", sha256=digest)
                entries.append(dict(project=name, title=name.upper(), file=filename, source="horizon",
                                    checksum="SHA-256:" + digest, version="1"))
            receipt = dict(id=TOOL["PACK_ID"], sha256=sha256(data).hexdigest(), mods=["jade 1", "jei 1"],
                           version=TOOL["LOCK"]["full"]["version"], held_off=["JEI"])
            (home.parent / "pack.json").write_bytes(json.dumps(receipt).encode())
            (home / "mod-browser.json").write_bytes(json.dumps(dict(entries=entries)).encode())
            (home / "options.txt").write_bytes(b"settings")
            (home / "horizon-mods.txt").write_bytes(b"mod.jade:true\n")
            check = TOOL["verify_install"]
            with patch.dict(check.__globals__, pins=lambda _: expected):
                self.assertEqual(check(home, "full", data), dict(verified=2, enabled=1, held_native=["jei"]))
                (home / "horizon-mods.txt").write_bytes(b"mod.jade:true\nmod.jei:true\n")
                with self.assertRaisesRegex(ValueError, "hold list"):
                    check(home, "full", data)
                (home / "horizon-native-mods/jei.hmod").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "installed file"):
                    check(home, "full", data)
