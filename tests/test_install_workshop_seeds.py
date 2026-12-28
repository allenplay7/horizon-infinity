"""Check opt-in Workshop seed staging and receipts without a launcher."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "tools/install-workshop.py"))
PARSE = runpy.run_path(str(ROOT / "tools/install.py"))["parse_args"]
PAIR = INSTALL["PAIR"]
SEEDS = INSTALL["SEEDS"]
MOD = SEEDS["MOD"]


class InstallWorkshopSeedsTests(unittest.TestCase):
    def test_flag_requires_fresh_workshop_and_native_trust(self):
        args = PARSE(["--workshop", "--trust-native-code", "--atm-seeds"])
        self.assertTrue(args.atm_seeds)
        self.assertFalse(PARSE(["--workshop", "--trust-native-code"]).atm_seeds)
        for flags in ([], ["--outlands"], ["--check-workshop"], ["--workshop"]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                PARSE([*flags, "--atm-seeds"])

    def test_opt_in_changes_only_the_reviewed_source_hash(self):
        stock = INSTALL["projects"]()
        self.assertEqual(stock[MOD]["sha256"], SEEDS["STOCK"])
        candidate = INSTALL["projects"](atm_seeds=True)
        self.assertEqual(candidate, stock | {MOD: stock[MOD] | {"sha256": SEEDS["CANDIDATE"]}})
        with self.assertRaisesRegex(ValueError, "current Workshop source"):
            INSTALL["projects"](legacy="terminal", atm_seeds=True)

    def test_receipt_accepts_stock_or_current_reviewed_candidate(self):
        read = PAIR["read"]
        record = read("pack/workshop-outlands.json")
        stock = record["native"].copy()
        record["native"] = {key: pin["sha256"] for key, pin in INSTALL["projects"]().items()}
        record["resources"]["infinity-layers.zip"] = read("pack/workshop-cinnamon.json")["resource_sha256"]
        for side in PAIR["SIDES"]:
            record[side]["vaststar"] = read("pack/workshop-layers.json")["vaststar_sha256"]
            record[side]["ae2_horizon"] = read("pack/workshop-terminal.json")["ae2"]["sha256"]
        PAIR["verify_lock"](record)
        record["native"][MOD] = SEEDS["CANDIDATE"]
        PAIR["verify_lock"](record)
        record["native"][MOD] = "0" * 64
        with self.assertRaisesRegex(ValueError, MOD):
            PAIR["verify_lock"](record)
        record["native"] = stock | {MOD: SEEDS["CANDIDATE"]}
        with self.assertRaisesRegex(ValueError, "current Workshop build"):
            PAIR["verify_lock"](record)

    def test_check_selects_engine_by_installed_receipt(self):
        check = INSTALL["check_home"]
        engine = Mock()
        pair_check = Mock()
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            extra = root / "Workshop"
            host = extra / "server"
            host.mkdir(parents=True)
            config = host / "server.toml"
            config.write_text('[server]\nonline_mode = true\n[engine]\npath = "build/horizon-client.exe"\n'
                              'resources = "resources"\n', encoding="utf-8")
            receipt = extra / "combined.json"
            instance = {"home": str(root), "version": "verified"}
            engine.return_value = Path("build")
            with patch.dict(check.__globals__, {
                "consent": lambda _: True,
                "prepared_resources": lambda _: Path("resources"),
                "verify_engine": engine,
                "PAIR": PAIR | {"check": pair_check},
            }):
                for opt_in, digest in ((False, SEEDS["STOCK"]), (True, SEEDS["CANDIDATE"])):
                    hashes = {key: pin["sha256"] for key, pin in INSTALL["projects"]().items()}
                    receipt.write_text(json.dumps({"native_sources": hashes | {MOD: digest}}), encoding="utf-8")
                    before = receipt.read_bytes()
                    check(instance, root)
                    engine.assert_called_with(root, "verified", INSTALL["projects"](atm_seeds=opt_in))
                    pair_check.assert_called_with(extra, client=root)
                    self.assertEqual(receipt.read_bytes(), before)
                receipt.write_text(json.dumps({"native_sources": {MOD: "0" * 64}}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Unexpected Mystical Agriculture"):
                    check(instance, root)
                self.assertEqual(engine.call_count, 2)

    def test_fresh_installer_stages_stock_before_selecting_the_requested_engine(self):
        install = INSTALL["install"]
        stock = {key: pin["sha256"] for key, pin in INSTALL["projects"]().items()}
        for opt_in in (False, True):
            with self.subTest(opt_in=opt_in), TemporaryDirectory() as temporary:
                folder = Path(temporary).resolve()
                home, build = folder / "instance", folder / "engine"
                home.mkdir()
                selected = {"name": "Existing profile", "id": "previous", "selected": True,
                            "home": str(folder / "previous")}
                instance = {"name": INSTALL["NAME"], "id": "new", "home": str(home), "selected": False}
                rows = [selected]

                def query(group, op, *args):
                    self.assertEqual(group, "instance")
                    if op == "list":
                        return rows.copy()
                    if op == "create":
                        rows.append(instance)
                        return instance
                    self.assertEqual((op, args), ("version", ("new", build.name)))
                    instance["version"] = build.name

                def stage(root, sdk, *, outlands):
                    self.assertTrue(outlands)
                    (root / "client").mkdir(parents=True)
                    return {"native_sources": stock.copy()}

                patches = Mock()
                expected = INSTALL["projects"](atm_seeds=opt_in)

                def finish(stage, engine, resources, cache, reuse):
                    self.assertEqual(engine, build)
                    if opt_in:
                        patches.assert_called_once_with(stage, {"native_sources": stock})
                    else:
                        patches.assert_not_called()

                def publish(stage, destination, verify):
                    icons = INSTALL["tool"]("infinity-icons")
                    self.assertEqual((stage / "client/resourcepacks" / icons["NAME"]).read_bytes(), icons["load"]())
                    self.assertFalse((stage / "server/resourcepacks").exists())

                launcher = Mock()
                launcher.query.side_effect = query
                reuse_engine = Mock(return_value=build)
                args = PARSE(["--workshop", "--trust-native-code", "--reuse-structures", str(folder),
                              *(["--atm-seeds"] if opt_in else [])])
                with patch.dict("os.environ", {"INFINITY_CACHE": str(folder)}), patch.dict(install.__globals__, {
                    "prepared_resources": lambda _: folder,
                    "sdk_files": lambda *_: folder,
                    "consent": lambda _: True,
                    "reuse_engine": reuse_engine,
                    "stage_atm_seeds": patches,
                    "STAGE": {"stage": stage},
                    "PAIR": PAIR | {"verified_structures": Mock()},
                    "finish": finish,
                    "publish": publish,
                }):
                    self.assertEqual(install(launcher, folder, args), instance)
                reuse_engine.assert_called_once_with(folder, expected)
                launcher.build.assert_not_called()


class WorkshopSeedPatchTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.stage = root / "stage"
        project = self.stage / "native-source" / MOD
        self.runtime = project / SEEDS["RUNTIME"]
        self.runtime.parent.mkdir(parents=True)
        self.original = root / "stock.rs"
        self.original.write_bytes(SEEDS["BEFORE"])
        self.runtime.hardlink_to(self.original)
        after = root / "candidate" / SEEDS["RUNTIME"]
        after.parent.mkdir(parents=True)
        after.write_bytes(SEEDS["AFTER"])
        self.stock, self.candidate = (SEEDS["SOURCE_HASH"](folder) for folder in (project, root / "candidate"))
        self.receipt = {"target": "client", "native_sources": {MOD: self.stock, "other": "unchanged"}}
        self.path = self.stage / "combined.json"
        self.path.write_text(json.dumps(self.receipt), encoding="utf-8")

    def update(self, candidate):
        stage = INSTALL["stage_atm_seeds"]
        digests = {"STOCK": self.stock, "CANDIDATE": candidate}
        with (
            patch.dict(SEEDS["patch_project"].__globals__, digests),
            patch.dict(stage.__globals__, {"SEEDS": SEEDS | digests}),
        ):
            stage(self.stage, self.receipt)

    def test_verified_patch_detaches_original_link_and_updates_receipt(self):
        self.update(self.candidate)
        self.assertEqual(self.original.read_bytes(), SEEDS["BEFORE"])
        self.assertEqual(self.runtime.read_bytes(), SEEDS["AFTER"])
        self.assertFalse(self.runtime.samefile(self.original))
        self.assertEqual(json.loads(self.path.read_bytes()),
                         self.receipt | {"native_sources": {MOD: self.candidate, "other": "unchanged"}})
        with self.assertRaisesRegex(ValueError, "original Workshop source receipt"):
            self.update(self.candidate)

    def test_bad_candidate_keeps_original_link_and_receipt(self):
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            self.update("0" * 64)
        self.assertTrue(self.runtime.samefile(self.original))
        self.assertEqual(self.path.read_bytes(), before)
