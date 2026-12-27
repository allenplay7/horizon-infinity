import hashlib
from io import StringIO
import json
import statistics
import tomllib
from unittest.mock import patch
from zipfile import ZipFile
from pathlib import Path
import runpy
import tempfile
import unittest

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/check-outlands.py"))


class InstalledOutlandsTests(unittest.TestCase):
    def setUp(self):
        self.fixture_patches = {}
        expected = TOOL["expected"]()
        for key in TOOL["SHARED_PATCHES"]:
            original = expected[key]
            stock = {"file": original["url"].rsplit("/", 1)[-1], "version": original["version"],
                     "sha256": hashlib.sha256(b"stock fixture").hexdigest()}
            version = stock["version"] + "+infinity.1"
            self.fixture_patches[key] = {"id": key, "source": stock, "file": f"{key}-{version}.hmod",
                                         "version": version, "sha256": hashlib.sha256(b"patch fixture").hexdigest()}

    def test_shared_wasm_builds_select_exact_patches_for_strict_profiles(self):
        select = TOOL["shared_patch_pins"]
        for key, (label, _) in TOOL["SHARED_PATCHES"].items():
            patched = self.fixture_patches[key]
            stock = dict(patched["source"], url=f'https://example.org/{patched["source"]["file"]}')
            with self.subTest(key=key), tempfile.TemporaryDirectory() as temp, patch.dict(select.__globals__, {
                "read": lambda _: patched,
            }):
                mods = Path(temp)
                stock_file, patched_file = (mods / pin["file"] for pin in (stock, patched))

                def errors(strict):
                    _, active = select(mods, {key: stock}, key, strict)
                    return TOOL["audit_files"](mods, {active["file"]: active["sha256"]}, ".hmod")

                stock_file.write_bytes(b"stock fixture")
                self.assertEqual(errors(False), [])
                self.assertIn(f"Missing {patched_file.name}", errors(True))
                patched_file.write_bytes(b"patch fixture")
                with self.assertRaisesRegex(ValueError, f"Two {label} archives"):
                    errors(False)
                stock_file.unlink()
                for strict in (True, False):
                    self.assertEqual(errors(strict), [])
                patched_file.write_bytes(b"tampered fixture")
                self.assertEqual(errors(False), [f"Different SHA-256 for {patched_file.name}"])

    def test_latest_session_finds_stopped_mod_even_if_files_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            log = profile / "logs/latest.log"
            self.assertEqual(TOOL["check_latest"](profile), 0)
            self.assertEqual(TOOL["check_latest"](profile, required=True), 2)
            log.parent.mkdir()
            log.touch()
            self.assertEqual(TOOL["check_latest"](profile), 2)
            log.write_text("[04:15:00] [Render thread/INFO]: Horizon: wasm mods loaded (31)\n")
            self.assertEqual(TOOL["check_latest"](profile), 0)
            with log.open("a") as output:
                output.write("[04:15:01] [Render thread/INFO]: wasm mod libjei_horizon.so "
                             "stopped its group: Hook, depth 1, epoch deadline: budget")
            self.assertEqual(TOOL["check_latest"](profile), 1)
            log.write_text("Horizon: disconnected: a mod's payload handler failed (chunkmap)")
            self.assertEqual(TOOL["check_latest"](profile), 1)

    def test_latest_session_reports_busy_ae2_separately_from_jei_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            log = profile / "logs/latest.log"
            log.parent.mkdir()
            log.write_text(
                "wasm mod libae2_horizon.so export 810015986: its wasm group is busy: held by mod "
                "libae2_horizon.so export 446778711 on thread 'Server thread' for 0 ms; this call waited 0 ms\n"
            )
            with patch("sys.stdout", new_callable=StringIO) as output:
                self.assertEqual(TOOL["check_latest"](profile, required=True), 0)
            self.assertIn("[notice ae2-wasm-busy, 1 occurrence(s)]", output.getvalue())
            self.assertIn("check item counts or job status", output.getvalue())
            with log.open("a") as stream:
                stream.write(
                    "wasm mod libjei_horizon.so stopped its group: Hook, depth 1, active epoch budget 100: "
                    "epoch deadline: the call ran past its budget of 100 ms of thread CPU time\n"
                )
            with patch("sys.stdout", new_callable=StringIO) as output:
                self.assertEqual(TOOL["check_latest"](profile, required=True), 1)
            self.assertIn("[check trap/jei-epoch-budget, 1 occurrence(s)]", output.getvalue())
            self.assertIn("[notice ae2-wasm-busy, 1 occurrence(s)]", output.getvalue())
            self.assertIn("1 unacknowledged, 0 acknowledged, 1 informational", output.getvalue())

    def test_target_sets(self):
        guest, host = TOOL["expected"](), TOOL["expected"](True)
        self.assertEqual((len(guest), len(host)), (62, 50))
        self.assertTrue(set(host) < set(guest))
        for pins in (guest, host):
            names = {pin["url"].split("/")[-1].casefold() for pin in pins.values()}
            self.assertEqual(len(names), len(pins))
        self.assertEqual(len(TOOL["read"]("tests/structures.json")["outlands"]["world_zips"]), 8)

    def test_tool_wear_accepts_the_two_pinned_editions_at_the_same_path(self):
        filename = "durabilityviewer.hmod"
        stock, patched = b"stock fixture", b"patch fixture"
        source = {"file": filename, "version": "1.13.1", "sha256": hashlib.sha256(stock).hexdigest()}
        pin = {"id": "durabilityviewer", "file": filename, "version": "1.13.1+infinity.1",
               "sha256": hashlib.sha256(patched).hexdigest(), "source": source}
        pins = {"durabilityviewer": dict(source, url=f"https://example.test/{filename}")}
        select = TOOL["select_tool_wear_pin"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "pack").mkdir()
            (root / "pack/tool-wear.json").write_text(json.dumps(pin), encoding="utf-8")
            mods = root / "horizon-mods"
            mods.mkdir()
            with patch.dict(select.__globals__, {"ROOT": root}):
                for body in (stock, patched, b"unexpected fixture"):
                    with self.subTest(body=body):
                        (mods / filename).write_bytes(body)
                        wanted = {filename: source["sha256"]}
                        select(mods, pins, wanted)
                        errors = TOOL["audit_files"](mods, wanted, ".hmod")
                        self.assertEqual(errors, [f"Different SHA-256 for {filename}"]
                                         if body not in (stock, patched) else [])
                wanted = {}
                select(mods, {}, wanted)
                self.assertEqual(TOOL["audit_files"](mods, wanted, ".hmod"), [f"Extra package {filename}"])

    def test_combined_playtest_still_matches_installer(self):
        data = TOOL["read"]("tests/outlands-extras.json")
        world = TOOL["world_pins"]()
        world[TOOL["SMALL_STRUCTURES"]] = TOOL["read"](
            "pack/supplements.json")["packs"]["small-structures"]["sha256"]
        self.assertEqual(data["world_zips"], world)
        self.assertEqual(data["client_extras"], sorted(TOOL["read"]("pack/client-extras.json")["packages"]))
        self.assertEqual(data["client_packages"], len(TOOL["expected"]()))
        self.assertEqual(data["server_packages"], len(TOOL["expected"](True)))
        viewer = TOOL["read"]("pack/foundry-jei.json")["packages"]["jei_hzn"]
        self.assertEqual(data["native_viewer_eight_zips"]["version"], viewer["version"])

    def test_self_drop_zip_is_required_only_for_default_verification(self):
        filename = "infinity_features.zip"
        legacy = hashlib.sha256(b"old feature fixture").hexdigest()
        repaired = hashlib.sha256(b"new feature fixture").hexdigest()
        select = TOOL["select_feature_pin"]
        with tempfile.TemporaryDirectory() as temporary, patch.dict(select.__globals__, {
            "read": lambda _: {"file": filename, "sha256": repaired},
        }):
            packs = Path(temporary)
            feature = packs / filename
            for body, strict, accepted in (
                (b"old feature fixture", False, True), (b"old feature fixture", True, False),
                (b"new feature fixture", False, True), (b"new feature fixture", True, True),
                (b"modified fixture", False, False),
            ):
                with self.subTest(body=body, strict=strict):
                    feature.write_bytes(body)
                    wanted = {filename: legacy}
                    select(packs, wanted, strict)
                    errors = TOOL["audit_files"](packs, wanted, ".zip")
                    self.assertEqual(errors, [] if accepted else [f"Different SHA-256 for {filename}"])

    def test_core_pair_is_required_for_defaults_and_validated_together(self):
        with tempfile.TemporaryDirectory() as temporary:
            mods = Path(temporary)
            options = TOOL["OPTIONS"]
            core = options["core_pins"](TOOL["ROOT"])
            paths = {key: mods / pin["file"] for key, pin in core.items()}
            base = mods / TOOL["EXPEDITION_FILE"]
            base.write_bytes(options["read_expedition"](TOOL["ROOT"]))
            flags = [f'mod.{TOOL["EXPEDITION"]}:true']

            def verify(strict=False):
                wanted, enabled = {}, set()
                TOOL["add_quest_pins"](mods, flags, wanted, enabled, strict)
                return TOOL["audit_files"](mods, wanted, ".hmod") + TOOL["audit_flags"](flags, enabled)

            self.assertEqual(verify(), [])
            self.assertEqual(len(verify(strict=True)), 4)
            for key, filename, payload in options["read_outlands_quests"](TOOL["ROOT"])[1:]:
                (mods / filename).write_bytes(payload)
                flags.append(f"mod.{key}:true")
            self.assertEqual(verify(), [])
            self.assertEqual(verify(strict=True), [])
            paths["infinity_core"].write_bytes(b"changed")
            self.assertIn(f"Different SHA-256 for {paths['infinity_core'].name}", verify())
            paths["infinity_core"].unlink()
            flags.remove("mod.infinity_core:true")
            self.assertIn(f"Missing {paths['infinity_core'].name}", verify())
            self.assertIn("Disabled or missing setting infinity_core", verify())

    def test_pair_record_agrees_with_tested_setup_and_samples(self):
        data = TOOL["read"]("tests/outlands-pair.json")
        setup = TOOL["read"]("tests/outlands-extras.json")
        self.assertEqual(data["client_extras"], setup["client_extras"])
        self.assertEqual(data["world_zips"], len(setup["world_zips"]))
        self.assertEqual(data["horizon"][:7], setup["horizon"])
        server = data["server"]
        rows = server["samples"]
        self.assertEqual(server["players"], 2)
        self.assertEqual([round(row["second"]) for row in rows], list(range(0, 301, 5)))
        self.assertEqual(server["median_tps"], statistics.median(r["tps"] for r in rows))
        self.assertEqual(server["max_reported_p95_ms"], max(r["p95_ms"] for r in rows))
        self.assertEqual(server["peak_sampled_rss_mib"], max(r["rss_mib"] for r in rows))
        for mode in ("stationary", "travel"):
            clients = data["windows"][mode]
            self.assertEqual(len(clients), 2)
            for row in clients:
                self.assertAlmostEqual(row["frames"] / data["window_seconds"], row["avg_fps"], delta=0.1)
        batches = data["grid"]["batches"]
        self.assertEqual(sum(map(len, batches.values())), 24)
        for batch in batches.values():
            for i, row in enumerate(batch, 1):
                self.assertEqual(row["trial"], i)
                self.assertTrue(row["verified"])
                self.assertIn(row["received"], (0, 1))
                self.assertEqual(row["disk_after"], 0)
        restart = data["grid"]["restart"]
        self.assertEqual(sum(restart["after"].values()), restart["stored_before_withdrawal"])

    def test_exploration_record_matches_baseline_and_loot(self):
        visit = TOOL["read"]("tests/outlands-visits.json")
        baseline = TOOL["read"]("tests/outlands-review.json")
        self.assertEqual(visit["seed"], baseline["seed"])
        self.assertEqual(visit["build"], baseline["horizon"])
        for name, xz in baseline["locations_xz"].items():
            self.assertEqual(visit["locations"][name]["xz"], xz)
            self.assertTrue(visit["locations"][name]["nearby"])
        containers = visit["container_tests"]
        self.assertEqual(len({tuple(c["position"]) for c in containers}), 12)
        self.assertTrue(all(c["occupied_slots"] and c["first_slot"][1] for c in containers))
        opened = [p for p in visit["portal_tests"] if p.get("active_blocks") == 9]
        self.assertEqual(len(opened), 2)
        for portal in opened:
            self.assertEqual(portal["active_blocks_after_restart"], 9)
            self.assertEqual(portal["frames"], 12)

    def test_detect_disabled_missing_and_duplicate(self):
        errors = TOOL["audit_flags"](["mod.a:true", "mod.a:true", "mod.b:false"], {"a", "b", "c"})
        self.assertEqual(len(errors), 3)
        self.assertFalse(TOOL["audit_flags"](["mod.a:true"], {"a"}))

    def test_read_only_check(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            pins = {"a.zip": hashlib.sha256(b"abc").hexdigest()}
            audit = lambda: TOOL["audit_files"](folder, pins, ".zip")
            self.assertEqual(audit(), ["Missing a.zip"])
            (folder / "a.zip").write_bytes(b"abc")
            self.assertEqual(audit(), [])
            (folder / "a.zip").write_bytes(b"abcd")
            (folder / "copy.ZIP").touch()
            (folder / "extra").mkdir()
            (folder / "extra/pack.mcmeta").touch()
            self.assertEqual(len(audit()), 3)
            self.assertEqual((folder / "a.zip").read_bytes(), b"abcd")

    def test_hud_check_distinguishes_defaults_missing_malformed_and_custom_settings(self):
        seed = runpy.run_path(str(TOOL["ROOT"] / "tools/generate-configs.py"))["seed_outlands"]
        layout = TOOL["read"]("configs/outlands-hud.json")
        measured = TOOL["read"]("tests/outlands-hud.json")
        self.assertEqual(layout, measured["configuration"])
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)
            flags = profile / "horizon-mods.txt"
            flags.write_text("".join(f"mod.{name}:true\n" for name in layout))
            seed(profile)
            lines = flags.read_text().splitlines()
            data = profile / "horizon-mods/.horizon-mod-data"
            verify = TOOL["check_hud"]
            self.assertEqual(verify(profile, lines, False), [])
            self.assertEqual(verify(profile / "config" / "..", lines, False), [])
            self.assertEqual(verify(profile, lines, True), ["Missing HUD setting fps_overlay.corner"])
            fps = data / "fps_overlay/corner"
            fps.parent.mkdir()
            fps.write_text(str(measured["fps_corner"]))
            self.assertEqual(verify(profile, lines, True), [])
            (data / "inventory_hud_next/armor_mode").write_text("true")
            (data / "totemcounter/x").unlink()
            (profile / "config/chunkmap-common.toml").write_text("[")
            fps.write_text("3")
            errors = verify(profile, lines + ["key.blockmeter.toggle:key.keyboard.j"], True)
            self.assertIn("Missing HUD setting totemcounter.x", errors)
            self.assertIn("Expected one binding for blockmeter.toggle", errors)
            self.assertIn("Unreadable HUD setting chunkmap.minimap_size", errors)
            self.assertIn("inventory_hud_next.armor_mode differs from fresh default 1", errors)
            self.assertIn("fps_overlay.corner differs from fresh default 2", errors)
            self.assertEqual(fps.read_text(), "3")
            with self.assertRaisesRegex(ValueError, "clients only"):
                TOOL["check"](profile, server=True, hud=True)

    def test_seeded_hud_retains_player_settings(self):
        seed = runpy.run_path(str(TOOL["ROOT"] / "tools/generate-configs.py"))["seed_outlands"]
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)
            (profile / "horizon-mods.txt").write_text(
                "mod.betterpingdisplay:true\nmod.chunkmap:true\nmod.inventory_hud_next:true\nmod.gearbox_waila:true\nmod.totemcounter:true\n")
            seed(profile)
            config = profile / "config/chunkmap-common.toml"
            data = profile / "horizon-mods/.horizon-mod-data"
            ping = profile / "config/betterpingdisplay-client.toml"
            self.assertEqual(tomllib.loads(ping.read_text())["textFormatString"], "%d")
            panel = data / "inventory_hud_next/inv_offset_y"
            self.assertEqual(tomllib.loads(config.read_text())["minimap_position"], "bottom_right")
            self.assertEqual(tomllib.loads(config.read_text())["minimap_size"], 64)
            self.assertEqual(panel.read_text(), "-84")
            self.assertEqual((data / "gearbox_waila/offset_y").read_text(), "36")
            mini = data / "inventory_hud_next/inv_mini"
            mode = data / "inventory_hud_next/armor_mode"
            self.assertEqual((mini.read_text(), mode.read_text()), ("true", "1"))
            mini.write_text("false")
            mode.write_text("0")
            potions = data / "inventory_hud_next/potions_enabled"
            self.assertEqual(potions.read_text(), "false")
            potions.write_text("true")
            self.assertEqual((data / "totemcounter/x").read_text(), "6")
            self.assertEqual((data / "totemcounter/y").read_text(), "36")
            (data / "totemcounter/y").unlink()
            (data / "totemcounter/x").write_text("12")
            panel.write_text("12")
            config.write_text("minimap = false")
            seed(profile)
            self.assertEqual(panel.read_text(), "12")
            self.assertEqual((mini.read_text(), mode.read_text()), ("false", "0"))
            self.assertEqual(potions.read_text(), "true")
            self.assertEqual((data / "totemcounter/x").read_text(), "12")
            self.assertFalse((data / "totemcounter/y").exists())
            self.assertEqual(config.read_text(), "minimap = false")

    def test_block_meter_conflict(self):
        seed = runpy.run_path(str(TOOL["ROOT"] / "tools/generate-configs.py"))["seed_outlands"]
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)
            path = profile / "horizon-mods.txt"
            original = "mod.blockmeter:true\nmod.chunkmap:true"
            path.write_text(original)
            seed(profile)
            seed(profile)
            self.assertEqual(path.read_text(), original + "\nkey.blockmeter.toggle:key.keyboard.j\n")
            for extra in ("key.blockmeter.toggle:key.keyboard.g", "key.other.hotkey:key.keyboard.j"):
                path.write_text(original + "\n" + extra)
                seed(profile)
                self.assertEqual(path.read_text(), original + "\n" + extra)
            path.write_text(original)
            (profile / "options.txt").write_text("key_key.jump:key.keyboard.j")
            seed(profile)
            self.assertEqual(path.read_text(), original)

    def test_certus_condition_only(self):
        worker = runpy.run_path(str(TOOL["ROOT"] / "tools/outlands-world.py"))
        key = worker["CERTUS"]
        source = {"type": "infinity_nexus_miner:mining", "energy": 100, "fortune": True,
                  "ingredient": "ae2:quartz_cluster", "output": {"id": "ae2:certus_quartz_crystal"},
                  "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "ae2"}]}
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with ZipFile(folder / "infinity_nexus_miner.hmod", "w") as z:
                z.writestr(key, json.dumps(source))
            entries = {}
            with patch.dict(worker["FEATURES"], {"HELPER_CHECK": lambda *args: None}), (
                patch.object(runpy, "run_path", return_value={"check": lambda *args: None})
            ):
                worker["patch_certus"](entries, folder)
                with self.assertRaises(ValueError):
                    worker["patch_certus"](entries, folder)
            source["neoforge:conditions"][0]["modid"] = "ae2_horizon"
            self.assertEqual(entries, {key: source})

    def test_miner_group_is_atomic_and_keeps_legacy_profiles_distinct(self):
        pair = TOOL["read"]("pack/miner-inventory.json")
        pins = TOOL["expected"]()
        with tempfile.TemporaryDirectory() as tmp:
            mods = Path(tmp)
            stock = {pins[key]["url"].rsplit("/", 1)[-1]: pins[key]["sha256"] for key in pair}
            def selection(strict=False):
                wanted = stock.copy()
                TOOL["select_miner_pair"](mods, pins, wanted, strict)
                return wanted

            new = {pin["file"]: pin["sha256"] for pin in pair.values()}
            self.assertEqual(selection(), stock)
            self.assertEqual(selection(True), new)
            (mods / pair["infinity_nexus_miner"]["file"]).touch()
            with self.assertRaisesRegex(ValueError, "matched Outlands Miner"):
                selection()
            (mods / pair["infinity_nexus_core"]["file"]).touch()
            self.assertEqual(selection(), new)
            (mods / next(iter(stock))).touch()
            with self.assertRaisesRegex(ValueError, "Both original and patched"):
                selection()

    def test_default_check_catches_silently_missing_supplements(self):
        expected = TOOL["expected"]()
        patches = {lock: dict(self.fixture_patches[key], source=dict(self.fixture_patches[key]["source"],
                                                                     sha256=expected[key]["sha256"]))
                   for key, (_, lock) in TOOL["SHARED_PATCHES"].items()}
        read = TOOL["read"]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(TOOL["shared_patch_pins"].__globals__, {
            "read": lambda name: patches[name] if name in patches else read(name),
        }):
            home = Path(tmp)
            (home / "horizon-mods.txt").write_text("")
            for server in (False, True):
                packs = (home if server else home / "saves") / "InfinityOutlandsPlus/datapacks"
                packs.mkdir(parents=True)
                (home / "horizon-mods").mkdir(exist_ok=True)
                errors = TOOL["check"](home, server=server, require_defaults=True)
                self.assertIn("Missing " + TOOL["SMALL_STRUCTURES"], errors)
                self.assertIn("Missing " + TOOL["EXPEDITION_FILE"], errors)
                self.assertIn("Missing " + TOOL["COMPACT_FILE"], errors)
                self.assertIn("Missing " + TOOL["COMPRESSION_FILE"], errors)
                for patched in patches.values():
                    self.assertIn(f"Missing {patched['file']}", errors)
                self.assertIn("Disabled or missing setting infinity_expedition", errors)
                self.assertEqual(sum(e.startswith("Missing default client extra") for e in errors),
                                 0 if server else 3)

    def test_small_structures_auto_detection_and_explicit_requirement(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            packs = profile / "saves/InfinityOutlandsPlus/datapacks"
            packs.mkdir(parents=True)
            (profile / "horizon-mods.txt").write_text("")
            target = packs / TOOL["SMALL_STRUCTURES"]
            observed = []

            def audit(folder, wanted, suffix):
                if suffix == ".zip":
                    self.assertEqual(folder, packs)
                    observed.append(wanted)
                    return ["sample missing base data"]
                return []

            with patch.dict(TOOL["check"].__globals__, {"audit_files": audit}):
                TOOL["check"](profile)
                TOOL["check"](profile, small_structures=True)
                target.write_bytes(b"test")
                TOOL["check"](profile)
            digest = TOOL["read"]("pack/supplements.json")["packs"]["small-structures"]["sha256"]
            self.assertEqual([len(pins) for pins in observed], [8, 9, 9])
            self.assertEqual(observed[1][target.name], digest)
            self.assertEqual(observed[2], observed[1])
            self.assertEqual(TOOL["audit_files"](packs, {target.name: digest}, ".zip"),
                             [f"Different SHA-256 for {target.name}"])

    def test_compression_triplet_is_all_or_none_and_pins_vastcompressed(self):
        read = TOOL["read"]
        catalog = read("database/content-catalog.json")["packages"]
        lock = read("pack/compression.json")
        compact = TOOL["COMPACT_FILE"]
        candidate = "compact_blocks-0.1.1.hmod"
        overlay = TOOL["COMPRESSION_FILE"]
        vast = "vastcompressed"
        companion = TOOL["COMPANION"]
        payloads = {compact: b"compact fixture", overlay: b"overlay fixture", "vastcompressed-0.1.1.hmod": b"vast fixture"}
        payloads[candidate] = b"candidate fixture"
        hashes = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
        fixture_pins = {mod: dict(catalog[mod], sha256=hashes[pin["file"]]) for mod, pin in lock["inputs"].items()}
        fixture_lock = {
            "inputs": {mod: dict(pin, sha256=fixture_pins[mod]["sha256"]) for mod, pin in lock["inputs"].items()},
            "overlay": {"file": overlay, "sha256": hashes[overlay]},
        }
        records = {
            "database/content-catalog.json": {"packages": fixture_pins},
            "pack/compression.json": fixture_lock,
        }
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            packs = home / "InfinityOutlandsPlus/datapacks"
            mods = home / "horizon-mods"
            packs.mkdir(parents=True)
            mods.mkdir()
            flags = home / "horizon-mods.txt"
            baseline = f"mod.{companion}:true\nmod.{vast}:true\n"
            flags.write_text(baseline)
            (mods / (companion + ".hmod")).write_bytes(b"companion fixture")
            (mods / "vastcompressed-0.1.1.hmod").write_bytes(payloads["vastcompressed-0.1.1.hmod"])
            worker = {"prepare_reviewed": lambda *args: (b"companion fixture", {})}
            with patch.dict(TOOL["check"].__globals__, {
                "read": lambda path: records[path] if path in records else read(path),
                "expected": lambda server: {vast: fixture_pins[vast].copy()},
                "COMPACT_FILES": {name: hashes[name] for name in (compact, candidate)},
                "world_pins": dict,
                "runpy": type("Loader", (), {"run_path": staticmethod(lambda _: worker)}),
            }):
                check = lambda: TOOL["check"](home, server=True)
                self.assertEqual(check(), [])
                for component in ("flag", "archive", "candidate", "overlay"):
                    with self.subTest(component=component):
                        if component == "flag":
                            flags.write_text(baseline + "mod.compact_blocks:true\n")
                        elif component == "archive":
                            (mods / compact).write_bytes(payloads[compact])
                        elif component == "candidate":
                            (mods / candidate).write_bytes(payloads[candidate])
                        else:
                            (packs / overlay).write_bytes(payloads[overlay])
                        self.assertEqual(len(check()), 2)
                        flags.write_text(baseline)
                        (mods / compact).unlink(missing_ok=True)
                        (mods / candidate).unlink(missing_ok=True)
                        (packs / overlay).unlink(missing_ok=True)
                flags.write_text(baseline + "mod.compact_blocks:true\n")
                (mods / compact).write_bytes(payloads[compact])
                (packs / overlay).write_bytes(payloads[overlay])
                self.assertEqual(check(), [])
                (mods / candidate).write_bytes(payloads[candidate])
                self.assertIn("Two Compact Blocks archives found. Keep only one reviewed version.", check())
                (mods / compact).unlink()
                self.assertEqual(check(), [])
                strict = TOOL["check"](home, server=True, require_defaults=True)
                self.assertIn(f"Missing {compact}", strict)
                self.assertIn(f"Extra package {candidate}", strict)
                (mods / candidate).write_bytes(b"other bytes under reviewed name")
                self.assertIn(f"Different SHA-256 for {candidate}", check())
                (mods / candidate).unlink()
                (mods / compact).write_bytes(payloads[compact])
                flags.write_text(baseline + "mod.compact_blocks:false\n")
                self.assertIn("Disabled or missing setting compact_blocks", check())
                flags.write_text(baseline + "mod.compact_blocks:true\nmod.compact_blocks:malformed\n")
                self.assertIn("Expected exactly one enabled compression setting compact_blocks", check())
                flags.write_text(baseline + "mod.compact_blocks:true\n")
                wrong_vast = {vast: dict(fixture_pins[vast], version="different")}
                self.assertEqual(TOOL["add_compression_pins"](wrong_vast, {}, {}),
                                 ["Compression requires the reviewed VastCompressed pin"])
                (mods / "vastcompressed-0.1.1.hmod").write_bytes(b"changed")
                self.assertIn("Different SHA-256 for vastcompressed-0.1.1.hmod", check())
                (packs / overlay).write_bytes(b"changed")
                self.assertIn(f"Different SHA-256 for {overlay}", check())
                fixture_lock["inputs"][vast]["version"] = "wrong"
                self.assertIn("Compression inputs or overlay differ from the reviewed Outlands layout", check())

    def test_reviewed_compact_archives_match_historical_receipt(self):
        record = TOOL["read"]("tests/compression-update.json")
        stock, candidate = record["compared_with"], record["compact_blocks"]
        self.assertEqual(TOOL["COMPACT_FILES"], {
            stock["file"]: stock["sha256"],
            f"compact_blocks-{candidate['version']}.hmod": candidate["sha256"],
        })

    def test_defaults_recognize_current_legacy_and_stock_viewers_and_reject_duplicates(self):
        scope = TOOL["check"].__globals__
        viewer = runpy.run_path(str(TOOL["ROOT"] / "tools/viewer-files.py"))
        stock = {**TOOL["read"]("pack/pack.lock.json")["jei_horizon"],
                 "sha256": hashlib.sha256(b"stock fixture").hexdigest()}
        paged = {**TOOL["read"]("pack/jei-batches.json"),
                 "sha256": hashlib.sha256(b"paged fixture").hexdigest()}
        legacy, = paged["legacy"]
        paged["legacy"] = [{**legacy, "sha256": hashlib.sha256(b"legacy fixture").hexdigest()}]
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            mods = home / "horizon-mods"
            mods.mkdir()
            (home / "horizon-mods.txt").write_text("mod.jei_horizon:true\n")
            stock_file = mods / stock["url"].rsplit("/", 1)[-1]
            paged_file = mods / paged["file"]
            legacy_file = mods / legacy["file"]
            with patch.dict(viewer["wasm_pins"].__globals__, {"read": lambda _: paged}), patch.dict(scope, {
                "expected": lambda _: {"jei_horizon": stock},
                "runpy": type("Loader", (), {"run_path": staticmethod(lambda _: viewer)}),
            }):
                check = lambda: TOOL["check"](home, require_defaults=True)
                stock_file.write_bytes(b"stock fixture")
                self.assertFalse(any("jei_horizon" in error for error in check()))
                paged_file.write_bytes(b"paged fixture")
                with self.assertRaisesRegex(ValueError, "Two active JEI archives"):
                    check()
                stock_file.unlink()
                self.assertFalse(any("jei_horizon" in error for error in check()))
                legacy_file.write_bytes(b"legacy fixture")
                with self.assertRaisesRegex(ValueError, "Two active JEI archives"):
                    check()
                paged_file.write_bytes(b"changed")
                legacy_file.unlink()
                self.assertIn(f"Different SHA-256 for {paged_file.name}", check())
                paged_file.unlink()
                legacy_file.write_bytes(b"legacy fixture")
                self.assertFalse(any("jei_horizon" in error for error in check()))
                legacy_file.write_bytes(b"changed")
                self.assertIn(f"Different SHA-256 for {legacy_file.name}", check())

    def test_accepts_one_exact_storage_edition_and_rejects_unknown_packages(self):
        scope = TOOL["check"].__globals__
        read = TOOL["read"]
        key = "refined_storage_horizon"
        stock = {**TOOL["expected"]()[key], "sha256": hashlib.sha256(b"original fixture").hexdigest()}
        patched = {
            "id": key,
            "source": {"file": stock["url"].rsplit("/", 1)[-1], "version": stock["version"],
                       "sha256": stock["sha256"]},
            "file": "refined_storage_horizon-2.1.9+test.hmod",
            "version": "2.1.9+test",
            "sha256": hashlib.sha256(b"patched fixture").hexdigest(),
        }

        def reviewed(name):
            if name == "pack/miner-power.json":
                return patched
            return read(name)

        with tempfile.TemporaryDirectory() as temporary, patch.dict(scope, {
            "expected": lambda _: {key: stock},
            "read": reviewed,
        }):
            home = Path(temporary)
            mods = home / "horizon-mods"
            mods.mkdir()
            (home / "horizon-mods.txt").write_text(f"mod.{key}:true\n")
            stock_file = mods / stock["url"].rsplit("/", 1)[-1]
            patch_file = mods / patched["file"]
            original, active = TOOL["storage_pins"](mods, {key: stock})
            self.assertEqual(original, active)
            stock_file.write_bytes(b"original fixture")
            self.assertFalse(any(key in error for error in TOOL["check"](home)))
            for server in (False, True):
                with self.subTest(server=server):
                    errors = TOOL["check"](home, server=server, require_defaults=True)
                    self.assertIn(f"Missing {patch_file.name}", errors)
                    self.assertIn(f"Extra package {stock_file.name}", errors)
            patch_file.write_bytes(b"patched fixture")
            with self.assertRaisesRegex(ValueError, "Two Refined Storage archives"):
                TOOL["check"](home)
            stock_file.unlink()
            for server in (False, True):
                with self.subTest(server=server):
                    self.assertFalse(any(key in error for error in TOOL["check"](
                        home, server=server, require_defaults=True
                    )))
            self.assertEqual(TOOL["storage_pins"](mods, {key: stock})[1],
                             {field: patched[field] for field in ("file", "version", "sha256")})
            patch_file.write_bytes(b"tampered")
            self.assertIn(f"Different SHA-256 for {patch_file.name}",
                          TOOL["check"](home, require_defaults=True))
            patch_file.unlink()
            unknown = mods / "refined_storage_horizon-unreviewed.hmod"
            unknown.write_bytes(b"unknown fixture")
            errors = TOOL["check"](home)
            self.assertIn(f"Missing {stock_file.name}", errors)
            self.assertIn(f"Extra package {unknown.name}", errors)

    def test_old_storage_names_the_item_loss_risk(self):
        with tempfile.TemporaryDirectory() as temporary:
            mods = Path(temporary)
            previous = mods / "refined_storage_horizon-2.1.9+infinity.2.hmod"
            previous.write_bytes(b"prior build")
            with self.assertRaisesRegex(ValueError, "Importers can lose items"):
                TOOL["storage_pins"](mods, TOOL["expected"]())
            self.assertEqual(previous.read_bytes(), b"prior build")

    def test_storage_pin_can_be_absent_only_for_stock_or_without_storage(self):
        scope = TOOL["check"].__globals__
        stock = TOOL["expected"]()["refined_storage_horizon"]
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(scope, {"read": lambda _: self.fail("Unexpected pin lookup")}):
                self.assertEqual(TOOL["storage_pins"](Path(temporary), {}), (None, None))
            with patch.dict(scope, {"read": lambda _: Path(temporary, "missing").read_bytes()}):
                original, active = TOOL["storage_pins"](Path(temporary), {"refined_storage_horizon": stock})
                self.assertEqual(original, active)
                self.assertEqual(active["sha256"], stock["sha256"])
                with self.assertRaisesRegex(ValueError, "Missing the reviewed Outlands Refined Storage patch pin"):
                    TOOL["storage_pins"](Path(temporary), {TOOL["STORAGE"]: stock}, require_defaults=True)

    def test_tracks_exact_client_extras_alongside_native_viewer(self):
        globals_ = TOOL["check"].__globals__
        read = TOOL["read"]
        originals = read("pack/client-extras.json")["packages"]
        pins = {key: dict(pin, sha256=hashlib.sha256(key.encode()).hexdigest()) for key, pin in originals.items()}
        mods = {key: {field: pin[field] for field in ("file", "version", "sha256")}
                for key, pin in pins.items()}
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            hmods = home / "horizon-mods"
            hmods.mkdir()
            flags = home / "horizon-mods.txt"
            companion = TOOL["COMPANION"]
            (hmods / (companion + ".hmod")).touch()
            for key, pin in pins.items():
                (hmods / pin["file"]).write_bytes(key.encode())
            plain = f"mod.{companion}:true\n"
            extra_flags = "".join(f"mod.{key}:true\n" for key in mods)
            flags.write_text(plain + "mod.jei_horizon:false\n" + extra_flags)
            pending = home / TOOL["EXTRAS_RECEIPT"]
            receipt = {"schema": 1, "mods": mods, "unterminated_flags_sha256": None, "fps_corner_seeded": True}
            pending.write_text(json.dumps(receipt))

            def world_audit(folder, wanted, suffix):
                return ["test world ZIPs omitted"] if suffix == ".zip" else TOOL["audit_files"](folder, wanted, suffix)

            with patch.dict(globals_, {
                "read": lambda path: {"packages": pins} if path == "pack/client-extras.json" else read(path),
                "expected": lambda server: {"jei_horizon": {}},
                "audit_files": world_audit,
                "runpy": type("Loader", (), {"run_path": staticmethod(lambda _: {"check": lambda *args: None})}),
            }):
                check = lambda **kw: TOOL["check"](home, native_jei=True, **kw)
                self.assertEqual(check(), ["test world ZIPs omitted"])
                self.assertIn("Missing " + TOOL["EXPEDITION_FILE"], check(require_defaults=True))
                self.assertEqual(check(small_structures=True), ["test world ZIPs omitted"])
                expedition = hmods / TOOL["EXPEDITION_FILE"]
                expedition.write_bytes(TOOL["OPTIONS"]["read_expedition"](TOOL["ROOT"]))
                flags.write_text(plain + extra_flags)
                self.assertIn("Disabled or missing setting infinity_expedition", check())
                flags.write_text(plain + extra_flags + "mod.infinity_expedition:true\n")
                self.assertNotIn("Missing " + TOOL["EXPEDITION_FILE"], check(require_defaults=True))
                expedition.write_bytes(b"changed")
                self.assertIn(f"Different SHA-256 for {expedition.name}", check())
                expedition.unlink()
                self.assertIn(f"Missing {expedition.name}", check())
                flags.write_text(plain + extra_flags + "mod.fps_overlay:false\n")
                self.assertIn("Expected exactly one enabled client extra setting fps_overlay", check())
                flags.write_text(plain + extra_flags)
                fps = hmods / pins["fps_overlay"]["file"]
                fps.write_bytes(b"wrong")
                self.assertIn(f"Different SHA-256 for {fps.name}", check())
                fps.unlink()
                self.assertIn(f"Missing {fps.name}", check())
                with self.assertRaisesRegex(ValueError, "prohibited on the server"):
                    check(server=True)

                receipt["mods"]["fps_overlay"]["version"] = "unreviewed"
                pending.write_text(json.dumps(receipt))
                with self.assertRaisesRegex(ValueError, "differs from the pin"):
                    check()
                pending.unlink()
                self.assertIn("Unexpected client extra setting fps_overlay", check())
                self.assertIn(f"Extra package {pins['particlerain']['file']}", check(server=True))

    def test_world_name(self):
        for name in ("../elsewhere", "..", "a/b", "x:y", "", r"a\b"):
            with self.assertRaises(ValueError):
                TOOL["check"](Path("."), world=name)
