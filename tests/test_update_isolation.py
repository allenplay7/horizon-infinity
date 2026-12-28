from collections import Counter
import hashlib
import tomllib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parents[1] / "tools"
env = runpy.run_path(str(TOOLS / "check-updates.py"))
fetch = env["builder"]["registry_file"]


def pin(data):
    return {"url":"https://github.com/horizon-rust/horizon-mods/releases/download/sample/mod.hmod",
            "version":"1.0.0","sha256":hashlib.sha256(data).hexdigest(),"size":len(data)}


class IsolationTests(unittest.TestCase):
    def test_ae2_definitions_preserve_values_and_ignore_formatting(self):
        check = env["compare_ae2_progression"]
        paths = env["ae2_progression_paths"]()
        self.assertEqual(len(paths), 45)
        self.assertEqual(Counter(path.split("/")[2] for path in paths),
                         {"recipe": 33, "horizon": 7, "loot_table": 4, "tags": 1})
        for suffix in (
            "recipe/network/blocks/energy_vibration_chamber",
            "recipe/network/blocks/storage_drive",
            "tags/item/all_certus_quartz",
            "loot_table/blocks/mysterious_cube",
            "recipe/network/blocks/pattern_providers_interface",
            "recipe/network/cells/item_storage_cell_4k",
            "recipe/network/cells/item_storage_cell_16k",
            "recipe/network/cells/item_storage_components_cell_4k_part",
            "recipe/network/cells/item_storage_components_cell_16k_part",
            "recipe/network/crafting/1k_cpu_crafting_storage",
            "recipe/network/crafting/4k_cpu_crafting_storage",
            "recipe/network/crafting/cpu_crafting_unit",
            "recipe/network/crafting/molecular_assembler",
            "recipe/network/crafting/patterns_blank",
            "recipe/network/parts/terminals_crafting",
            "recipe/network/parts/terminals_pattern_encoding",
            "horizon/item/calculation_processor",
            "horizon/item/calculation_processor_press",
            "horizon/item/printed_calculation_processor",
            "horizon/item/printed_silicon",
            "horizon/item/silicon",
            "horizon/item/silicon_press",
            "horizon/item/crafting_pattern",
        ):
            self.assertIn("data/ae2/" + suffix + ".json", paths)

        def write(path, value, *, target=paths[0]):
            with ZipFile(path, "w") as archive:
                for name in paths:
                    if name != target:
                        archive.writestr(name, "{}")
                    elif value is not None:
                        archive.writestr(name, value)

        with tempfile.TemporaryDirectory() as temp:
            baseline, candidate = (Path(temp) / name for name in ("baseline.hmod", "candidate.hmod"))
            write(baseline, '{"a":1,"b":2}')
            write(candidate, '{ "b": 2, "a": 1 }')
            self.assertEqual(check(baseline, candidate), len(paths))
            for value in (None, "invalid", '{"a":1,"b":2,"b":2}', '{"a":true,"b":2}', '{"a":1,"b":1}'):
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, "AE2"):
                    write(candidate, value)
                    check(baseline, candidate)
            recipe = "data/ae2/recipe/network/cells/item_storage_components_cell_16k_part.json"
            original = ('{"type":"minecraft:crafting_shaped","pattern":["aba","cdc","aca"],'
                        '"key":{"a":"minecraft:glowstone_dust","b":"ae2:calculation_processor",'
                        '"c":"ae2:cell_component_4k","d":"ae2:quartz_glass"},'
                        '"result":{"id":"ae2:cell_component_16k"}}')
            write(baseline, original, target=recipe)
            write(candidate, original.replace("ae2:calculation_processor", "ae2:logic_processor"), target=recipe)
            with self.assertRaisesRegex(ValueError, "AE2 progression changed") as raised:
                check(baseline, candidate)
            self.assertIn(recipe, str(raised.exception))

    def test_ae2_candidate_must_pass_progression_check_before_build(self):
        review = env["review"]
        key = "ae2_horizon"
        archive = pin(b"new")
        manifest = {"id": key, "version": archive["version"], "dependencies": {}, "incompatible": {}}
        archive["game"] = env["audit"]["TARGET"]["game"]
        compare = Mock(side_effect=ValueError("AE2 progression changed"))
        with tempfile.TemporaryDirectory() as temp, patch.dict(review.__globals__, {
            "compare_ae2_progression": compare, "build_review": Mock(side_effect=AssertionError),
        }), patch.dict(env["builder"], registry_file=Mock(side_effect=["new", "old"])), patch.dict(
            env["audit"], inspect=lambda *_: (manifest, [], None, None)
        ):
            with self.assertRaisesRegex(ValueError, "progression changed"):
                review(key, archive, {key: pin(b"old")}, {}, Path(temp))
        compare.assert_called_once_with("old", "new")

    def test_same_filename_preserves_linked_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            original = cache / "mod.hmod"
            original.write_bytes(b"old")
            linked = cache / "installed.hmod"
            linked.hardlink_to(original)
            def download(args, **kwargs):
                Path(args[-1]).write_bytes(b"new")
            with patch("subprocess.run", side_effect=download):
                fetch("mod", pin(b"new"), cache)
            self.assertEqual(original.read_bytes(), b"new")
            self.assertEqual(linked.read_bytes(), b"old")

    def test_reject_changed_download_before_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            original = cache / "mod.hmod"
            original.write_bytes(b"old")
            with patch("subprocess.run", side_effect=lambda args, **kw: Path(args[-1]).write_bytes(b"bad")):
                with self.assertRaises(ValueError):
                    fetch("mod", pin(b"new"), cache)
            self.assertEqual(original.read_bytes(), b"old")

    def test_deduplicates_profiles_and_reports_availability(self):
        old, new = pin(b"a"), pin(b"b")
        ports = {"mod":{"versions":[new,old]}}
        evaluate = env["evaluate"]
        with patch.dict(evaluate.__globals__, {"review":lambda *args:"passed"}):
            report = evaluate(ports, {"mod":old}, {"mod":old,"lost":old})
        self.assertEqual(report["mod"]["profile"], "registry")
        self.assertEqual(report["lost"]["status"], "Unavailable")
        self.assertEqual(report["mod"]["status"], "Requires gameplay review")
        self.assertNotIn("pin_warning", report["mod"])

    def test_every_listed_hash_and_workshop_archive_reaches_candidate_review(self):
        registry, trial, extras = env["tracked_pins"]()
        records = [*registry.values(), *trial.values(), *extras]
        manifest = tomllib.loads((TOOLS.parent / "registry/horizon-modpack.toml").read_text("utf8"))
        self.assertCountEqual(
            [(row["id"], row["version"], row["sha256"]) for row in records if "listed" in row["profiles"]],
            [(row["id"], row["version"], row["sha256"]) for row in manifest["mods"]],
        )
        for edition in ("outlands", "workshop", "foundry-jei", "client-extras"):
            packages = env["load"](f"pack/{edition}.json")["packages"]
            self.assertCountEqual(
                [(row["id"], row["sha256"]) for row in records if edition in row["profiles"]],
                [(key, row["sha256"]) for key, row in packages.items()],
            )
        by_id = {row["id"]: row for row in records}
        for key, pin in env["load"]("pack/compression.json")["inputs"].items():
            self.assertEqual(by_id[key]["sha256"], pin["sha256"])
        for key in ("compact_blocks", "regions_unexplored", "vaststar"):
            self.assertIn("workshop-outlands", by_id[key]["profiles"])
        self.assertNotIn("workshop-outlands", by_id["infinity_nexus_miner"]["profiles"])
        self.assertFalse(any(row["profiles"] == ["content"] and row["status"] != "feasible" for row in records))

    def test_reports_all_distinct_pins_without_rebuilding_trials_as_base(self):
        old, other, latest = pin(b"old"), pin(b"other"), pin(b"new")
        extra = {**pin(b"extra"), "id": "mod", "profiles": ["listed"]}
        del extra["url"]
        ports = {"mod": {"versions": [latest, old, other]}}
        evaluate = env["evaluate"]
        calls = []

        def review(key, release, registry, trial, scratch):
            calls.append((key in registry, scratch))
            return "checked"

        with patch.dict(evaluate.__globals__, {"review": review}):
            result = evaluate(ports, {"mod": old}, {"mod": other}, [extra])["mod"]
        self.assertEqual([rebuild for rebuild, _ in calls], [True, False, False])
        self.assertTrue(all(not scratch.exists() for _, scratch in calls))
        self.assertEqual(len(result["alternates"]), 2)
        self.assertEqual(result["alternates"][1]["profiles"], ["listed"])
        self.assertIn("pin_warning", result["alternates"][1])

    def test_newer_profile_can_be_current_while_older_one_needs_review(self):
        old, latest = pin(b"old"), pin(b"new")
        ports = {"mod": {"versions": [latest, old]}}
        evaluate = env["evaluate"]
        with patch.dict(evaluate.__globals__, {"review": lambda *args: "passed"}):
            result = evaluate(ports, {"mod": latest}, {"mod": old})
        self.assertEqual(result["mod"]["profile"], "trial")
        self.assertNotIn("alternates", result["mod"])

    def test_profile_editions_use_exact_runtime_roles_and_patched_outlands_versions(self):
        profiles = env["staged_profiles"]()
        checker = runpy.run_path(str(TOOLS / "check-outlands.py"))
        full = profiles["Full Outlands"]
        local = {"infinity_local_world_registrations", "infinity_core", "infinity_expedition",
                 "infinity_expedition_core", "compact_blocks"}
        self.assertEqual(full["server"].keys(), checker["expected"](True).keys() | local)
        self.assertEqual(full["client"].keys() | full["server"].keys(),
                         checker["expected"]().keys() | checker["read"]("pack/client-extras.json")["packages"].keys() | local)
        self.assertEqual(full["server"]["jei_horizon"]["version"], "0.5.0+infinity.5")
        self.assertEqual(full["server"]["refined_storage_horizon"]["version"], "2.1.9+infinity.3")
        self.assertIn("fps_overlay", full["client"])
        self.assertNotIn("fps_overlay", full["server"])
        self.assertIn("librarian_filter", full["server"])
        self.assertNotIn("librarian_filter", full["client"])
        listed = tomllib.loads((TOOLS.parent / "registry/horizon-modpack.toml").read_text("utf8"))["mods"]
        sides = env["load"]("registry/sides.json")
        rc4 = profiles["Outlands RC4"]
        self.assertEqual((len(rc4["client"] | rc4["server"]), len(rc4["server"])), (49, 36))
        self.assertNotIn("Outlands RC2", profiles)
        for role, pins in rc4.items():
            self.assertDictEqual(pins, {p["id"]: p | {"side": sides[p["id"]]} for p in listed
                                        if sides[p["id"]] in (role, "both")})

    def test_trial_rejects_dependency_available_only_on_another_role(self):
        evaluate = env["evaluate"]
        _, trial, _ = env["tracked_pins"]()
        key = "librarian_filter"
        candidates = {key: trial[key], "fps_overlay": trial["fps_overlay"]}
        release = pin(b"next librarian filter") | {"game": env["audit"]["TARGET"]["game"]}
        manifest = {"id": key, "version": release["version"], "side": "server", "incompatible": {}}
        ports = {key: {"versions": [release]}}
        trials = [(dict(fps_overlay="*"), "Static checks failed", "Full Outlands server: missing fps_overlay"),
                  ({"fps_overlay": {"version": "*", "optional": True}}, "Requires gameplay review", "Full Outlands server"),
                  ({"infinity_core": "=0.1.0"}, "Static checks failed", "Outlands RC4 server: missing infinity_core")]
        for dependencies, status, text in trials:
            with self.subTest(dependencies=dependencies), patch.dict(env["builder"], registry_file=Mock()), patch.dict(
                env["audit"], inspect=lambda *_: (manifest | {"dependencies": dependencies}, [], None, None),
            ):
                row = evaluate(ports, {}, candidates)[key]
                self.assertEqual(row["status"], status)
                self.assertIn(text, row["result"])
                self.assertNotIn("Full Outlands client", row["result"])

    def test_each_role_and_edition_uses_its_own_exact_provider_pin(self):
        evaluate = env["evaluate"]
        current = pin(b"current shared") | {"side": "both"}
        alternate = pin(b"current workshop") | {"side": "both"}
        next_ = pin(b"next shared") | {"game": env["audit"]["TARGET"]["game"]}
        provider_v1 = pin(b"provider")
        provider_v2 = pin(b"other provider") | {"version": "2.0.0"}
        profiles = {
            "Full Outlands": {"client": {"mod": current, "provider": provider_v1},
                              "server": {"mod": current, "provider": provider_v2}},
            "Outlands RC2": {"client": {"mod": current, "provider": provider_v2}, "server": {"mod": alternate}},
        }
        manifest = {"id": "mod", "version": next_["version"], "side": "both",
                    "dependencies": {"provider": "=1.0.0"}, "incompatible": {}}
        with patch.dict(env["builder"], registry_file=Mock()), patch.dict(
            env["audit"], inspect=lambda *_: (manifest, [], None, None),
        ):
            row = evaluate({"mod": {"versions": [next_]}}, {}, {"mod": current}, profiles=profiles)["mod"]
            self.assertEqual(row["status"], "Static checks failed")
            self.assertIn("Full Outlands server: incompatible provider", row["result"])
            self.assertIn("Outlands RC2 client: incompatible provider", row["result"])
            self.assertNotIn("Full Outlands client", row["result"])
            self.assertNotIn("Outlands RC2 server", row["result"])
            row = evaluate({"mod": {"versions": [next_]}}, {}, {"mod": alternate}, profiles={})["mod"]
            self.assertIn("No exact staged role was identified", row["result"])

    def test_offline_lookup_uses_exact_hash_and_never_falls_back_to_download(self):
        current, update = b"current", b"updated"
        old, new = pin(current), pin(update)
        builder = env["builder"]
        original = builder["registry_file"]
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            candidate_cache = cache / "candidate"
            candidate_cache.mkdir()
            (cache / "mod.hmod").write_bytes(current)
            (candidate_cache / "mod.hmod").write_bytes(update)
            with env["offline_archives"]([candidate_cache]):
                read = builder["registry_file"]
                self.assertEqual(read("mod", old, cache).read_bytes(), current)
                self.assertEqual(read("mod", new, cache).read_bytes(), update)
                self.assertIs(read, builder["inspect"].__globals__["registry_file"])
                with self.assertRaises(env["OfflineArchiveMissing"]):
                    read("mod", pin(b"not cached"), cache)
            self.assertIs(builder["registry_file"], original)
            self.assertIs(builder["inspect"].__globals__["registry_file"], original)

    def test_groups_only_connected_changes_including_indirect_dependencies(self):
        deps = {
            "addon": {"dependencies": {"machine": "^1"}},
            "machine": {"dependencies": {"core": "^1"}},
            "core": {"dependencies": {"addon": "^1"}},
            "viewer": {"dependencies": {"unchanged": "^2"}},
        }
        changed = {"addon", "machine", "core", "viewer"}
        self.assertEqual(list(env["related_groups"](changed, deps)), [["addon", "core", "machine"]])

    def test_linked_changes_retry_as_a_batch_without_hiding_individual_failures(self):
        old = {k: pin((k + "1").encode()) for k in ("core", "miner")}
        new = {k: pin((k + "2").encode()) for k in old}
        ports = {k: {"versions": [new[k], old[k]]} for k in old}
        evaluate = env["evaluate"]
        scratch_paths = []

        def build(pins, changed, scratch):
            scratch_paths.append(scratch)
            if len(changed) == 1:
                raise ValueError("linked against a different build")
            self.assertEqual(pins, new)
            return "verified together"

        with patch.dict(evaluate.__globals__, {
            "load": lambda *_: {"miner": {"dependencies": {"core": "^1"}}},
            "check_manifest": lambda *_: None,
            "build_review": build,
        }):
            results = evaluate(ports, old, {})
        self.assertEqual(len(scratch_paths), 3)
        self.assertEqual(len(set(scratch_paths)), 1)
        self.assertFalse(scratch_paths[0].exists())
        for row in results.values():
            self.assertEqual(row["status"], "Static checks failed")
            self.assertEqual(row["together"]["packages"], ["core", "miner"])
            self.assertEqual(row["together"]["status"], "Requires gameplay review")
            self.assertEqual(row["together"]["result"], "verified together")

    def test_a_batch_cannot_supply_a_dependency_from_another_edition_or_side(self):
        old = {k: pin(k.encode()) | {"side": "both"} for k in ("consumer", "library")}
        new = {k: pin((k + "2").encode()) | {"version": "2.0.0"} for k in old}
        package = {"side": "both", "dependencies": {"library": "=2.0.0"}, "incompatible": {}}
        check = env["check_roles"]
        self.assertEqual(check(package, "consumer", [("example client", old)], new, old), ["example client"])
        for pins, error in [({"consumer": old["consumer"]}, "missing"),
                            (old | {"library": old["library"] | {"sha256": "another build",
                                                                  "version": "1.0.0"}}, "incompatible")]:
            with self.assertRaisesRegex(ValueError, f"example server: {error} library"):
                check(package, "consumer", [("example server", pins)], new, old)

    def test_batch_builder_reads_changed_archives_only_from_scratch(self):
        build = env["builder"]["build"]
        ids = ("core", "miner", "other")
        pins = {key: {**pin(key.encode()), "url": f"https://example.invalid/{key}.hmod"} for key in ids}
        registry = {key: {"kind": "mod", "versions": [pins[key]]} for key in ids}
        reads = {}

        def inspect(item, cache):
            key, record = item
            reads[key] = cache
            return key, {"version": record["version"]}, [], {}

        with tempfile.TemporaryDirectory() as temp, patch.dict(build.__globals__, {
            "ROOT": Path(temp), "read": lambda *_: registry, "inspect": inspect,
        }):
            scratch = Path(temp) / "review"
            build(pins, candidate=({"core", "miner"}, scratch))
            self.assertEqual(reads, {"core": scratch, "miner": scratch, "other": None})
            self.assertEqual(list(Path(temp).iterdir()), [scratch])
            self.assertEqual(len(list(scratch.glob("*.hpack"))), 1)

    def test_rejected_miner_pair_does_not_blacklist_a_new_build(self):
        run = env["load"]("tests/miner-update.json")
        pins = run["packages"]
        apply = env["apply_gameplay_evidence"]
        result = {}
        apply(result, pins)
        self.assertEqual(result["status"], "Gameplay checks failed")
        self.assertEqual(result["evidence"], "tests/miner-update.json")
        for key in pins:
            for field in ("version", "sha256"):
                candidates = pins | {key: pins[key] | {field: "new"}}
                result = {}
                apply(result, candidates)
                self.assertEqual(result, {})
            result = {}
            apply(result, {k: v for k, v in pins.items() if k != key})
            self.assertEqual(result, {})

    def test_compression_review_checks_both_overlay_hashes_with_isolated_input(self):
        lock = env["load"]("pack/compression.json")
        key = "compact_blocks"
        release = env["load"]("database/horizon-ports.json")[key]["versions"][0]
        checked = []

        def assemble(left, right, package, *, with_valor):
            checked.append(with_valor)
            return (b"workshop" if with_valor else b"outlands"), None

        def fetch(key, pin, cache):
            if key == "compact_blocks":
                self.assertEqual(cache, scratch)
                self.assertEqual(pin["sha256"], release["sha256"])
            else:
                self.assertNotEqual(cache, scratch)
                self.assertEqual(pin["sha256"], lock["inputs"][key]["sha256"])
            return cache / pin["file"]

        recipes = {
            "CATALOG": env["load"]("database/content-catalog.json")["packages"],
            "FRONTIER": {"check_registry": lambda *_: None},
            "EXPAND": {"inspect": lambda *_: None},
            "assemble": assemble,
        }
        lock["overlay"]["sha256"] = hashlib.sha256(b"outlands").hexdigest()
        check = env["check_compression"]
        load = env["load"]
        with tempfile.TemporaryDirectory() as temp, patch.object(runpy, "run_path", return_value=recipes), \
                patch.dict(env["builder"], {"registry_file": fetch}), patch.dict(check.__globals__, {
                    "load": lambda f: lock if f == "pack/compression.json" else load(f)
                }):
            scratch = Path(temp)
            with self.assertRaisesRegex(ValueError, "Compression overlay"):
                check(key, release, scratch)
        self.assertEqual(checked, [False, True])

    def test_compression_receipt_requires_the_pair_and_overlay_that_ran(self):
        check = env["compression_evidence"]
        run = env["load"]("tests/compression-update.json")
        lock = env["load"]("pack/compression.json")
        key = "compact_blocks"
        record = {}
        check(record, key, run[key])
        self.assertIn("Outlands migration passed", record["status"])
        self.assertIn("Workshop recipe test passed", record["status"])
        self.assertEqual(record["migration_evidence"], "tests/compression-migration.json")
        self.assertEqual(record["workshop_evidence"], "tests/compression-workshop.json")
        self.assertEqual(run["pairs"], 51)
        self.assertEqual(run["stonecutter_exchanges"], 102)
        self.assertEqual(run["restart"]["chest_before"], run["restart"]["chest_after"])
        self.assertEqual(run["restart"]["chest_after_withdrawal"], {})
        self.assertEqual(sum(run["restart"]["final_inventory"]["stacks"]), 729)
        record = {}
        check(record, key, run[key] | {"sha256": "changed"})
        self.assertEqual(record, {})
        for changed in [lock["inputs"]["vastcompressed"], lock["overlay"]]:
            with patch.dict(changed, {"sha256": "changed"}), patch.dict(check.__globals__, {
                "load": lambda name: run if name.startswith("tests/") else lock,
            }):
                check(record, key, run[key])
                self.assertEqual(record, {})

    def test_followup_evidence_is_independent_and_requires_the_matching_results(self):
        check = env["compression_evidence"]
        load = env["load"]
        run = load("tests/compression-update.json")

        def result(path, changed):
            record = {}
            with patch.dict(check.__globals__, {"load": lambda name: changed if name == path else load(name)}):
                check(record, "compact_blocks", run["compact_blocks"])
            return record

        workshop = "tests/compression-workshop.json"
        tested = load(workshop)
        for field in ("compact_blocks", "vastcompressed", "overlay", "unpack", "completed_tiers", "after_rejoin"):
            with self.subTest(field=field):
                report = result(workshop, tested | {field: {}})
                self.assertNotIn("workshop_evidence", report)
                self.assertIn("migration_evidence", report)
        migration = "tests/compression-migration.json"
        tested = load(migration)
        tested["after_reopen"]["hotbar"][0]["count"] += 1
        report = result(migration, tested)
        self.assertIn("workshop_evidence", report)
        self.assertNotIn("migration_evidence", report)
