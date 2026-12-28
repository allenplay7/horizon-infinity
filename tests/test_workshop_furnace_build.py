"""Check the server-only furnace experiment against the Workshop install pins."""

from hashlib import sha256
import json
import tomllib
import unittest
from zipfile import ZipFile

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, capture
from test_workshop_furnace_xp import BATCHES, REPORT, RUNS, SNOW
from test_workshop_mining_sources import LEGACY_PINS, PINS, PREP

BASE = json.loads((TESTS / "workshop-mining-history.json").read_bytes())["autopickup"]
CANDIDATE = REPORT["autopickup"]
CLUMPS = json.loads((TESTS / "workshop-mining-owners.json").read_bytes())["clumps"]
PATCH = ROOT / "integrations/autopickup/furnace-xp.patch"


class FurnaceVersionTests(unittest.TestCase):
    def test_matrix_includes_same_tick_survival_breaks_with_and_without_clumps(self):
        self.assertEqual({(batch["version"], batch["clumps"]) for batch in BATCHES.values()},
                         {(archive["version"], enabled) for archive in (BASE, CANDIDATE) for enabled in (True, False)})
        previous = None
        for group, batch in BATCHES.items():
            if previous is not None:
                self.assertEqual(previous, batch["start"])
            previous = batch["finish"]
            snow = [row for name, row in RUNS.items()
                    if name.startswith(group + "-") and row["block"] == SNOW and not row["creative"]
                    and row["ticks"][1] == row["ticks"][0] + 1]
            self.assertTrue(snow)
            if batch["version"] == BASE["version"]:
                self.assertIn([4, 0], [row["gain"] for row in snow])
            else:
                for name, row in RUNS.items():
                    if name.startswith(group + "-"):
                        self.assertEqual(row["gain"], [0, 4], name)

    def test_trial_uses_the_reviewed_furnace_fix(self):
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), REPORT["patch"])
        self.assertEqual(CANDIDATE["version"], "1.4.21+infinity.4")
        self.assertIn(f'+version = "{CANDIDATE["version"]}"', PATCH.read_text(encoding="utf8"))
        self.assertEqual(PINS["autopickup"]["version"], CANDIDATE["version"])
        self.assertEqual(LEGACY_PINS["autopickup"]["version"], "1.4.21+infinity.2")
        for field in ("sha256", "source_sha256"):
            self.assertRegex(CANDIDATE[field], r"^[0-9a-f]{64}$")
            self.assertEqual(CANDIDATE[field], PINS["autopickup"][field])
            self.assertNotIn(CANDIDATE[field], (LEGACY_PINS["autopickup"][field], BASE[field]))


@unittest.skipUnless(CAPTURES, "requires the private Workshop profiles")
class FurnaceArchiveTests(unittest.TestCase):
    def test_archive_is_the_checked_experiment(self):
        path = CAPTURES.parent / "pickup4.hmod"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), CANDIDATE["sha256"])
        with ZipFile(path) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
            self.assertEqual((manifest["id"], manifest["side"], manifest["version"]),
                             ("autopickup", "server", CANDIDATE["version"]))
            self.assertIn(b'"hook:furnace_extract"', archive.read("uses.json"))
            sources = ((name, archive.read(name)) for name in archive.namelist() if name not in ("mod.wasm", "uses.json"))
            self.assertEqual(PREP["source_digest"](sources), CANDIDATE["source_sha256"])
        self.assertEqual(sha256(PREP["package"]("autopickup", path, None)).hexdigest(), CANDIDATE["sha256"])

    def test_host_and_both_guests_used_the_expected_clumps_setting(self):
        path = "west/Workshop/server/"
        for prefix, batch in BATCHES.items():
            candidate = batch["version"] == CANDIDATE["version"]
            host = CANDIDATE if candidate else BASE
            switches = "furnoff3"
            if batch["clumps"]:
                switches = "furnon4" if candidate else "harvest3"
            files = {name.replace("\\", "/"): digest for name, digest in capture(switches + "-expected").items()}
            for root in ("west/", "east/", path):
                self.assertEqual(files[root + "horizon-mods/clumps.hmod"], CLUMPS)
                if batch["clumps"] or not candidate:
                    self.assertEqual(files[root + "horizon-mods/autopickup-horizon-1.4.21.hmod"], host["sha256"])
            flags = files[path + "horizon-mods.txt"]
            self.assertEqual(flags, REPORT["flags"]["on" if batch["clumps"] else "off"])
            if prefix == "on":
                continue
            actual = capture("furn-" + prefix + "-pins")
            self.assertEqual(actual["host"]["autopickup"], host["sha256"])
            self.assertEqual(actual["host"]["flags"], flags)
            self.assertEqual(set(actual), {"host", "west", "east"})
            for pin in actual.values():
                self.assertEqual(pin["clumps"], batch["clumps"])
                self.assertEqual(pin["clumps_sha"], CLUMPS)
