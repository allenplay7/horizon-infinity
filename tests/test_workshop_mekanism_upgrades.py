"""Check Enrichment Chamber upgrades before, during and after the ATM10 settings trial."""

from decimal import Decimal
import json
from math import ceil, floor
from pathlib import PureWindowsPath
import re
import unittest

from test_workshop_core_pair import CAPTURES, ROOT, TESTS, block_data, capture


REPORT = json.loads((TESTS / "workshop-mekanism-upgrades.json").read_bytes(), parse_float=Decimal)
BASE = REPORT["base"]
TRIAL = REPORT["trial"]
CASES = REPORT["chambers"]
CHAMBER = "mekanism:enrichment_chamber"
PROCESS = "mekanism_process"
# The online printer truncates this byte array. The stopped saves have its full contents.
TRUNCATED_PROCESS = re.compile(r"\bmekanism_process: \[B;(?: -?\d+b,)+<\.\.\.>\], ")


def ledger(joules_per_tick, ticks):
    fifths = 2 * joules_per_tick * ticks
    spent_fe = (fifths + 4) // 5
    return spent_fe, spent_fe * 5 - fifths


def upgrade_model(case, multiplier):
    speed = Decimal(case["speed"]) / 8
    energy = Decimal(case["energy"]) / 8
    multiplier = Decimal(multiplier)
    ticks = max(1, floor(BASE["ticks"] * multiplier ** -speed))
    joules_per_tick = ceil(BASE["joules_per_tick"] * multiplier ** (2 * speed - energy))
    capacity_joules = floor(BASE["capacity_joules"] * multiplier ** energy)
    return ticks, joules_per_tick, floor(capacity_joules / BASE["joules_per_fe"])


def items(slot, item, count):
    return [{"Slot": slot, "id": item, "count": count}]


def upgrades(case, *kinds):
    return {kind: case[kind] for kind in kinds if case[kind]}


def live(stage, prefix="mek"):
    frame = capture(f"{prefix}-{stage}")
    clock = re.fullmatch(r"The game time is (\d+) tick\(s\)", frame["time"])
    if clock is None:
        raise ValueError(f"Invalid game time in {stage}")
    return int(clock[1]), [block_data(TRUNCATED_PROCESS.sub("", line)) for line in frame["blocks"]]


class WorkshopMekanismUpgradeReceiptTests(unittest.TestCase):
    def test_multiplier_trial_energy_balance(self):
        trial = REPORT["workshop_trial"]
        self.assertEqual(trial["maxUpgradeMultiplier"], REPORT["atm10_calculated"]["multiplier"])
        for index, case in enumerate(CASES):
            ticks, cost, capacity = upgrade_model(case, trial["maxUpgradeMultiplier"])
            self.assertEqual((trial["ticks"][index], trial["capacity_fe"][index]), (ticks, capacity))
            prior = trial["starting_credit_fifths_of_fe"][index]
            self.assertEqual(prior, case["stock"]["credit_fifths_of_fe"])
            self.assertEqual(prior + trial["spent_fe"][index] * 5,
                             2 * ticks * cost + trial["ending_credit_fifths_of_fe"][index])

    def test_stock_pin(self):
        target = json.loads((ROOT / "pack/workshop.json").read_bytes())["target"]
        pin = json.loads((ROOT / "pack/native.lock.json").read_bytes())["mekanism"]
        self.assertEqual((REPORT["game"], REPORT["nightly"]), (target["game"], target["horizon"][:7]))
        self.assertEqual((REPORT["mekanism"], REPORT["native_sha256"]), (pin["version"], pin["sha256"]))

    def test_exact_stock_and_atm10_upgrade_math(self):
        self.assertEqual([(case["speed"], case["energy"]) for case in CASES], [(0, 0), (1, 0), (1, 1), (8, 8)])
        self.assertEqual((REPORT["stock_multiplier"], REPORT["atm10_calculated"]["multiplier"]), (10, 16))
        self.assertEqual(BASE["joules_per_fe"], Decimal("2.5"))
        for case in CASES:
            with self.subTest(position=case["position"]):
                ticks, joules, capacity = upgrade_model(case, REPORT["stock_multiplier"])
                spent, credit = ledger(joules, ticks)
                self.assertEqual(case["stock"], {
                    "ticks": ticks, "joules_per_tick": joules, "capacity_fe": capacity,
                    "spent_fe": spent, "credit_fifths_of_fe": credit,
                })
                ticks, joules, capacity = upgrade_model(case, REPORT["atm10_calculated"]["multiplier"])
                self.assertEqual(case["atm10_calculated"], {
                    "ticks": ticks, "joules_per_tick": joules, "capacity_whole_fe_equivalent": capacity,
                    "energy_fe_equivalent": ticks * joules / BASE["joules_per_fe"],
                })


@unittest.skipUnless(CAPTURES, "requires private Workshop Core trial snapshots")
class WorkshopMekanismUpgradeFixtureTests(unittest.TestCase):
    def assert_chambers(self, rows):
        self.assertEqual([row["id"] for row in rows], [CHAMBER] * len(CASES))
        self.assertEqual([[row[key] for key in ("x", "y", "z")] for row in rows],
                         [case["position"] for case in CASES])

    def assert_run(self, rows, active_ticks, *, fully_charged):
        self.assert_chambers(rows)
        for row, case in zip(rows, CASES, strict=True):
            with self.subTest(position=case["position"], active_ticks=active_ticks, fully_charged=fully_charged):
                stock = case["stock"]
                finished = active_ticks >= stock["ticks"]
                spent, credit = ledger(stock["joules_per_tick"], min(active_ticks, stock["ticks"]))
                charge = stock["spent_fe"] if fully_charged else ledger(
                    stock["joules_per_tick"], TRIAL["active_ticks_before_starvation"]
                )[0]
                self.assertEqual(row["energy"], charge - spent)
                self.assertEqual(row.get("mekanism_prepaid_energy", 0), credit)
                self.assertEqual(row.get("mekanism_upgrades", {}), upgrades(case, "speed", "energy"))
                side = "output" if finished else "input"
                self.assertEqual(row["Items"], items(TRIAL[f"{side}_slot"], TRIAL[side], TRIAL[f"{side}_count"]))
                signature = {
                    "components": {}, "item": TRIAL["output"],
                    "input_count": TRIAL["input_count"], "count": TRIAL["output_count"],
                } if 0 < active_ticks < stock["ticks"] else None
                self.assertEqual(row.get("mekanism_enriching_signature"), signature)

    def assert_disk(self, stage, visible, progress, recipe, prefix="mek"):
        disk = capture(f"{prefix}-{stage}-disk")
        self.assert_chambers(disk)
        for row, online in zip(disk, visible, strict=True):
            process = row[PROCESS]
            self.assertEqual((process["machine"], process["version"]), (CHAMBER, 1))
            self.assertEqual((process["progress"], process["recipe"]), (progress, recipe))
            self.assertEqual({key: value for key, value in row.items() if key != PROCESS}, online)

    def test_upgrade_install_and_capacity_clamp(self):
        start, pending, accepted, installed, capped = (
            live(stage) for stage in ("speed-start", "speed-20", "speed-21", "installed", "capacity")
        )
        wait = TRIAL["speed_wait_ticks"]
        self.assertEqual([time - start[0] for time, _ in (start, pending, accepted, installed, capped)],
                         [0, wait, wait + 1, 2 * (wait + 1), 2 * (wait + 1) + 1])
        for (time, rows), queued, kinds in (
            (start, True, ()), (pending, True, ()), (accepted, False, ("speed",)),
            (installed, False, ("speed", "energy")), (capped, False, ("speed", "energy")),
        ):
            self.assert_chambers(rows)
            for row, case in zip(rows, CASES, strict=True):
                with self.subTest(ticks_after_start=time - start[0], position=case["position"]):
                    speed = case["speed"] if queued else 0
                    stack = items(3, "mekanism:upgrade_speed", speed) if speed else []
                    self.assertEqual(row.get("Items", []), stack)
                    self.assertEqual(row.get("mekanism_upgrades", {}), upgrades(case, *kinds))
                    self.assertEqual(row.get("mekanism_upgrade_ticks", 0),
                                     wait if speed and time == pending[0] else 0)
                    self.assertEqual(row.get("mekanism_prepaid_energy", 0), 0)
                    capacity = case["stock"]["capacity_fe"]
                    self.assertGreater(TRIAL["capacity_probe_fe"], capacity)
                    self.assertEqual(row["energy"], capacity if time == capped[0] else 0)
        self.assertEqual(live("charged")[0], capped[0])

    def test_starvation_restart_and_completion_boundaries(self):
        charged, paused, starved, resumed, restored = (
            live(stage) for stage in ("charged", "paused", "starved", "resumed", "restored-power")
        )
        active = TRIAL["active_ticks_before_starvation"]
        self.assertEqual(paused[0] - charged[0], active)
        self.assertEqual(starved[0] - paused[0], TRIAL["starved_ticks"])
        self.assertGreater(resumed[0], starved[0])
        self.assertGreaterEqual(restored[0], resumed[0])
        self.assert_run(charged[1], 0, fully_charged=False)
        self.assert_run(paused[1], active, fully_charged=False)
        self.assertEqual(paused[1], starved[1])
        self.assertEqual(starved[1], resumed[1])
        self.assert_disk("paused", resumed[1], active, TRIAL["recipe"])
        self.assert_run(restored[1], active, fully_charged=True)

        finish_ticks = sorted({case["stock"]["ticks"] for case in CASES})
        for ticks in finish_ticks:
            for boundary in (ticks - 1, ticks):
                time, rows = live(f"t{boundary}")
                self.assertEqual(time - restored[0], boundary - active)
                self.assert_run(rows, boundary, fully_charged=True)

        time, bench = live("bench")
        self.assertEqual(time - restored[0], finish_ticks[-1] - active + TRIAL["ticks_after_all_finished"])
        self.assert_run(bench, finish_ticks[-1] + TRIAL["ticks_after_all_finished"], fully_charged=True)
        self.assert_disk("final", bench, 0, None)

    def test_multiplier_16_reuses_existing_chambers(self):
        # The second order starts with two dust and the fractional credits
        # from the stock order. Removing the old credits would overcharge.
        start_time, start = live("initial", "mek16")
        self.assertEqual(start, live("bench")[1])
        cap_time, caps = live("cap", "mek16")
        self.assertEqual(cap_time, start_time + 1)
        for cap, case in zip(caps, CASES, strict=True):
            self.assertEqual(cap["energy"], upgrade_model(case, 16)[2])

        def check(stage, active, budget):
            time, rows = live(stage, "mek16")
            self.assert_chambers(rows)
            for row, case in zip(rows, CASES, strict=True):
                ticks, cost, _ = upgrade_model(case, 16)
                prior = case["stock"]["credit_fifths_of_fe"]
                used = min(active, ticks) * cost * 2 - prior
                paid = (used + 4) // 5
                available = (min(budget, ticks) * cost * 2 - prior + 4) // 5
                self.assertEqual(row["energy"], available - paid)
                self.assertEqual(row.get("mekanism_prepaid_energy", 0), paid * 5 - used)
                self.assertEqual(row.get("mekanism_upgrades", {}), upgrades(case, "speed", "energy"))
                before = items(0, TRIAL["input"], 1) + items(1, TRIAL["output"], 2)
                self.assertEqual(row["Items"], before if active < ticks else items(1, TRIAL["output"], 4))
            return time, rows

        begin, _ = check("powered", 0, 7)
        pause, stopped = check("paused", 7, 7)
        idle, waiting = check("starved", 7, 7)
        resumed, restored = check("resumed", 7, 7)
        self.assertEqual((pause - begin, idle - pause), (7, 10))
        self.assertGreater(resumed, idle)
        self.assertEqual(stopped, waiting)
        self.assertEqual(waiting, restored)
        self.assert_disk("paused", restored, 7, TRIAL["recipe"], "mek16")
        powered, _ = check("refilled", 7, 200)
        for t in (11, 12, 140, 141, 199, 200):
            time, rows = check(f"t{t}", t, 200)
            self.assertEqual(time - powered, t - 7)
        self.assert_disk("final", rows, 0, None, "mek16")

    def test_guest_and_rollback(self):
        final = live("t200", "mek16")[1]
        self.assertEqual(live("after-guest", "mek16")[1], final)
        self.assertEqual(live("back")[1], final)
        self.assertEqual(live("back-empty")[1], final)
        self.assert_disk("restored", final, 0, None, "mek16")
        self.assertEqual([row["energy"] for row in live("back-cap")[1]],
                         [case["stock"]["capacity_fe"] for case in CASES])
        self.assertEqual(capture("mek16-setting"), {"maxUpgradeMultiplier": 16})
        self.assertEqual(PureWindowsPath(capture("mek-active")["engine"]).name,
                         "native-0342a42-318a7bcc4b3a")
        report = REPORT["workshop_trial"]
        hashes = json.loads((CAPTURES.parent / "mek-trial/source.json").read_bytes())
        self.assertEqual(len(hashes), 33)
        self.assertEqual(hashes["mekanism"], report["launcher_source_sha256"])
        self.assertEqual((CAPTURES / "mek16.log").read_bytes().count(b"joined the game"), 1)
        for name in ("ticks1", "ticks8", "capacity8"):
            self.assertTrue((CAPTURES / f"mek16-{name}.png").read_bytes().startswith(b"\x89PNG"))

    def test_bench_cleanup(self):
        clean = capture("mek-clean")
        self.assertIn("The game is running normally\nTarget tick rate: 20.0 per second.", clean["tick"])
        self.assertIn("is not marked for force loading", clean["forced"])
        self.assertEqual(clean["ground"], "No entity was found")
        self.assertEqual(clean["cart"], "No entity was found")


if __name__ == "__main__":
    unittest.main()
