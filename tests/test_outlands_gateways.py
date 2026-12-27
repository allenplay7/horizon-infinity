"""Check paired End gateway stalls and crawl crossings from offline captures."""

from pathlib import Path
import unittest

from test_outlands_end_trip import saved_state
from test_outlands_travel import EVIDENCE, TESTS, live_state, read


RECEIPT = read(TESTS / "outlands-gateways.json")
LAYOUT = RECEIPT["layout"]
PEARL = "minecraft:ender_pearl"
UNLOADED = "That position is not loaded"
NO_PEARL = "No entity was found"
NO_FORCED = "No force loaded chunks were found in minecraft:the_end"


def coordinates(response, prefix, cast):
    values = response.split(prefix, 1)[1].split("]", 1)[0]
    return [cast(value.strip().removesuffix("d")) for value in values.split(",")]


class OutlandsGatewaysTests(unittest.TestCase):
    def test_build_and_pearl_budget_match_the_end_trial(self):
        travel = read(TESTS / "outlands-travel.json")
        for key in ("edition", "horizon", "archives", "versions"):
            self.assertEqual(RECEIPT[key], travel[key])
        end_trip = read(TESTS / "outlands-end-trip.json")
        self.assertEqual(LAYOUT["inner"], end_trip["dragon_victory"]["saved_podium"]["gateway"])
        outbound = RECEIPT["outbound"]["pearls_by_guest"]
        self.assertEqual([counts[0] for counts in outbound], [5, 6])
        self.assertEqual([counts[-1] for counts in outbound], [4, 5])
        self.assertEqual(RECEIPT["unprotected_return"]["pearls_by_guest"], [3, 4])
        self.assertEqual([stall["destination"] for stall in RECEIPT["stalls"]], ["inner", "outer"])

    def test_returns_start_on_the_outer_side_and_finish_on_the_inner_side(self):
        outbound = RECEIPT["outbound"]["blocks_by_guest"]
        self.assertEqual([blocks[-1] for blocks in outbound], [LAYOUT["outer_pearl_landing"]] * 2)
        for route in ("back", "rescue"):
            for start, end in RECEIPT["crossings"][route]["blocks_by_guest"]:
                self.assertGreater(abs(start[2] - end[2]), 1000)
        for blocks in RECEIPT["unprotected_return"]["blocks_by_guest"]:
            self.assertGreater(abs(blocks[0][2] - blocks[-1][2]), 1000)
            self.assertEqual(blocks[-1], [-1, 75, 94])


@unittest.skipUnless(EVIDENCE, "requires offline paired End gateway captures")
class OutlandsGatewaysFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"trip-{label}.json")

    def player(self, sample, block, crawling=None):
        state = sample["state"]
        self.assertEqual(state["dimension"], "minecraft:the_end")
        self.assertEqual(state["gamemode"], "survival")
        self.assertIsNone(sample["inventory"]["carried"])
        player = state["player"]
        self.assertEqual(player["block_pos"], block)
        if crawling is not None:
            height = LAYOUT["eye_heights"]["crawling" if crawling else "standing"]
            self.assertAlmostEqual(player["eye"][1] - player["position"][1], height, places=5)
        return player

    def test_outbound_pearl_stalls_and_shared_landing_site(self):
        data = RECEIPT["outbound"]
        for index, side in enumerate(("W", "E")):
            blocks, counts = data["blocks_by_guest"][index], data["pearls_by_guest"][index]
            for phase, block, count in zip(data["phases"], blocks, counts, strict=True):
                sample = self.capture(f"{side}-gate-{phase}")
                player = self.player(sample, block, crawling=False)
                self.assertEqual(sample["inventory"]["counts"][PEARL], count)
                if phase == "entry":
                    self.assertIn(("resistance", 4), [(row["id"], row["amplifier"]) for row in player["effects"]])
            throw = self.capture(f"{side}-pearl-outer")
            self.assertTrue(throw["result"]["ok"])
            self.assertEqual(throw["state"]["ticks"] - throw["before"]["ticks"], data["capture_ticks_after_throw"][index])
            self.assertEqual(throw["inv"]["counts"][PEARL], counts[1])
            self.assertEqual(throw["inventory"]["counts"][PEARL], counts[-1])
            self.assertEqual(throw["state"]["player"]["block_pos"], blocks[2 if index == 0 else -1])

    def test_repeated_stalls_leave_thrower_motionless_until_the_crawl_rescue(self):
        for index, (label, side, route) in enumerate((("return", "W", "back"), ("repeat", "E", "rescue"))):
            stall = RECEIPT["stalls"][index]
            throw = self.capture(f"{side}-pearl-{label}")
            watch = self.capture(f"{side}-watch-{label}")
            source = throw["before"]["player"]["position"]
            self.assertEqual(throw["state"]["player"]["position"], source)
            self.assertEqual(throw["state"]["ticks"] - throw["before"]["ticks"], stall["capture_ticks_after_throw"])
            self.assertEqual(throw["inventory"]["counts"][PEARL], throw["inv"]["counts"][PEARL] - 1)
            visible = stall["visible_polls"]
            fixed, unloaded = watch[:visible], watch[visible:]
            self.assertEqual(len(unloaded), stall["unloaded_polls"])
            self.assertEqual([fixed[-1]["seconds"], unloaded[0]["seconds"], unloaded[-1]["seconds"]],
                             stall["watch_seconds"])
            for row in watch:
                self.assertEqual(row["at"], source)
                self.assertEqual(coordinates(row["host"], "[", float), source)
                self.assertEqual(row["forced"], NO_FORCED)
            for row in fixed:
                self.assertEqual(coordinates(row["pearl"], "[", float), stall["pearl_position"])
                self.assertEqual(row["target"], fixed[0]["target"])
            origin = LAYOUT["outer" if stall["destination"] == "inner" else "inner"]
            self.assertEqual(coordinates(fixed[0]["target"], "exit_portal: [I; ", int), origin)
            for row in unloaded:
                self.assertEqual((row["target"], row["pearl"]), (UNLOADED, NO_PEARL))
            prefix = "crawl-back" if route == "back" else "rescue"
            start = self.capture(f"{side}-{prefix}-start")
            self.assertEqual(start["state"]["player"]["position"], source)
            self.assertEqual(start["inventory"]["counts"][PEARL], throw["inventory"]["counts"][PEARL])

        for side in ("W", "E"):
            ready, stalled = (self.capture(f"{side}-repeat-{phase}") for phase in ("ready", "stalled"))
            self.assertEqual(ready["state"]["player"]["position"], stalled["state"]["player"]["position"])
            self.assertEqual(ready["inventory"]["counts"][PEARL] - stalled["inventory"]["counts"][PEARL],
                             int(side == "E"))

    def test_trapdoors_change_pose_and_crawl_crossings_preserve_inventory(self):
        for label in ("E-hatch-out", "W-hatch-in", "W-hatch-repeat"):
            before, after = (self.capture(f"{label}-{phase}") for phase in ("before", "after"))
            block = before["state"]["player"]["block_pos"]
            self.player(before, block, crawling=False)
            self.player(after, block, crawling=True)
            self.assertEqual(live_state(before), live_state(after))

        for route, outcome in RECEIPT["crossings"].items():
            for index, side in enumerate(("W", "E")):
                prefix = route if route == "rescue" else f"crawl-{route}"
                start, end = (self.capture(f"{side}-{prefix}-{phase}") for phase in ("start", "end"))
                for phase, sample in enumerate((start, end)):
                    self.player(sample, outcome["blocks_by_guest"][index][phase],
                                outcome["crawling_by_guest"][index][phase])
                before, after = live_state(start), live_state(end)
                self.assertEqual(before | {"position": after["position"]}, after)

    def test_restart_keeps_gateway_links_and_player_state(self):
        links = [(LAYOUT["inner"], LAYOUT["outer"]), (LAYOUT["outer"], LAYOUT["inner"])]
        disk = self.capture("gate-split-disk")
        self.assertEqual([([row["x"], row["y"], row["z"]], row["exit_portal"]) for row in disk], links)
        self.assertTrue(all(row["id"] == "minecraft:end_gateway" for row in disk))
        for phase in ("vacant", "split", "split-stop", "rejoined", "again", "before-repeat", "repeat", "cold", "rescued"):
            state = self.capture(f"gate-{phase}")
            self.assertEqual((state["forced"], state["pearl"]), (NO_FORCED, NO_PEARL))
            for key, (_, target) in zip(("near", "far"), links, strict=True):
                unavailable = (key == "far" and phase in ("vacant", "again", "before-repeat", "repeat", "cold")
                               or key == "near" and phase == "rescued")
                if unavailable:
                    self.assertEqual(state[key], UNLOADED)
                else:
                    self.assertIn('id: "minecraft:end_gateway"', state[key])
                    self.assertEqual(coordinates(state[key], "exit_portal: [I; ", int), target)

        restart = RECEIPT["split_restart"]
        for index, side in enumerate(("W", "E")):
            before, after = (self.capture(f"{side}-{phase}") for phase in ("split-stop", "gate-steady"))
            saved = saved_state(self.capture(f"{side}-gatesave-disk"))
            self.assertEqual(live_state(before), saved)
            current = live_state(after)
            self.assertEqual(current | {"position": saved["position"]}, saved)
            self.assertEqual(len(saved["inventory"]), restart["occupied_slots_by_guest"][index])
            self.assertEqual(list(saved["xp"]), restart["xp_total_and_level_by_guest"][index])
            self.assertEqual(current["position"][1:], saved["position"][1:])
            self.assertAlmostEqual(current["position"][0] - saved["position"][0],
                                   restart["x_shift_by_guest"][index], places=3)
            for snapshot in (before, after):
                self.player(snapshot, restart["blocks_by_guest"][index], restart["crawling_by_guest"][index])

    def test_effect_free_return_preserves_health_xp_and_both_inventories(self):
        result = RECEIPT["unprotected_return"]
        for index, side in enumerate(("W", "E")):
            initial = live_state(self.capture(f"{side}-rescue-end"))
            for phase, block in zip(("plain2", "plain3", "plain4"), result["blocks_by_guest"][index], strict=True):
                sample = self.capture(f"{side}-{phase}")
                player = self.player(sample, block, crawling=True)
                self.assertEqual(player["effects"], [])
                self.assertEqual(player["health"], result["health_by_guest"][index])
                self.assertEqual(sample["inventory"]["counts"][PEARL], result["pearls_by_guest"][index])
                current = live_state(sample)
                self.assertEqual(current | {"position": initial["position"]}, initial)


if __name__ == "__main__":
    unittest.main()
