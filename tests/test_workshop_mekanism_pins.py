"""Check Workshop's pinned Mekanism source option offline."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
TRIAL = runpy.run_path(str(TOOLS / "check-trial.py"))
PAIR = runpy.run_path(str(TOOLS / "complete-workshop.py"))
LOCK = runpy.run_path(str(TOOLS / "workshop-update-lock.py"))
MEK = PAIR["MEKANISM"]
KEY = MEK["MOD"]


class WorkshopMekanismPinTests(unittest.TestCase):
    def test_source_selection_requires_reviewed_digest_and_binds_usage_report(self):
        _, pins = TRIAL["native_pins"](foundry_jei=True)
        choose = TRIAL["mekanism_pins"]
        stock = choose(pins, MEK, {"native_sources": {KEY: MEK["STOCK"]}})
        self.assertEqual(stock[KEY]["source_sha256"], MEK["STOCK"])
        self.assertNotIn("uses_sha256", stock[KEY])
        opted_in = choose(pins, MEK, {"native_sources": {KEY: MEK["CANDIDATE"]}})
        self.assertEqual(opted_in, stock | {KEY: stock[KEY] | {
            "source_sha256": MEK["CANDIDATE"], "uses_sha256": MEK["USES_SHA256"],
        }})
        self.assertEqual(opted_in[KEY]["version"], MEK["VERSION"])
        for sources in ({}, {KEY: MEK["ARCHIVE_SHA256"]}, {KEY: "0" * 64}):
            with self.subTest(sources=sources), self.assertRaisesRegex(ValueError, "Unrecognized.*mekanism"):
                choose(pins, MEK, {"native_sources": sources})

    def test_trial_requires_companion_for_candidate(self):
        _, pins = TRIAL["native_pins"](foundry_jei=True)
        read = TRIAL["read"]
        viewer = read(TOOLS.parent / "pack/workshop-terminal.json")["jei"]
        chest = read(TOOLS.parent / "pack/workshop-dimstorage.json")
        resources = b"test atlas"
        choose = TRIAL["client_layers"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "native-source"
            atlas = root / "client/resourcepacks/infinity-layers.zip"
            atlas.parent.mkdir(parents=True)
            atlas.write_bytes(resources)
            runtime = root / "combined.json"
            options = {
                rules["MOD"]: rules["STOCK"]
                for rules in (PAIR["SEEDS"], PAIR["QUARRY"])
            } | {KEY: MEK["CANDIDATE"]}
            runtime.write_text(json.dumps({"native_sources": options}), encoding="utf-8")

            def staged_read(path):
                result = read(path)
                if path.name == "workshop-layers.json":
                    result["resource_sha256"] = sha256(resources).hexdigest()
                return result

            with patch.dict(choose.__globals__, {"read": staged_read, "source_hash": Mock()}):
                digest = choose.__globals__["source_hash"]
                digest.side_effect = lambda path: {"dimstorage": chest["source"],
                                                    "jei_hzn": viewer["previous_source"]}[path.name]
                with self.assertRaisesRegex(ValueError, "current Workshop native build"):
                    choose(source, pins)
                digest.side_effect = lambda path: {"dimstorage": chest["source"],
                                                   "jei_hzn": viewer["source"]}[path.name]
                self.assertEqual(choose(source, pins)[KEY]["uses_sha256"], MEK["USES_SHA256"])
                atlas.unlink()
                self.assertEqual(choose(source, pins)[KEY]["source_sha256"], MEK["STOCK"])

    def test_complete_requires_exact_variant_and_current_core(self):
        read = PAIR["read"]
        record = read("pack/workshop-outlands.json")
        stock = json.loads(json.dumps(record))
        terminal = read("pack/workshop-terminal.json")
        record["resources"]["infinity-layers.zip"] = read("pack/workshop-cinnamon.json")["resource_sha256"]
        for role in PAIR["SIDES"]:
            record[role]["vaststar"] = read("pack/workshop-layers.json")["vaststar_sha256"]
            record[role]["ae2_horizon"] = terminal["ae2"]["sha256"]
            record[role][PAIR["CORE"]["KEY"]] = PAIR["CORE"]["SHA256"]
        record["native"] = {
            key: pin["sha256"] for key, pin in LOCK["tool"]("install-workshop")["projects"]().items()
        }
        verify = PAIR["verify_lock"]
        verify(record)
        verify(stock)
        opted_in = record | {"native": record["native"] | {KEY: MEK["CANDIDATE"]}}
        verify(opted_in)
        with self.assertRaisesRegex(ValueError, "requires the current Workshop build"):
            verify(stock | {"native": stock["native"] | {KEY: MEK["CANDIDATE"]}})
        with self.assertRaisesRegex(ValueError, "Unexpected native inputs.*mekanism"):
            verify(record | {"native": record["native"] | {KEY: MEK["ARCHIVE_SHA256"]}})
        legacy_core = opted_in | {
            role: opted_in[role] | {PAIR["CORE"]["KEY"]: PAIR["CORE"]["ORIGINAL"]} for role in PAIR["SIDES"]
        }
        with self.assertRaisesRegex(ValueError, "current Workshop Infinity Core"):
            verify(legacy_core)

        for flag, version in (("previous_ae2", "previous_sha256"), ("prior_archive", "prior_archive")):
            with self.subTest(flag=flag):
                old_pair = opted_in | {
                    role: opted_in[role] | {"ae2_horizon": terminal["ae2"][version]} for role in PAIR["SIDES"]
                }
                if flag == "previous_ae2":
                    old_pair["native"] = opted_in["native"] | {"jei_hzn": terminal["jei"]["previous_source"]}
                with self.assertRaisesRegex(ValueError, "mekanism option requires the current Workshop build"):
                    verify(old_pair, **{flag: True})

    def test_complete_checks_candidate_source_before_compiled_receipt(self):
        target, _ = TRIAL["native_pins"](foundry_jei=True)
        hashes = {key: pin["sha256"] for key, pin in LOCK["tool"]("install-workshop")["projects"]().items()}
        verify_source = Mock(side_effect=ValueError("Changed SDK usage report"))
        verify_engine = Mock()
        check = PAIR["native_check"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            exe = root / "horizon-client.exe"
            exe.touch()
            (root / "server").mkdir()
            (root / "server/server.toml").write_text(
                f'[world]\nname = "{PAIR["WORLD"]}"\n[server]\nbind = "127.0.0.1"\n'
                f'[engine]\npath = "{exe.as_posix()}"\n', encoding="utf-8",
            )
            receipt = root / "combined.json"
            with patch.dict(check.__globals__, {
                "STAGE": PAIR["STAGE"] | {"tool": Mock(return_value=TRIAL | {"verify": verify_engine})},
                "MEKANISM": MEK | {"verify_source": verify_source},
            }):
                receipt.write_text(json.dumps({"target": target, "native_sources": hashes}), encoding="utf-8")
                self.assertEqual(check(root), hashes)
                verify_source.assert_not_called()
                verify_engine.reset_mock()
                variant = hashes | {KEY: MEK["CANDIDATE"]}
                receipt.write_text(json.dumps({"target": target, "native_sources": variant}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "SDK usage"):
                    check(root)
                verify_engine.assert_not_called()
                verify_source.assert_called_once_with(root / "native-source" / KEY)

    def test_update_lock_only_changes_reviewed_native_source(self):
        stock = LOCK["read"]("workshop-update-roles")
        baseline = LOCK["runtime"](atm_seeds=True, safe_quarry=True, job_controls=True)
        optional = {"atm_seeds": True, "safe_quarry": True, "job_controls": True, "mek_upgrades": True}
        opted_in = LOCK["runtime"](**optional)
        self.assertEqual(opted_in, baseline | {"native": baseline["native"] | {KEY: MEK["CANDIDATE"]}})
        derived = LOCK["variant_rows"](stock, **optional)
        self.assertEqual(derived["packages"][KEY], stock["packages"][KEY])
        self.assertEqual(LOCK["verify"](derived, opted_in)[KEY]["sha256"], MEK["CANDIDATE"])
        with self.assertRaisesRegex(ValueError, "hashes changed"):
            LOCK["verify"](stock, opted_in)
        with self.assertRaisesRegex(ValueError, "current Workshop build"):
            LOCK["runtime"](legacy_core=True, mek_upgrades=True)

    def test_update_lock_checks_candidate_sdk_usage_and_cli_disallows_writes(self):
        profile = Path("stopped-workshop")
        project = profile / "Workshop/native-source" / KEY
        opted_in = {"client": {}, "server": {}, "native": {KEY: MEK["CANDIDATE"]}}
        verify_source = Mock(side_effect=ValueError("Changed SDK usage report"))
        tools = {
            "complete-workshop": {"inventory": lambda *args, **kwargs: opted_in},
            "workshop-mekanism": MEK | {"verify_source": verify_source},
            "check-trial": {"source_hash": Mock()},
            "install-workshop": {"projects": lambda **kwargs: {KEY: {"version": MEK["VERSION"]}}},
        }
        collect = LOCK["collect"]
        with patch.dict(collect.__globals__, {"runtime": Mock(return_value=opted_in), "tool": tools.__getitem__}):
            with self.assertRaisesRegex(ValueError, "Changed SDK usage report"):
                collect(profile, mek_upgrades=True)
        verify_source.assert_called_once_with(project)
        tools["check-trial"]["source_hash"].assert_not_called()

        main = LOCK["main"]
        lock = LOCK["read"]("workshop-update-roles")
        fake_collect = Mock(return_value=LOCK["variant_rows"](lock, mek_upgrades=True))
        args = [str(profile), "--mek-upgrades"]
        with patch.dict(main.__globals__, {"collect": fake_collect}), redirect_stdout(StringIO()):
            main(args)
            fake_collect.assert_called_once_with(
                profile, legacy_core=False, atm_seeds=False, safe_quarry=False, job_controls=False, mek_upgrades=True,
            )
            fake_collect.reset_mock()
            for invalid in ("--legacy-core", "--write"):
                with self.subTest(invalid=invalid), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main([*args, invalid])
            fake_collect.assert_not_called()
