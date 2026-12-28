"""Exercise the optional Mekanism archive with the cached Workshop pair."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from test_repair_workshop import Launcher


TOOLS = Path(__file__).resolve().parents[1] / "tools"
REPAIR = runpy.run_path(str(TOOLS / "repair-workshop.py"))
INSTALL = REPAIR["WORKSHOP"]
PARSE = runpy.run_path(str(TOOLS / "install.py"))["parse_args"]
MEK = INSTALL["MEK"]
ARCHIVE = os.getenv("INFINITY_WORKSHOP_MEKANISM_ARCHIVE")
INSTANCE = os.getenv("INFINITY_WORKSHOP_INSTANCE")
VERSIONS = os.getenv("INFINITY_WORKSHOP_VERSIONS")


class MekInstallerTests(unittest.TestCase):
    def test_audit_only_counts_the_setting_for_the_reviewed_port(self):
        audit = runpy.run_path(str(TOOLS / "check-atm-defaults.py"))
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            root = home / "Workshop"
            server = root / "server"
            server.mkdir(parents=True)
            (server / "server.toml").write_text('[world]\nname = "InfinityHarvest"\n')
            receipt = root / "combined.json"
            receipt.write_text(json.dumps({"native_sources": {"mekanism": MEK["STOCK"]}}))
            self.assertIsNone(audit["upgrade_row"](home, False))
            receipt.write_text(json.dumps({"native_sources": {"mekanism": "wrong"}}))
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                audit["upgrade_row"](home, False)
            receipt.write_text(json.dumps({"native_sources": {"mekanism": MEK["CANDIDATE"]}}))
            with patch.object(audit["runpy"], "run_path", return_value=MEK | {"verify_source": lambda _: None}):
                self.assertEqual(audit["upgrade_row"](home, False), ("port default", MEK["KEY"], 16, "different"))
                MEK["seed_fallback"](server, server=True)
                self.assertEqual(audit["upgrade_row"](server, True)[-1], "match")
                world = server / "InfinityHarvest/serverconfig" / MEK["CONFIG"]
                world.parent.mkdir(parents=True)
                world.write_text('{"maxUpgradeMultiplier":12}')
                self.assertEqual(audit["upgrade_row"](server, True),
                                 (world.relative_to(server).as_posix(), MEK["KEY"], 16, "different"))

    def test_ore_alignment_requires_an_exact_reviewed_source_receipt(self):
        check = INSTALL["PAIR"]["ORE"]["check_material_sources"]
        stock = {"mekanism": MEK["STOCK"]}
        reviewed = {"mekanism": MEK["CANDIDATE"]}
        unknown = {"mekanism": "unreviewed"}
        for row in (stock, reviewed):
            check(row, row.copy())
        for actual, recorded in ((reviewed, stock), (stock, reviewed), (unknown, unknown)):
            with self.assertRaisesRegex(ValueError, "Native source hashes"):
                check(actual, recorded)

    def test_requires_explicit_workshop_and_native_trust(self):
        option = ["--mek-upgrades", "local port.hmod"]
        args = PARSE(["--workshop", "--trust-native-code", "--safe-quarry", "--atm-seeds", *option])
        self.assertEqual(args.mek_upgrades, Path(option[1]))
        self.assertTrue(args.atm_seeds and args.safe_quarry)
        for other in ([], ["--check-workshop"], ["--workshop"], ["--outlands"]):
            with self.subTest(other=other), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                PARSE([*other, *option])

    def test_option_preserves_32_projects_and_all_versions(self):
        for seeds in (False, True):
            for quarry in (False, True):
                opts = dict(atm_seeds=seeds, safe_quarry=quarry)
                base = INSTALL["projects"](**opts)
                trial = INSTALL["projects"](**opts, mek_upgrades=True)
                self.assertEqual(trial, base | {"mekanism": dict(version=base["mekanism"]["version"],
                                                                  sha256=MEK["CANDIDATE"])})
                hashes = {k: v["sha256"] for k, v in trial.items()}
                self.assertEqual(INSTALL["installed_projects"](hashes), trial)
                with self.assertRaises(ValueError):
                    INSTALL["installed_projects"](hashes | {"mekanism": "0" * 64})

    @unittest.skipUnless(ARCHIVE, "requires local reviewed package")
    def test_fresh_staging_replaces_only_mekanism(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp).resolve()
            source = stage / "native-source/mekanism"
            source.mkdir(parents=True)
            (source / "old").write_bytes(b"old")
            record = {"native_sources": {k: p["sha256"] for k, p in INSTALL["projects"]().items()}}
            (stage / "combined.json").write_text(json.dumps(record))
            actual = INSTALL["stage_mek_upgrades"](stage, record, Path(ARCHIVE))
            self.assertEqual(actual["native_sources"], record["native_sources"] | {"mekanism": MEK["CANDIDATE"]})
            self.assertEqual(MEK["verify_source"](source), MEK["CANDIDATE"])
            self.assertEqual(actual, json.loads((stage / "combined.json").read_bytes()))


@unittest.skipUnless(ARCHIVE and INSTANCE and VERSIONS, "requires stopped Workshop and both cached engines")
class MekRepairIntegrationTests(unittest.TestCase):
    def test_reuse_rollback_and_repeat_in_save_free_fixture(self):
        base, versions = Path(INSTANCE).resolve(), Path(VERSIONS).resolve()
        # Link immutable artifacts only. No save, runtime cache or launcher files enter the fixture.
        with tempfile.TemporaryDirectory(dir=base.parents[2]) as temp:
            home = Path(temp).resolve()
            for name in ("horizon-mods", "resourcepacks", "saves/InfinityHarvest/datapacks",
                         "Workshop/native-source", "Workshop/server/horizon-mods",
                         "Workshop/server/InfinityHarvest/datapacks"):
                shutil.copytree(base / name, home / name, copy_function=os.link, symlinks=True)
            for name in ("options.txt", "horizon-mods.txt", "Workshop/server/horizon-mods.txt",
                         "Workshop/server/server.toml", "Workshop/combined.json", "Workshop/workshop-outlands.json"):
                shutil.copyfile(base / name, home / name)
            root = home / "Workshop"
            server = root / "server"
            launcher = Launcher(home)
            initial = INSTALL["reuse_engine"](versions, INSTALL["projects"]()).name
            launcher.rows[1]["version"] = initial
            archive = Path(ARCHIVE)
            before = {path: path.read_bytes() for path in (root / "combined.json", root / "workshop-outlands.json",
                                                            server / "server.toml")}
            pair = INSTALL["PAIR"]
            pin = pair["read"]("pack/workshop-silver.json")
            packs = pair["silver_paths"](root, home, pin)
            before.update({path: path.read_bytes() for path in packs})
            self.assertEqual({sha256(before[path]).hexdigest() for path in packs}, {pin["silver_anchors"]})
            configs = [profile / "config" / MEK["CONFIG"] for profile in (home, server)]
            project = root / "native-source/mekanism"
            original_check = INSTALL["check_home"]

            def fail_after_check(record, *args, **kwargs):
                original_check(record, *args, **kwargs)
                if record["version"] != initial:
                    self.assertEqual([p.read_bytes() for p in configs], [MEK["CONFIG_BYTES"]] * 2)
                    raise ValueError("test interruption after verification")

            repair = REPAIR["repair"]
            with patch.dict(INSTALL, check_home=fail_after_check), self.assertRaisesRegex(ValueError, "test interruption"):
                repair(launcher, versions, mek_upgrades=archive)
            self.assertEqual(launcher.rows[1]["version"], initial)
            self.assertEqual({path: path.read_bytes() for path in before}, before)
            self.assertFalse(any(p.exists() for p in configs))
            self.assertEqual(REPAIR["CHECK"]["source_hash"](project), MEK["STOCK"])
            override = server / "InfinityHarvest/serverconfig" / MEK["CONFIG"]
            override.parent.mkdir(parents=True)
            override.write_bytes(b'{"maxUpgradeMultiplier":9}')
            with self.assertRaisesRegex(ValueError, "Existing Mekanism multiplier"):
                repair(launcher, versions, mek_upgrades=archive)
            self.assertFalse(any(p.exists() for p in configs))
            self.assertEqual(override.read_bytes(), b'{"maxUpgradeMultiplier":9}')
            override.unlink()
            installed, changed = repair(launcher, versions, mek_upgrades=archive)
            self.assertTrue(changed)
            self.assertNotEqual(installed["version"], initial)
            self.assertEqual({sha256(path.read_bytes()).hexdigest() for path in packs}, {pin["sha256"]})
            self.assertEqual(MEK["verify_source"](project), MEK["CANDIDATE"])
            self.assertEqual([p.read_bytes() for p in configs], [MEK["CONFIG_BYTES"]] * 2)
            runpy.run_path(str(TOOLS / "workshop-update-lock.py"))["main"]([str(home), "--mek-upgrades"])
            ore = INSTALL["PAIR"]["ORE"]
            miner, = (home / "horizon-mods").glob("infinity_nexus_miner-*.hmod")
            with ZipFile(miner) as package:
                ore["MATERIALS"]["verify_materials"](ore["SourceContents"](project), package)
            row = runpy.run_path(str(TOOLS / "check-atm-defaults.py"))["upgrade_row"]
            for profile, dedicated in ((home, False), (server, True)):
                self.assertEqual(row(profile, dedicated), ("config/mekanism/upgrades.json", MEK["KEY"], 16, "match"))
            self.assertEqual(repair(launcher, versions), (installed, False))
            self.assertEqual(repair(launcher, versions, mek_upgrades=archive), (installed, False))
            self.assertTrue(launcher.rows[0]["selected"])
            self.assertEqual(launcher.builds, 0)
