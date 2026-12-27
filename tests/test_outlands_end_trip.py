"""Check the paired End expedition against its isolated captures."""

from ast import literal_eval
from collections import Counter
import json
from pathlib import Path
import runpy
import unittest

from test_outlands_travel import EVIDENCE, TESTS, live_state, read


RECEIPT = read(TESTS / "outlands-end-trip.json")
BOTTLE, BREATH, SHELL = RECEIPT["inventory_order"]


def end_items(inventory):
    return [inventory["counts"].get(item, 0) for item in (BOTTLE, BREATH, SHELL)]


def cloud_number(sample, key, cast=int):
    return cast(sample[key].rsplit(": ", 1)[1].removesuffix("f"))


def saved_state(disk):
    return {
        "dimension": disk["Dimension"],
        "position": disk["Pos"],
        "xp": (disk["XpTotal"], disk["XpLevel"]),
        "health": disk["Health"],
        "inventory": {row["Slot"]: (row["id"], row["count"], row.get("components", {}))
                      for row in disk["Inventory"]},
    }


class OutlandsEndTripTests(unittest.TestCase):
    def test_same_paired_build_and_current_milestone(self):
        nether = read(TESTS / "outlands-travel.json")
        for key in ("edition", "horizon", "versions"):
            self.assertEqual(RECEIPT[key], nether[key])
        chapters = read(TESTS.parent / "progression" / "chapters.json")["chapters"]
        milestone = RECEIPT["milestone"]
        goal = next(goal for chapter in chapters for goal in chapter["goals"]
                    if "infinity_expedition:" + goal["id"] == milestone["id"])
        self.assertEqual(goal["items"], [BREATH, SHELL])
        self.assertEqual(goal["xp"], milestone["xp_reward"])

    def test_both_guests_completed_and_kept_their_end_samples(self):
        phase = RECEIPT["checkpoints"].index
        portal = RECEIPT["portal"]
        self.assertEqual((portal["filled_frames"], portal["portal_blocks"]), ([0, 12, 12], [0, 9, 9]))
        self.assertEqual(portal["eyes_held"], [12, 0, 0])
        self.assertEqual(sum(guest["shulker_kills"] for guest in RECEIPT["guests"]), 3)
        for guest in RECEIPT["guests"]:
            items, xp = guest["items"], guest["total_xp"]
            self.assertEqual(guest["entry_dimensions"][-1], "the_end")
            self.assertEqual(items[phase("bottles"):phase("city")], [[4, 0, 0], [3, 1, 0]])
            self.assertEqual(items[phase("shells"):], [[3, 1, 1]] * 3)
            self.assertGreaterEqual(xp[phase("shells")] - xp[phase("city")], RECEIPT["milestone"]["xp_reward"])
            self.assertEqual(xp[phase("shells"):], [xp[phase("shells")]] * 3)


    def test_dragon_xp_and_credits_cover_both_exits(self):
        victory = RECEIPT["dragon_victory"]
        guests = RECEIPT["guests"]
        self.assertEqual(sum(guest["dragon"]["xp_gathered"] for guest in guests), victory["xp_gathered"])
        self.assertEqual(victory["xp_gathered"], 12000)
        self.assertEqual([guest["dragon"]["kill_advancement"] for guest in guests], [False, True])
        for guest in guests:
            dragon = guest["dragon"]
            self.assertEqual(dragon["exit_states"][-1], ["overworld", "playing",
                             guest["total_xp"][-1] + dragon["xp_gathered"]])
            self.assertEqual([state[1] for state in dragon["exit_states"]].count("win"), 1)
            self.assertTrue(dragon["seen_credits"])


@unittest.skipUnless(EVIDENCE, "requires the stopped paired End travel captures")
class OutlandsEndTripFixtureTests(unittest.TestCase):
    @staticmethod
    def capture(label):
        return read(Path(EVIDENCE) / f"trip-{label}.json")

    def test_complete_frame_ring_and_separate_portal_arrivals(self):
        portal = RECEIPT["portal"]
        x, y, z = portal["center"]
        center = {(x + dx, y, z + dz) for dx in range(-1, 2) for dz in range(-1, 2)}
        for index, label in enumerate(("start", "first", "west")):
            snapshot = self.capture(f"frames-{label}")
            frames = snapshot["frames"].values()
            active = {literal_eval(pos) for pos, block in snapshot["area"].items() if block == "end_portal"}
            self.assertEqual(len(frames), portal["frames"])
            self.assertTrue(all(frame.startswith("minecraft:end_portal_frame[eye=") for frame in frames))
            self.assertEqual(sum("eye=true" in frame for frame in frames), portal["filled_frames"][index])
            self.assertEqual(len(active), portal["portal_blocks"][index])
            self.assertEqual(active, center if index else set())
            self.assertEqual(snapshot["inventory"]["counts"].get("minecraft:ender_eye", 0),
                             portal["eyes_held"][index])

        for side, guest in zip(("W", "E"), RECEIPT["guests"], strict=True):
            for phase, dimension in zip(RECEIPT["checkpoints"][:3], guest["entry_dimensions"], strict=True):
                state = self.capture(f"{side}-{phase}")["state"]
                self.assertEqual(state["dimension"], "minecraft:" + dimension)
                if dimension == "the_end":
                    self.assertEqual(state["player"]["block_pos"], portal["arrival_block"])

    def test_cloud_bottling_and_city_kills(self):
        direct = RECEIPT["breath"]["direct_cloud"]
        successes = ("W-try2", "E-try1")
        self.assertEqual(len(successes), direct["fills"])
        for label in successes:
            capture = self.capture(label)
            periods = (capture["before"], capture["after"])
            self.assertEqual([cloud_number(t, "duration") for t in periods], [direct["duration_ticks"]] * 2)
            self.assertEqual([cloud_number(t, "radius", float) for t in periods], direct["radius_before_after"])
            self.assertEqual([end_items(t["inv"]) for t in periods], [[4, 0, 0], [3, 1, 0]])
            self.assertEqual(capture["use"]["inventory_change"], {BOTTLE: -1, BREATH: 1})

        fireball = RECEIPT["breath"]["fireball_cloud"]
        self.assertEqual((fireball["attempts"], fireball["fills"]), (1, 0))
        negative = self.capture("E-fireball")
        for sample in (negative["before"], negative["after"]):
            self.assertEqual(cloud_number(sample, "duration"), fireball["duration_ticks"])
            self.assertEqual(end_items(sample["inv"]), [3, 1, 0])
        self.assertEqual(negative["use"]["inventory_change"], {})

        for labels, guest in zip((("W-shell-a",), ("E-shell-a", "E-shell-b")), RECEIPT["guests"], strict=True):
            self.assertEqual(len(labels), guest["shulker_kills"])
            shells = []
            for label in labels:
                sample = self.capture(label)
                self.assertEqual(sample["target"]["type"], "minecraft:shulker")
                self.assertTrue(sample["hits"][-1]["hit"])
                self.assertFalse(sample["hits"][-1]["alive"])
                components = sample["state"]["held"]["components"]
                self.assertEqual(json.loads(components)["minecraft:enchantments"]["minecraft:looting"], 3)
                shells.append(sample["inventory"]["counts"].get(SHELL, 0))
            self.assertEqual(shells, guest["shells_held_at_kills"])

    def test_city_restart_retains_both_advancements_and_complete_player_states(self):
        milestone = RECEIPT["milestone"]
        for side, guest in zip(("W", "E"), RECEIPT["guests"], strict=True):
            disk = self.capture(f"{side}-end-disk")
            self.assertNotIn(milestone["id"], disk["before"])
            advancement = disk["advancements"][milestone["id"]]
            self.assertTrue(advancement["done"])
            self.assertEqual(set(advancement["criteria"]), {milestone["criterion"]})
            saved = saved_state(disk)
            self.assertEqual(disk["playerGameType"], 0)
            checkpoint = guest["city_restart"]
            self.assertEqual(len(saved["inventory"]), checkpoint["occupied_slots"])
            for index, phase in enumerate(RECEIPT["checkpoints"]):
                with self.subTest(phase=phase):
                    sample = self.capture(f"{side}-{phase}")
                    state = sample["state"]
                    self.assertEqual(state["gamemode"], "survival")
                    self.assertEqual(end_items(sample["inventory"]), guest["items"][index])
                    self.assertEqual(state["player"]["xp"]["total"], guest["total_xp"][index])
                    if index >= 3:
                        self.assertEqual(state["dimension"], "minecraft:the_end")
                    if phase in ("citystop", "cityback"):
                        self.assertIsNone(state["menu"])
                        self.assertIsNone(sample["inventory"]["carried"])
                        self.assertEqual(live_state(sample), saved)
                        self.assertEqual(state["player"]["block_pos"], checkpoint["block_position"])


    def test_both_guests_decreased_dragon_health(self):
        victory = RECEIPT["dragon_victory"]
        health = victory["first_measured_health"]
        batches = (("W-dmg-2",), ("E-dmg-3", "E-dmg-5", "E-dmg-7", "E-dmg-9", "E-dmg-11"))
        for guest, labels in zip(RECEIPT["guests"], batches, strict=True):
            counts = Counter()
            end_health = []
            for label in labels:
                sample = self.capture(label)
                self.assertEqual(sample["start"], health)
                for swing in sample["swings"]:
                    next_health = swing["health"]
                    # The control API did not resolve these swings to a target.
                    # Compare the sampled dragon HP and verify victory separately.
                    if next_health is None:
                        counts["dragon_absent"] += 1
                    elif next_health == health:
                        counts["health_unchanged"] += 1
                    else:
                        self.assertEqual(health - next_health, victory["damage_per_measured_decrease"])
                        counts["health_decreased"] += 1
                    health = next_health
                end_health.append(health)
            self.assertEqual([counts[key] for key in victory["swing_count_order"]], guest["dragon"]["swing_counts"])
            self.assertEqual(end_health, guest["dragon"]["health_after_batches"])

    def test_saved_victory_and_second_exits(self):
        victory = RECEIPT["dragon_victory"]
        validate = runpy.run_path(str(TESTS.parent / "integrations/worldgen/check_end_fight.py"))["validate"]
        first, second = (self.capture(f"victory-{phase}") for phase in ("first", "second"))
        validate(first)
        validate(second)
        self.assertEqual(first, second)
        podium = victory["saved_podium"]
        self.assertEqual(first["exit_portal_location"], podium["position"])
        self.assertEqual(first["active_portal_blocks"], podium["active_exit_blocks"])
        self.assertEqual(first["dragon_egg"], podium["egg"])
        self.assertEqual(first["saved_gateways"], [podium["gateway"]])

        for index, stage in enumerate(victory["exit_stages"]):
            sample = self.capture(f"stage-{stage}")
            self.assertIsNone(sample["health"])
            for side, guest in zip(("W", "E"), RECEIPT["guests"], strict=True):
                state = sample[side]["state"]
                self.assertEqual([state["dimension"].split(":")[1], state["screen"], state["player"]["xp"]["total"]],
                                 guest["dragon"]["exit_states"][index])

    def test_home_reload_and_repeated_exit_preserve_player_state(self):
        second_home = self.capture("stage-secondhome")
        for side, guest in zip(("W", "E"), RECEIPT["guests"], strict=True):
            dragon = guest["dragon"]
            clear = self.capture(f"{side}-clear")
            self.assertEqual(live_state(clear)["xp"][0], guest["total_xp"][-1])
            self.assertEqual(clear["inventory"]["counts"]["minecraft:bow"], 1)
            self.assertGreater(clear["inventory"]["counts"]["minecraft:arrow"], 0)
            home_disk = self.capture(f"{side}-home-disk")
            final_disk = self.capture(f"{side}-final-disk")
            for disk in (home_disk, final_disk):
                self.assertEqual(disk["Dimension"], "minecraft:overworld")
                self.assertEqual(disk["playerGameType"], 0)
                self.assertEqual(disk["XpTotal"], guest["total_xp"][-1] + dragon["xp_gathered"])
                self.assertEqual(disk["end_flags"]["seenCredits"], int(dragon["seen_credits"]))
                progress = disk["end_progress"].get("minecraft:end/kill_dragon", {})
                self.assertEqual(bool(progress.get("done")), dragon["kill_advancement"])
                self.assertEqual(set(progress.get("criteria", {})),
                                 {"killed_dragon"} if dragon["kill_advancement"] else set())
            home, final = saved_state(home_disk), saved_state(final_disk)
            self.assertEqual(home["xp"], final["xp"])
            self.assertEqual(home["inventory"], final["inventory"])
            self.assertEqual(home_disk["advancements"], final_disk["advancements"])
            self.assertEqual(home_disk["end_progress"], final_disk["end_progress"])
            for phase, saved in (("home", home), ("homeback", home), ("last", final)):
                sample = self.capture(f"{side}-{phase}")
                self.assertEqual(live_state(sample), saved)
                self.assertEqual(end_items(sample["inventory"]), guest["items"][-1])
                self.assertIsNone(sample["inventory"]["carried"])
            self.assertEqual(live_state(second_home[side]), final)


if __name__ == "__main__":
    unittest.main()
