"""Exercise completion and publication without network or live profiles."""

from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/complete-workshop.py"))
SCOPE = TOOL["complete"].__globals__
WORLD = TOOL["WORLD"]
RECEIPT = TOOL["RECEIPT"]
CORE = TOOL["CORE"]


def hmod(path, key, version="1"):
    with ZipFile(path, "w") as archive:
        archive.writestr(ZipInfo("horizon-mod.toml"), f'id = "{key}"\nversion = "{version}"\nside = "both"\n')


def terminal_records():
    read = TOOL["read"]
    original = read("pack/workshop-outlands.json")
    layer = read("pack/workshop-layers.json")
    original["native"].update(layer["native"])
    original["native"]["lootr"] = read("pack/workshop-lootr.json")["source"]
    original["native"]["dimstorage"] = read("pack/workshop-dimstorage.json")["source"]
    original["resources"]["infinity-layers.zip"] = read("pack/workshop-crystalite.json")["resource_sha256"]
    for side in TOOL["SIDES"]:
        original[side]["vaststar"] = layer["vaststar_sha256"]
    terminal = read("pack/workshop-terminal.json")
    current = deepcopy(original)
    current["native"]["jei_hzn"] = terminal["jei"]["source"]
    for side in TOOL["SIDES"]:
        current[side]["ae2_horizon"] = terminal["ae2"]["sha256"]
    return original, current


class CompleteWorkshopTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temporary).resolve() / "stage"
        self.root.mkdir()
        self.trial = self.root.parent / "trial"
        for side in TOOL["SIDES"]:
            (self.root / side / "horizon-mods").mkdir(parents=True)
            (self.root / side / "horizon-mods.txt").write_bytes(b"mod.original:true\n")
            hmod(self.root / side / "horizon-mods/original.hmod", "original")
        for world in TOOL["worlds"](self.root):
            packs = world / "datapacks"
            packs.mkdir(parents=True)
            (packs / "fixture.zip").write_bytes(b"reviewed world pack")
        self.baseline = {"fixture.zip": sha256(b"reviewed world pack").hexdigest()}
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("Network or runtime forbidden")))

    def prepare(self, files):
        self.trial.mkdir()
        TOOL["prepare"](self.root, self.trial, files)
        for side in TOOL["SIDES"]:
            (self.trial / side / "horizon-mods.txt").write_bytes(b"mod.completed:true\n")

    def test_publish_refuses_modified_inputs_or_existing_receipt(self):
        files = TOOL["snapshot"](self.root)
        self.prepare(files)
        flags = self.root / "client/horizon-mods.txt"
        flags.write_bytes(b"mod.changed_while_preparing:true\n")
        with self.assertRaisesRegex(ValueError, "Staged profiles changed"):
            TOOL["publish"](self.root, self.trial, files, {})
        self.assertEqual(flags.read_bytes(), b"mod.changed_while_preparing:true\n")
        files = TOOL["snapshot"](self.root)
        (self.root / RECEIPT).write_bytes(b"existing receipt")
        with self.assertRaisesRegex(ValueError, "Staged profiles changed"):
            TOOL["publish"](self.root, self.trial, files, {})
        self.assertEqual((self.root / RECEIPT).read_bytes(), b"existing receipt")
        self.assertFalse(list(self.root.glob(".previous-*")))

    def test_publish_rolls_back_on_client_receipt_and_final_backup_failures(self):
        files = TOOL["snapshot"](self.root)
        self.prepare(files)
        real_rename = Path.rename
        failures = (
            (self.trial / "client", self.root / "client"),
            (self.trial / RECEIPT, self.root / RECEIPT),
            (None, self.trial / "originals"),
        )
        for source, dest in failures:
            with self.subTest(dest=dest.name):
                def rename(path, target):
                    if (source is None or path == source) and Path(target) == dest:
                        raise OSError("Injected publication failure")
                    return real_rename(path, target)

                with patch.object(Path, "rename", rename), self.assertRaisesRegex(OSError, "Injected"):
                    TOOL["publish"](self.root, self.trial, files, {"published": True})
                self.assertEqual(TOOL["snapshot"](self.root), files)
                self.assertFalse((self.root / RECEIPT).exists())
                self.assertFalse(list(self.root.glob(".previous-*")))
                for side in TOOL["SIDES"]:
                    self.assertEqual((self.trial / side / "horizon-mods.txt").read_bytes(), b"mod.completed:true\n")

    def test_successful_publish_moves_both_profiles_receipt_and_backups(self):
        files = TOOL["snapshot"](self.root)
        self.prepare(files)
        for side in TOOL["SIDES"]:
            relative = Path(side) / "horizon-mods/original.hmod"
            self.assertTrue((self.root / relative).samefile(self.trial / relative))
        TOOL["publish"](self.root, self.trial, files, {"published": True})
        self.assertEqual(json.loads((self.root / RECEIPT).read_bytes()), {"published": True})
        self.assertEqual(TOOL["snapshot"](self.trial / "originals"), files)
        self.assertFalse(list(self.root.glob(".previous-*")))
        for side in TOOL["SIDES"]:
            self.assertEqual((self.root / side / "horizon-mods.txt").read_bytes(), b"mod.completed:true\n")

    def test_refuses_started_world_or_changed_baseline_pack(self):
        with patch.dict(TOOL["STAGE"], {"expected_world_hashes": lambda *a, **kw: self.baseline}):
            self.assertEqual(TOOL["validate_start"](self.root), self.baseline)
            for world in TOOL["worlds"](self.root):
                level = world / "level.dat"
                level.touch()
                with self.assertRaisesRegex(ValueError, "uninitialized combined world"):
                    TOOL["validate_start"](self.root)
                level.unlink()
            (self.root / "client/saves/OtherWorld").mkdir()
            with self.assertRaisesRegex(ValueError, "only the unstarted Workshop solo world"):
                TOOL["validate_start"](self.root)
            (self.root / "client/saves/OtherWorld").rmdir()
            (TOOL["worlds"](self.root)[0] / "datapacks/fixture.zip").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "World packs differ"):
                TOOL["validate_start"](self.root)

    def test_dry_run_prepares_private_settings_and_does_not_publish(self):
        cache_core = self.root.parent / CORE["FILE"]
        stock = (ROOT / "dist" / CORE["FILE"]).read_bytes()
        cache_core.write_bytes(stock)
        for path in TOOL["core_paths"](self.root, self.root / "client", CORE):
            path.hardlink_to(cache_core)
        files = TOOL["snapshot"](self.root)
        staged = []
        wear_patched = []
        silver_patched = []

        def enhance(root, trial, cache, baseline, reuse):
            staged.append(trial)
            self.assertEqual(root, self.root)
            self.assertEqual(baseline, self.baseline)
            self.assertEqual(cache, self.root.parent / "cache")
            self.assertEqual(reuse, self.root.parent / "converted")
            (trial / "server/horizon-mods.txt").write_bytes(b"mod.changed_privately:true\n")
            self.assertEqual((root / "server/horizon-mods.txt").read_bytes(), b"mod.original:true\n")
            return baseline

        def inventory(trial, _):
            paths = TOOL["core_paths"](trial, trial / "client", CORE)
            self.assertTrue(paths[0].samefile(paths[1]))
            return {
                side: {CORE["KEY"]: sha256(path.read_bytes()).hexdigest()}
                for side, path in zip(("client", "server"), paths, strict=True)
            } | {"resources": {}}

        result = {side: {CORE["KEY"]: CORE["SHA256"]} for side in TOOL["SIDES"]}
        result.update({"resources": {}, "native": {"jei_hzn": "fixture"}, "world": self.baseline})
        with patch.dict(SCOPE, {
            "validate_start": lambda _: self.baseline,
            "native_check": lambda _: result["native"],
            "enhance": enhance,
            "patch_wear": wear_patched.append,
            "patch_silver": lambda trial: silver_patched.append(trial) or {},
            "inventory": inventory,
            "verify_lock": lambda record: self.assertEqual(record, result),
            "read": lambda name: TOOL["read"](name) if name == "pack/workshop-terminal.json" else result,
        }):
            self.assertEqual(TOOL["complete"](self.root, self.root.parent / "cache",
                                              reuse=self.root.parent / "converted"), result)
        self.assertEqual(len(staged), 1)
        self.assertEqual(staged, wear_patched)
        self.assertEqual(staged, silver_patched)
        self.assertFalse(staged[0].exists())
        self.assertEqual(TOOL["snapshot"](self.root), files)
        self.assertEqual(cache_core.read_bytes(), stock)
        self.assertFalse((self.root / RECEIPT).exists())

    def test_live_results_cover_current_outlands_replacements_and_shared_world_pins(self):
        pins = TOOL["read"]("pack/workshop-outlands.json")
        record = TOOL["read"]("tests/workshop-full.json")
        self.assertEqual(record["inputs_sha256"], sha256((ROOT / "pack/workshop-outlands.json").read_bytes()).hexdigest())
        for side in ("client", "server"):
            self.assertEqual(len(pins[side]) + len(pins["native"]), record[side + "_packages"])
        self.assertEqual(len(pins["world"]), record["world_zips_each"])
        self.assertEqual(record["solo"]["harvest"], record["dedicated"]["harvest"])
        self.assertEqual(record["client"]["traps"], 0)
        self.assertTrue(record["dedicated"]["storage"]["empty_after_withdrawal"])
        self.assertEqual(pins["server"].items() - pins["client"].items(), set())
        shared = TOOL["read"]("pack/miner-inventory.json")
        for name in ("map-scan", "miner-power", "waila-replies"):
            pin = TOOL["read"]("pack/" + name + ".json")
            shared[pin["id"]] = pin
        for key, pin in shared.items():
            self.assertEqual(pins["server"][key], pin["sha256"])
        for key, pin in TOOL["tool"]("stage-client-extras")["read_lock"]().items():
            self.assertEqual(pins["client"][key], pin["sha256"])
            self.assertNotIn(key, pins["server"])
        for name in TOOL["STRUCTURES"]:
            self.assertEqual(pins["world"][name], TOOL["OUTLANDS"]["world_pins"]()[name])
        self.assertEqual(pins["server"]["infinity_materials"], TOOL["ORE"]["MATERIALS_SHA"])
        self.assertEqual(pins["server"]["infinity_workshop_capstone"], TOOL["ORE"]["CAPSTONE_SHA"])

    def test_coverage_lists_each_workshop_package_and_world_pack_once(self):
        import re
        pins = TOOL["read"]("pack/workshop-outlands.json")
        page = (ROOT / "docs/workshop-coverage.md").read_text("utf8")
        for section, keys in (
            ("Native projects", pins["native"]),
            ("Shared archives", pins["server"]),
            ("Client only", pins["client"].keys() - pins["server"].keys()),
        ):
            table = page.split("## " + section + "\n")[1].split("## ")[0]
            self.assertCountEqual(re.findall(r"<br>`([a-z0-9_]+)`", table), keys)
        self.assertCountEqual(re.findall(r"^- `([^`]+[.]zip)`$", page, flags=re.M), pins["world"])
        detail = (ROOT / "docs/workshop-play.md").read_text("utf8")
        self.assertEqual(page.count("(workshop-play.md) |"), 16)
        for link in re.findall(r"\]\(([^)]+)\)", page + detail):
            path = link.split("#")[0]
            if path:
                self.assertTrue((ROOT / "docs" / path).is_file(), path)

    def test_only_reviewed_lootr_sources_are_accepted(self):
        original = TOOL["read"]("pack/workshop-outlands.json")
        upgrade = TOOL["read"]("pack/workshop-lootr.json")
        self.assertRegex(upgrade["commit"], r"^[0-9a-f]{40}$")
        proof = TOOL["read"]("tests/workshop-lootr.json")
        self.assertEqual(proof["upgrade"], upgrade)
        self.assertEqual(proof["base_sha256"], sha256((ROOT / "pack/workshop-outlands.json").read_bytes()).hexdigest())
        for side, score, done in (("west", 100, 14), ("east", 4, 6)):
            self.assertEqual(proof["guests"][side]["claims_verified_after_restart"], score)
            self.assertEqual(len(proof["guests"][side]["completed"]), done)
        self.assertEqual(original["native"]["lootr"], upgrade["original"])
        self.assertNotEqual(upgrade["original"], upgrade["source"])
        updated = deepcopy(original)
        updated["native"]["lootr"] = upgrade["source"]
        TOOL["verify_lock"](original)
        TOOL["verify_lock"](updated)
        for key in ("lootr", "jei_hzn"):
            changed = deepcopy(updated)
            changed["native"][key] = "0" * 64
            with self.assertRaisesRegex(ValueError, key):
                TOOL["verify_lock"](changed)

    def test_controls_require_the_reviewed_patch_base(self):
        ae2 = TOOL["read"]("pack/workshop-terminal.json")["ae2"]
        self.assertEqual(TOOL["controls_pin"](ae2)["patch_base"], ae2["sha256"])
        with self.assertRaisesRegex(ValueError, "controls"):
            TOOL["controls_pin"](ae2 | {"sha256": "0" * 64})

    def test_terminal_fixes_require_matched_game_and_both_archives(self):
        read = TOOL["read"]
        current, latest = terminal_records()
        pair = read("pack/workshop-terminal.json")
        TOOL["verify_lock"](current)
        TOOL["verify_lock"](latest)
        controls = deepcopy(latest)
        pin = TOOL["controls_pin"](pair["ae2"])
        for side in TOOL["SIDES"]:
            controls[side]["ae2_horizon"] = pin["sha256"]
        TOOL["verify_lock"](controls)
        for side in TOOL["SIDES"]:
            with self.subTest(side=side), self.assertRaises(ValueError):
                TOOL["verify_lock"](controls | {side: latest[side]})
        for mode in ("previous_ae2", "prior_archive"):
            with self.assertRaises(ValueError):
                TOOL["verify_lock"](controls, **{mode: True})
        with_model = deepcopy(latest)
        with_model["resources"]["infinity-layers.zip"] = read("pack/workshop-cinnamon.json")["resource_sha256"]
        TOOL["verify_lock"](with_model)
        prior = deepcopy(latest)
        for side in TOOL["SIDES"]:
            prior[side]["ae2_horizon"] = pair["ae2"]["prior_archive"]
        TOOL["verify_lock"](prior, prior_archive=True)
        with self.assertRaisesRegex(ValueError, "repair-workshop"):
            TOOL["verify_lock"](prior)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            TOOL["verify_lock"](prior, previous_ae2=True, prior_archive=True)
        for wrong in (latest, current, prior | {"client": latest["client"]}, prior | {"server": latest["server"]}):
            with self.assertRaises(ValueError):
                TOOL["verify_lock"](wrong, prior_archive=True)
        earlier = deepcopy(latest)
        for side in TOOL["SIDES"]:
            earlier[side]["ae2_horizon"] = pair["ae2"]["earlier_archive"]
        TOOL["verify_lock"](earlier, prior_archive=True)
        with self.assertRaisesRegex(ValueError, "repair-workshop"):
            TOOL["verify_lock"](earlier)
        for mixed in (earlier | {"client": prior["client"]}, earlier | {"server": prior["server"]}):
            for repair in (False, True):
                with self.assertRaises(ValueError):
                    TOOL["verify_lock"](mixed, prior_archive=repair)
        previous = deepcopy(latest)
        previous["native"]["jei_hzn"] = pair["jei"]["previous_source"]
        for side in TOOL["SIDES"]:
            previous[side]["ae2_horizon"] = pair["ae2"]["previous_sha256"]
        TOOL["verify_lock"](previous, previous_ae2=True)
        with self.assertRaises(ValueError):
            TOOL["verify_lock"](previous)
        for wrong in (current, latest, previous | {"server": latest["server"]}):
            with self.assertRaises(ValueError):
                TOOL["verify_lock"](wrong, previous_ae2=True)
        for side, key in (("client", "ae2_horizon"), ("server", "ae2_horizon"), ("native", "jei_hzn")):
            mixed = deepcopy(latest)
            mixed[side][key] = current[side][key]
            with self.subTest(side=side), self.assertRaises(ValueError):
                TOOL["verify_lock"](mixed)
        latest["native"]["dimstorage"] = read("pack/workshop-dimstorage.json")["menus"]
        with self.assertRaisesRegex(ValueError, "terminal build"):
            TOOL["verify_lock"](latest)

    def test_mining_trial_requires_all_three_reviewed_archives_on_both_sides(self):
        read = TOOL["read"]
        _, stock = terminal_records()
        pins = read("pack/workshop-mining.json")
        self.assertEqual(set(pins), {"ae2_horizon", "gearbox_veinminer", "autopickup"})
        for side in TOOL["SIDES"]:
            stock[side][CORE["KEY"]] = CORE["SHA256"]
        TOOL["verify_lock"](stock)

        terminal = read("pack/workshop-terminal.json")
        controls = deepcopy(stock)
        for side in TOOL["SIDES"]:
            controls[side]["ae2_horizon"] = TOOL["controls_pin"](terminal["ae2"])["sha256"]
        TOOL["verify_lock"](controls)

        locations = tuple(product(TOOL["SIDES"], pins))
        trial = deepcopy(stock)
        for side, ident in locations:
            trial[side][ident] = pins[ident]["sha256"]
        TOOL["verify_lock"](trial)
        legacy = deepcopy(trial)
        for side in TOOL["SIDES"]:
            legacy[side]["autopickup"] = pins["autopickup"]["legacy"]["sha256"]
        TOOL["verify_lock"](legacy)
        for side in TOOL["SIDES"]:
            mismatched = deepcopy(legacy)
            mismatched[side]["autopickup"] = trial[side]["autopickup"]
            with self.subTest(side=side), self.assertRaisesRegex(ValueError, "Unexpected mining trial pair"):
                TOOL["verify_lock"](mismatched)
        for mask in product((False, True), repeat=len(locations)):
            if not any(mask) or all(mask):
                continue
            selected = tuple(where for where, enabled in zip(locations, mask, strict=True) if enabled)
            mixed = deepcopy(stock)
            for side, ident in selected:
                mixed[side][ident] = pins[ident]["sha256"]
            with self.subTest(trial_packages=selected), self.assertRaises(ValueError):
                TOOL["verify_lock"](mixed)
        for ident in pins:
            unknown = deepcopy(trial)
            for side in TOOL["SIDES"]:
                unknown[side][ident] = "0" * 64
            with self.subTest(unknown=ident), self.assertRaises(ValueError):
                TOOL["verify_lock"](unknown)

        mixed_controls = deepcopy(trial)
        for side in TOOL["SIDES"]:
            mixed_controls[side]["ae2_horizon"] = controls[side]["ae2_horizon"]
        with self.assertRaises(ValueError):
            TOOL["verify_lock"](mixed_controls)

        old_core = deepcopy(trial)
        previous_terminal = deepcopy(trial)
        previous_terminal["native"]["jei_hzn"] = terminal["jei"]["previous_source"]
        for side in TOOL["SIDES"]:
            old_core[side][CORE["KEY"]] = CORE["ORIGINAL"]
        for record, options in ((old_core, {}), (previous_terminal, {}),
                                (previous_terminal, {"previous_ae2": True}), (trial, {"prior_archive": True})):
            with self.assertRaises(ValueError):
                TOOL["verify_lock"](record, **options)

    def test_patching_terminal_preserves_archive_cache(self):
        cache = self.root / "cached.hmod"
        cache.write_bytes(b"original")
        paths = [self.root / side / "horizon-mods/ae2.hmod" for side in TOOL["SIDES"]]
        for path in paths:
            path.hardlink_to(cache)
        pin = {"ae2": {"file": "ae2.hmod", "original_file": "ae2.hmod",
                       "original": sha256(cache.read_bytes()).hexdigest()}}
        with patch.dict(SCOPE, read=lambda _: pin,
                        tool=lambda _: {"ae2_payload": lambda data, _: data + b" modified"}):
            TOOL["patch_terminal"](self.root)
        self.assertEqual(cache.read_bytes(), b"original")
        self.assertTrue(paths[0].samefile(paths[1]))
        self.assertEqual(paths[0].read_bytes(), b"original modified")

    def test_core_stage_refuses_mixed_archives_and_accepts_already_patched_pair(self):
        stock = (ROOT / "dist" / CORE["FILE"]).read_bytes()
        patched = CORE["payload"](stock)
        client, server = TOOL["core_paths"](self.root, self.root / "client", CORE)
        client.write_bytes(patched)
        server.write_bytes(stock)
        with self.assertRaisesRegex(ValueError, "Infinity Core archives differ"):
            TOOL["patch_core"](self.root)
        self.assertEqual(client.read_bytes(), patched)
        self.assertEqual(server.read_bytes(), stock)
        server.write_bytes(patched)
        before = TOOL["snapshot"](self.root)
        TOOL["patch_core"](self.root)
        self.assertEqual(TOOL["snapshot"](self.root), before)

    def test_core_lock_accepts_only_matching_reviewed_pairs(self):
        record = TOOL["read"]("pack/workshop-outlands.json")
        TOOL["verify_lock"](record)
        for side in TOOL["SIDES"]:
            record[side][CORE["KEY"]] = CORE["SHA256"]
        TOOL["verify_lock"](record)
        for client, server in ((CORE["ORIGINAL"], CORE["SHA256"]),
                               (CORE["SHA256"], CORE["ORIGINAL"]),
                               ("unknown", "unknown")):
            record["client"][CORE["KEY"]] = client
            record["server"][CORE["KEY"]] = server
            with self.assertRaisesRegex(ValueError, "matching reviewed Infinity Core pins"):
                TOOL["verify_lock"](record)

    def test_compact_lock_accepts_only_matching_reviewed_pairs(self):
        baseline = TOOL["read"]("pack/workshop-outlands.json")
        stock = TOOL["read"]("pack/compression.json")["inputs"]["compact_blocks"]
        upgraded = TOOL["COMPACT_FILES"]["compact_blocks-0.1.1.hmod"]
        self.assertEqual(baseline["client"]["compact_blocks"], stock["sha256"])
        self.assertEqual(baseline["server"]["compact_blocks"], stock["sha256"])
        for client, server in ((stock["sha256"], stock["sha256"]), (upgraded, upgraded)):
            record = deepcopy(baseline)
            record["client"]["compact_blocks"] = client
            record["server"]["compact_blocks"] = server
            TOOL["verify_lock"](record)
        for client, server in ((stock["sha256"], upgraded), (upgraded, stock["sha256"]),
                               ("unreviewed", "unreviewed")):
            with self.subTest(client=client, server=server):
                record = deepcopy(baseline)
                record["client"]["compact_blocks"] = client
                record["server"]["compact_blocks"] = server
                with self.assertRaisesRegex(ValueError, "matching reviewed Compact Blocks pins"):
                    TOOL["verify_lock"](record)
        self.assertEqual(TOOL["read"]("pack/workshop-outlands.json"), baseline)

    def test_patching_wear_preserves_original_hardlink_and_server(self):
        cache = self.root / "stock-durabilityviewer.hmod"
        cache.write_bytes(b"stock wear")
        patched = b"patched wear"
        client = self.root / "client/horizon-mods/durabilityviewer.hmod"
        client.hardlink_to(cache)
        pin = {"id": "durabilityviewer", "file": client.name, "sha256": sha256(patched).hexdigest(),
               "source": {"file": client.name, "sha256": sha256(cache.read_bytes()).hexdigest()}}
        with patch.dict(SCOPE, read=lambda _: pin, tool=lambda _: {"payload": lambda _: patched}):
            TOOL["patch_wear"](self.root)
        self.assertEqual(client.read_bytes(), patched)
        self.assertEqual(cache.read_bytes(), b"stock wear")
        self.assertFalse((self.root / "server/horizon-mods" / client.name).exists())

    def test_wear_pin_is_client_only_and_rejects_unknown_packages(self):
        pins = TOOL["read"]("pack/workshop-outlands.json")
        wear = TOOL["read"]("pack/tool-wear.json")
        key = wear["id"]
        TOOL["verify_lock"](pins)
        pins["client"][key] = wear["sha256"]
        TOOL["verify_lock"](pins)
        wrong = deepcopy(pins)
        wrong["server"][key] = wear["sha256"]
        with self.assertRaisesRegex(ValueError, "server.*durabilityviewer"):
            TOOL["verify_lock"](wrong)
        pins["client"][key] = "0" * 64
        with self.assertRaisesRegex(ValueError, "client.*durabilityviewer"):
            TOOL["verify_lock"](pins)

    def test_silver_patch_preserves_original_world_pack_links(self):
        stock = self.root / "stock-silver.zip"
        stock.write_bytes(b"original silver")
        patched = b"patched silver"
        pin = {"file": "zz_infinity_regions_recipes.zip", "original": sha256(stock.read_bytes()).hexdigest(),
               "sha256": sha256(patched).hexdigest()}
        paths = TOOL["silver_paths"](self.root, self.root / "client", pin)
        for path in paths:
            path.hardlink_to(stock)
        with patch.dict(SCOPE, read=lambda _: pin, tool=lambda _: {"payload": lambda _: patched}):
            self.assertEqual(TOOL["patch_silver"](self.root), {pin["file"]: pin["sha256"]})
        self.assertEqual(stock.read_bytes(), b"original silver")
        self.assertTrue(paths[0].samefile(paths[1]))
        self.assertEqual(paths[0].read_bytes(), patched)

    def test_silver_lock_accepts_only_reviewed_revisions(self):
        record = TOOL["read"]("pack/workshop-outlands.json")
        pin = TOOL["read"]("pack/workshop-silver.json")
        TOOL["verify_lock"](record)
        for revision in ("silver_only", "silver_anchors", "sha256"):
            record["world"][pin["file"]] = pin[revision]
            TOOL["verify_lock"](record)
        record["world"][pin["file"]] = "0" * 64
        with self.assertRaisesRegex(ValueError, "world.*zz_infinity_regions_recipes"):
            TOOL["verify_lock"](record)

    def test_check_rejects_mixed_silver_revisions(self):
        paths = TOOL["silver_paths"](self.root, self.root / "client", {"file": "zz_infinity_regions_recipes.zip"})
        paths[0].write_bytes(b"old silver")
        paths[1].write_bytes(b"new silver")
        with patch.dict(SCOPE, inventory=lambda *_, **__: {}, native_check=lambda *_, **__: {}):
            with self.assertRaisesRegex(ValueError, "world packs differ across sides"):
                TOOL["check"](self.root)

    def test_client_atlases_require_the_entire_reviewed_combination(self):
        stock = TOOL["read"]("pack/workshop-outlands.json")
        change = TOOL["read"]("pack/workshop-layers.json")
        active = deepcopy(stock)
        active["native"]["lootr"] = TOOL["read"]("pack/workshop-lootr.json")["source"]
        active["native"].update(change["native"])
        active["resources"]["infinity-layers.zip"] = change["resource_sha256"]
        for side in TOOL["SIDES"]:
            active[side]["vaststar"] = change["vaststar_sha256"]
        TOOL["verify_lock"](active)
        proof = TOOL["read"]("tests/workshop-startup.json")
        self.assertEqual(set(proof["input_sha256"]), {"workshop-outlands", "workshop-lootr", "workshop-layers"})
        for name, expected in proof["input_sha256"].items():
            self.assertEqual(sha256((ROOT / "pack" / f"{name}.json").read_bytes()).hexdigest(), expected)
        self.assertCountEqual(proof["client_resources"], active["resources"])
        self.assertEqual([boot["errors"] for boot in proof["dedicated"]], [0, 0])
        self.assertTrue((ROOT / proof["client"]["sample"]).is_file())
        current = deepcopy(active)
        crystal = TOOL["read"]("pack/workshop-crystalite.json")
        current["resources"]["infinity-layers.zip"] = crystal["resource_sha256"]
        TOOL["verify_lock"](current)
        cinnamon = TOOL["read"]("pack/workshop-cinnamon.json")
        current["resources"]["infinity-layers.zip"] = cinnamon["resource_sha256"]
        TOOL["verify_lock"](current)
        current["resources"]["infinity-layers.zip"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "infinity-layers.zip"):
            TOOL["verify_lock"](current)
        for target in ["lootr", *change["native"]]:
            reverted = deepcopy(active)
            reverted["native"][target] = stock["native"][target]
            with self.assertRaisesRegex(ValueError, target):
                TOOL["verify_lock"](reverted)
        for side in TOOL["SIDES"]:
            reverted = deepcopy(active)
            reverted[side]["vaststar"] = stock[side]["vaststar"]
            with self.assertRaisesRegex(ValueError, "vaststar"):
                TOOL["verify_lock"](reverted)
        del active["resources"]["infinity-layers.zip"]
        with self.assertRaises(ValueError):
            TOOL["verify_lock"](active)

    def test_xnet_filter_preserves_original_receipt_and_rejects_other_models(self):
        record = TOOL["read"]("pack/workshop-outlands.json")
        pin = TOOL["read"]("pack/workshop-xnet-models.json")
        name = pin["file"]
        self.assertEqual(record["resources"][name], pin["original"])
        TOOL["verify_lock"](record)
        for edition in ("sha256", "tested_deflate"):
            record["resources"][name] = pin[edition]
            TOOL["verify_lock"](record)
        record["resources"][name] = "unexpected"
        with self.assertRaisesRegex(ValueError, "infinity-xnet"):
            TOOL["verify_lock"](record)

    def test_lock_requires_shared_autopickup_native_jei_and_reviewed_counts(self):
        pins = TOOL["read"]("pack/workshop-outlands.json")
        self.assertEqual({name: len(pins[name]) for name in ("client", "server", "native", "world")},
                         {"client": 86, "server": 71, "native": 33, "world": 13})
        self.assertEqual(pins["client"]["autopickup"], pins["server"]["autopickup"])
        self.assertIn("jei_hzn", pins["native"])
        self.assertNotIn("jei_horizon", pins["client"] | pins["server"])
        TOOL["verify_lock"](pins)
        for group, key in (("client", "autopickup"), ("server", "autopickup"), ("native", "jei_hzn")):
            with self.subTest(group=group):
                changed = deepcopy(pins)
                changed[group][key] = "different-payload"
                with self.assertRaisesRegex(ValueError, f"Unexpected {group} inputs"):
                    TOOL["verify_lock"](changed)
        changed = deepcopy(pins)
        changed["client"]["jei_horizon"] = "unreviewed viewer"
        with self.assertRaisesRegex(ValueError, "jei_horizon"):
            TOOL["verify_lock"](changed)

    def prepare_archive_inventory(self):
        for index in range(33):
            key = "jei_hzn" if index == 0 else f"native_{index}"
            folder = self.root / "native-source" / key
            folder.mkdir(parents=True)
            (folder / "horizon-mod.toml").write_text(f'id = "{key}"\nversion = "1"\n')
        for side, count in (("server", 71), ("client", 86)):
            home = self.root / side
            mods = home / "horizon-mods"
            (mods / "original.hmod").unlink()
            keys = ["autopickup", *(f"mod_{i:02d}" for i in range(count - 1))]
            for key in keys:
                hmod(mods / f"{key}.hmod", key)
            (home / "horizon-mods.txt").write_text("".join(f"mod.{key}:true\n" for key in keys))
        packs = self.root / "client/resourcepacks"
        packs.mkdir()
        for name in ("elevator-chunkmap.zip", "infinity-xnet.zip"):
            (packs / name).write_bytes(b"fixture")
        return packs

    def test_archive_inventory_rejects_mixed_and_renamed_compact_archives(self):
        self.prepare_archive_inventory()
        stock, updated = (self.root / f"compact_blocks-{version}.hmod" for version in ("0.1.0", "0.1.1"))
        hmod(stock, "compact_blocks", "0.1.0")
        hmod(updated, "compact_blocks", "0.1.1")
        reviewed = {p.name: sha256(p.read_bytes()).hexdigest() for p in (stock, updated)}
        for side in TOOL["SIDES"]:
            home = self.root / side
            (home / "horizon-mods/mod_00.hmod").unlink()
            flags = home / "horizon-mods.txt"
            flags.write_text(flags.read_text().replace("mod.mod_00:true", "mod.compact_blocks:true"))
            (home / "horizon-mods" / updated.name).hardlink_to(updated)

        with patch.dict(SCOPE, COMPACT_FILES=reviewed):
            inventory = TOOL["inventory"](self.root, self.root)
            for side in TOOL["SIDES"]:
                self.assertEqual(inventory[side]["compact_blocks"], reviewed[updated.name])
            server_mods = self.root / "server/horizon-mods"
            (server_mods / updated.name).unlink()
            (server_mods / stock.name).hardlink_to(stock)
            with self.assertRaisesRegex(ValueError, "Shared packages differ across sides"):
                TOOL["inventory"](self.root, self.root)
            (server_mods / stock.name).rename(server_mods / updated.name)
            with self.assertRaisesRegex(ValueError, "Unexpected server Compact Blocks filename or archive hash"):
                TOOL["inventory"](self.root, self.root)

    def test_jvm_free_archive_inventory_refuses_wasm_jei_and_wrong_count(self):
        packs = self.prepare_archive_inventory()
        result = TOOL["inventory"](self.root, self.root)
        self.assertEqual(result["client"]["autopickup"], result["server"]["autopickup"])
        client = self.root / "client"
        (packs / "infinity-layers.zip").write_bytes(b"layers")
        options = client / "options.txt"
        for doc in [[], ["file/infinity-layers.zip"], ["file/" + p.name for p in packs.iterdir()] * 2]:
            options.write_text("resourcePacks:" + json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Enable all three"):
                TOOL["inventory"](self.root, self.root)
        options.write_text("resourcePacks:" + json.dumps(["file/" + p.name for p in packs.iterdir()]))
        self.assertEqual(len(TOOL["inventory"](self.root, self.root)["resources"]), 3)
        archive = client / "horizon-mods/mod_84.hmod"
        archive.unlink()
        with self.assertRaisesRegex(ValueError, "Unexpected client archive count"):
            TOOL["inventory"](self.root, self.root)
        hmod(archive, "jei_horizon")
        with (client / "horizon-mods.txt").open("ab") as flags:
            flags.write(b"mod.jei_horizon:true\n")
        with self.assertRaisesRegex(ValueError, "Duplicate or disabled client mod: jei_horizon"):
            TOOL["inventory"](self.root, self.root)


if __name__ == "__main__":
    unittest.main()
