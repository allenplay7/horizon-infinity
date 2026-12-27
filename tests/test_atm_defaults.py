"""Guard generated defaults against drift from the pinned ATM10 overrides."""
from collections import Counter
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
GENERATE = runpy.run_path(str(ROOT / "tools/generate-configs.py"))
CHECK = runpy.run_path(str(ROOT / "tools/check-atm-defaults.py"))
COMPARE = CHECK["compare"]


class AtmDefaults(unittest.TestCase):
    def test_fresh_workshop_stage_seeds_menril_on_both_roles_only(self):
        prepare = runpy.run_path(str(ROOT / "tools/stage-trial.py"))["prepare"]
        scope = prepare.__globals__
        filename = "gearbox_veinminer-common.toml"
        base = tomllib.loads((ROOT / "configs/defaults" / filename).read_text(encoding="utf-8"))
        records = {"pack/native.lock.json": {}, "pack/next-trials.json": {"candidates": {}},
                   "pack/pack.lock.json": {}}
        installer = {**scope["installer"], "configuration": lambda home, *_: GENERATE["apply"](home)}
        with tempfile.TemporaryDirectory() as temp, patch.dict(scope, {
            "installer": installer, "read": records.__getitem__, "expand": {"verify_side": Mock()},
        }), redirect_stdout(io.StringIO()):
            for workshop in (False, True):
                stage = Path(temp) / str(workshop)
                prepare(stage, stage / "native-source", [], outlands=workshop)
                for side in ("client", "server"):
                    text = (stage / side / "config" / filename).read_text(encoding="utf-8")
                    tags = base["group_tags"] + (["integrateddynamics:menril_logs"] if workshop else [])
                    self.assertEqual(tomllib.loads(text), {**base, "group_tags": tags})
                    line, = [line for line in text.splitlines() if line.startswith("group_tags = ")]
                    self.assertEqual(tomllib.loads(line)["group_tags"], tags)

    def test_workshop_menril_seeding_preserves_existing_profile_and_world_configs(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            filename = "gearbox_veinminer-common.toml"
            profile = home / "config" / filename
            world = home / "InfinityHarvest/serverconfig" / filename
            for config, cap in ((profile, 32), (world, 8)):
                config.parent.mkdir(parents=True)
                config.write_bytes(f'# custom\r\nmax_blocks = {cap}\r\ngroup_tags = ["minecraft:logs"]\r\n'.encode())
            before = {config: config.read_bytes() for config in (profile, world)}
            GENERATE["seed_workshop_menril"](home)
            self.assertEqual({config: config.read_bytes() for config in before}, before)

    def test_workshop_menril_guest_and_host_captures(self):
        fixture = os.getenv("INFINITY_OUTLANDS_CPU_DIR")
        if not fixture:
            self.skipTest("Set INFINITY_OUTLANDS_CPU_DIR to check the private Menril captures")
        folder = Path(fixture) / "workshop-core-pair"
        variants = ("menril_log", "menril_log_filled", "menril_log_stripped", "menril_wood", "menril_wood_stripped")
        ids = [f"integrateddynamics:{block}" for block in variants]
        states = [f"{block}[axis=y]" for block in ids]
        states[1] = f"{ids[1]}[axis=y,facing=north]"
        row = states + ["minecraft:oak_log[axis=y]"]
        expected = {
            "base": (1, {ids[0]: 1}),
            # The stacked log is above the captured row. Its second drop and wear show it broke.
            "twin": (1, {ids[0]: 2}),
            "group": (5, dict.fromkeys(ids, 1)),
        }
        if not any((folder / f"menril-{name}.json").is_file() for name in expected):
            self.skipTest("No Menril captures in the private Workshop fixture")
        for name, (row_broken, drops) in expected.items():
            with self.subTest(trial=name):
                sample = json.loads((folder / f"menril-{name}.json").read_bytes())
                self.assertEqual(sample["views"], [row, row])
                end_row = ["minecraft:air"] * row_broken + row[row_broken:]
                self.assertEqual(sample["final"], [end_row, end_row])
                reply = sample["reply"]
                self.assertIs(reply["ok"], True)
                self.assertEqual((reply["block_before"], reply["block"]), (row[0], "minecraft:air"))
                self.assertEqual(reply["picked_up"], drops)
                self.assertEqual((reply["drops"], reply["on_ground"], reply["items_left_on_ground"]), ({}, [], 0))
                self.assertEqual(sample["ground"]["entities"], [])
                self.assertEqual(sample["after"]["counts"], Counter(sample["before"]["counts"]) + Counter(drops))

                first, last = sample["before"]["held"], sample["after"]["held"]
                self.assertEqual(sample["start"]["held"], first)
                self.assertEqual(reply["held"], last)
                self.assertEqual(sample["end"]["held"], last)
                wear = sum(drops.values())
                for held in (first, last):
                    self.assertEqual((held["item"], held["count"], held["max_damage"]),
                                     ("minecraft:iron_axe", 1, 250))
                    self.assertEqual(held["durability_left"], 250 - held.get("damage", 0))
                self.assertEqual(last["damage"] - first.get("damage", 0), wear)
                self.assertEqual((sample["start"]["gamemode"], sample["end"]["gamemode"]), ("survival", "survival"))

    def test_public_and_workshop_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["seed_outlands"](home)
            GENERATE["apply"](home, expanded=True)
            self.assertEqual([row[-1] for row in COMPARE(home)], ["match"] * 6)
            GENERATE["seed_native"](home)
            self.assertEqual([row[-1] for row in COMPARE(home, True)], ["match"] * 11)

    def test_reports_drift_without_rewriting(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            self.assertEqual([row[-1] for row in COMPARE(home)], ["missing file"] * 6)
            GENERATE["seed_outlands"](home)
            path = home / "config/ench_desc.json"
            for content, expected in (
                ('{"only_on_books":{"value":1}}', "different"),
                ('{"only_on_books":{"value":false}}', "different"),
                ('bad', "unreadable file or missing field"),
            ):
                path.write_bytes(content.encode())
                status = next(row[-1] for row in COMPARE(home) if row[1] == "only_on_books.value")
                self.assertEqual(status, expected)
                self.assertEqual(path.read_bytes(), content.encode())

    def test_server_skips_only_client_fields_and_fails_for_missing_common(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["apply"](home)
            (home / "horizon-mods.txt").write_text(
                "mod.jei_horizon:true\nmod.ae2_horizon:true\nmod.gearbox_veinminer:true\n",
                encoding="utf-8",
            )
            rows = list(COMPARE(home, server=True, include_skipped=True))
            self.assertEqual([row[-1] for row in rows], ["skipped (client only)"] * 4 + ["match"] * 2)
            (home / "config/gearbox_veinminer-common.toml").unlink()
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(CHECK["main"]([str(home), "--server"]), 1)
            self.assertIn("1/2 verified settings match. 4 skipped.", output.getvalue())
            self.assertIn("max_blocks  ATM10=64  missing file", output.getvalue())

    def test_invalid_server_world_cannot_fall_back_to_profile_values(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["apply"](home)
            GENERATE["seed_native"](home)
            for text in ['world = 1', '[world]\nname = "../elsewhere"', '[world]\nname = ""']:
                (home / "server.toml").write_text(text)
                with self.assertRaisesRegex(ValueError, "Invalid world"):
                    list(COMPARE(home, True, server=True))

    def test_workshop_server_reads_world_override_for_its_server_settings_only(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["apply"](home)
            GENERATE["seed_native"](home)
            self.assertEqual([row[-1] for row in COMPARE(home, True, server=True)], ["match"] * 7)
            (home / "server.toml").write_text('[world]\nname = "Existing"\n', encoding="utf-8")
            override = home / "Existing/serverconfig"
            (override / "mekanism").mkdir(parents=True)
            target = override / "mekanism/heat-generator.json"
            global_settings = json.loads((home / "config/mekanism/heat-generator.json").read_bytes())
            target.write_text(json.dumps({**global_settings, "heatGeneration": 17}), encoding="utf-8")
            (override / "gearbox_veinminer-common.toml").write_text("max_blocks = 1", encoding="utf-8")
            rows = list(COMPARE(home, True, server=True))
            self.assertIn(("Existing/serverconfig/mekanism/heat-generator.json", "heatGeneration", 800, "different"), rows)
            self.assertIn(("gearbox_veinminer-common.toml", "max_blocks", 64, "match"), rows)
            self.assertEqual(sum(row[-1] == "match" for row in rows), 6)
            self.assertEqual(json.loads(target.read_bytes())["heatGeneration"], 17)

    def test_enabled_stock_viewer_with_missing_key_fails_even_with_flag_whitespace(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            GENERATE["seed_outlands"](home)
            GENERATE["apply"](home)
            (home / "horizon-mods.txt").write_text(" mod.jei_horizon : true \n", encoding="utf-8")
            (home / "horizon-mods/.horizon-mod-data/jei_horizon/max_rows").unlink()
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(CHECK["main"]([str(home)]), 1)
            self.assertIn("max_rows  ATM10=99  missing file", output.getvalue())
            self.assertIn("5/6 verified settings match. 0 skipped.", output.getvalue())

    def test_source_default_matches_keep_unit_and_profile_tuning_separate(self):
        report = json.loads((ROOT / "database/atm-settings.json").read_bytes())
        rows = report["packages"]
        viewer = rows["jei_hzn"]["verified_source_defaults"]
        self.assertEqual(len(viewer), 9)
        self.assertTrue(all(row["matches"] for row in viewer))
        self.assertFalse(any(row["mod"] == "jei_hzn" for row in report["supported_mappings"]))
        energy = {row["horizon_key"]: row for row in rows["mekanism"]["verified_source_defaults"]}
        self.assertEqual(len(energy), 13)
        self.assertTrue(all(row["matches"] for row in energy.values()))
        for key, joules, fe in (
            ("basic_energy_cube_capacity_fe", 4_000_000, 1_600_000),
            ("ultimate_energy_cube_output_fe_per_tick", 256_000, 102_400),
            ("heat_generator_capacity_fe", 160_000, 64_000),
        ):
            self.assertEqual(energy[key]["atm_value"], joules)
            self.assertEqual(energy[key]["comparable_atm_value"], fe)
            self.assertEqual(energy[key]["horizon_default"], fe)

    def test_all_late_crafts_packages_are_indexed(self):
        load = lambda name: json.loads((ROOT / name).read_bytes())
        rows = load("database/atm-settings.json")["packages"]
        trial = load("tests/late-crafts.json")
        catalog = load("database/content-catalog.json")["packages"]
        self.assertIn("infinity_local_world_registrations", rows)
        for key in trial["catalog_matches"]:
            self.assertEqual(rows[key]["versions"]["late-crafts"], catalog[key]["version"])
