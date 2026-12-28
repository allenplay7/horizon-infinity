"""Check the packaged Mekanism trial on the existing Workshop server."""
import json
import re
import unittest

from test_workshop_core_pair import CAPTURES, TESTS, block_data, capture
from test_workshop_mekanism_upgrades import TRUNCATED_PROCESS, items, live


REPORT = json.loads((TESTS / "workshop-mekanism-upgrades.json").read_bytes())
ARCHIVE = REPORT["archive_trial"]


class ArchiveBalanceTests(unittest.TestCase):
    def test_combined_output_and_energy(self):
        first = REPORT["workshop_trial"]
        factory, crystal = ARCHIVE["factory"], ARCHIVE["crystallizer"]
        self.assertEqual(ARCHIVE["maxUpgradeMultiplier"], REPORT["atm10_calculated"]["multiplier"])
        self.assertEqual(ARCHIVE["chamber_ticks"], first["ticks"])
        self.assertEqual(factory["recipe"], REPORT["trial"]["recipe"])
        self.assertEqual(factory["dust"], factory["lanes"] * REPORT["trial"]["output_count"])
        chamber_dust = len(REPORT["chambers"]) * (first["saved_dust_per_chamber"] + REPORT["trial"]["output_count"])
        self.assertEqual(ARCHIVE["saved_dust_total"], chamber_dust + factory["dust"])
        for machine, joules in ((factory, factory["lanes"] * factory["joules_per_tick_per_lane"]),
                                (crystal, crystal["joules_per_tick"])):
            self.assertEqual(machine["ticks"], first["ticks"][1])
            used = machine["ticks"] * joules * 2
            self.assertEqual(machine["spent_fe"], (used + 4) // 5)
            self.assertEqual(machine["credit_fifths_of_fe"], machine["spent_fe"] * 5 - used)


def read(stage):
    frame = capture("package-" + stage)
    return [block_data(TRUNCATED_PROCESS.sub("", b)) for b in frame["blocks"]]


@unittest.skipUnless(CAPTURES, "requires Workshop server captures")
class PackagedUpgradeTests(unittest.TestCase):
    def test_build_sources_and_setting(self):
        actual = json.loads((CAPTURES.parent / "mek-trial/archive.json").read_bytes())
        self.assertEqual(actual["sha256"], REPORT["workshop_trial"]["standalone_archive_sha256"])
        baseline, updated = [json.loads((CAPTURES.parent / "mek-trial" / name).read_bytes())
                             for name in ("source.json", "final-source.json")]
        self.assertEqual(actual["source_sha256"], ARCHIVE["source_sha256"])
        self.assertEqual(len(updated), 33)
        self.assertEqual(updated, {**baseline, "mekanism": actual["source_sha256"]})
        self.assertEqual(capture("package-setting"), {"maxUpgradeMultiplier": 16})

    def test_chambers_factory_and_crystallizer(self):
        start = read("ready")
        self.assertEqual(start[:4], live("back-empty")[1])
        factory, crystal = start[4:]
        self.assertEqual(factory["id"], "mekanism:basic_enriching_factory")
        self.assertEqual(crystal["id"], "mekanism:chemical_crystallizer")
        self.assertEqual(factory["mekanism_upgrades"], {"speed": 1, "energy": 1})
        self.assertEqual(crystal["mekanism_upgrades"], {"speed": 1})
        # A raw NBT write bypasses the input limit of the idle crystallizer.
        self.assertEqual([m["energy"] for m in read("cap")],
                         [8000, 8000, 11313, 128000, 16970, 150000])
        paused = read("paused")
        self.assertEqual(paused, read("starved"))
        self.assertEqual(paused, read("resumed"))
        self.assertEqual([m["energy"] for m in paused], [0] * 6)
        for lane in range(3):
            work = paused[4][f"mekanism_factory_lane_{lane}"]
            self.assertEqual(work["ticks"], 7)
            self.assertEqual(work["recipe"], ARCHIVE["factory"]["recipe"])
        self.assertEqual(paused[5]["mekanism_crystallizer_work"], ARCHIVE["crystallizer"]["recipe"])
        self.assertEqual(paused[5]["mekanism_crystallizer_progress"], 7)
        self.assertEqual(paused[5]["mekanism_crystallizer_input"], {"id": "mekanism:brine", "amount": 15})

        at = int(re.search(r"\d+", capture("package-refilled")["time"])[0])
        for t in (11, 12, 140, 141, 199, 200):
            stage = f"t{t}"
            self.assertEqual(int(re.search(r"\d+", capture("package-" + stage)["time"])[0]) - at, t - 7)
            rows = read(stage)
            for row, initial, joules, ticks in zip(rows, start, (50, 100, 71, 800, 213, 800),
                                                   (200, 141, 141, 12, 141, 141), strict=True):
                prior = initial.get("mekanism_prepaid_energy", 0)
                total = (2 * joules * ticks - prior + 4) // 5
                used = 2 * joules * min(ticks, t) - prior
                paid = (used + 4) // 5
                self.assertEqual(row["energy"], total - paid)
                self.assertEqual(row.get("mekanism_prepaid_energy", 0), paid * 5 - used)
            for chamber, finish in zip(rows[:4], (200, 141, 141, 12), strict=True):
                pending = items(0, "minecraft:iron_ore", 1) + items(1, "mekanism:dust_iron", 4)
                self.assertEqual(chamber["Items"], pending if t < finish else items(1, "mekanism:dust_iron", 6))
            if t >= 141:
                self.assertEqual(rows[4]["Items"], [{"Slot": i, "count": 2, "id": "mekanism:dust_iron"}
                                                    for i in (2, 4, 6)])
                self.assertEqual(rows[5]["Items"], items(1, "mekanism:salt", 1))
                self.assertNotIn("mekanism_crystallizer_input", rows[5])
            else:
                self.assertEqual(rows[4]["Items"], [{"Slot": i, "count": 1, "id": "minecraft:iron_ore"}
                                                    for i in (1, 3, 5)])
                self.assertFalse(rows[5].get("Items"))
                self.assertEqual(rows[5]["mekanism_crystallizer_input"]["amount"], 15)
        for stage in ("paused", "final"):
            disk = capture("package-" + stage + "-disk")
            visible = paused if stage == "paused" else rows
            for saved, online in zip(disk, visible, strict=True):
                self.assertEqual({k: v for k, v in saved.items() if k != "mekanism_process"}, online)

    def test_ordinary_redstone_stops_at_crystallizer_capacity(self):
        finished = read("t200")
        for n in (15, 16, 24):
            rows = read(f"dust{n}")
            self.assertEqual(rows[:-1], finished[:-1])
            consumed = min(n, 16)
            self.assertEqual(rows[-1]["energy"], min(n * 4000, ARCHIVE["crystallizer"]["redstone_capacity_fe"]))
            self.assertEqual(rows[-1]["Items"], items(1, "mekanism:salt", 1)
                             + items(2, "minecraft:redstone", 17 - consumed))
        self.assertEqual(read("clean"), finished)
        status = capture("package-normal")
        self.assertIn("running normally", status["tick"])
        self.assertIn("not marked", status["forced"])

    def test_back_on_stock(self):
        self.assertEqual(capture("mek-package-rollback")["blocks"], capture("package-t200")["blocks"])
        self.assertEqual(capture("package-stock-disk"), capture("package-final-disk"))
