"""Check the Outlands exploration receipt and optionally compare its source captures."""

from collections import Counter
import json
import os
from pathlib import Path
import unittest


TESTS = Path(__file__).resolve().parent
ECHO_SHARD = "minecraft:echo_shard"


def read(path):
    return json.loads(path.read_bytes())


def slots(items, *, saved=False):
    if saved:
        return {entry["Slot"]: (entry["id"], entry["count"]) for entry in items}
    return {entry["slot"] - 300: (entry["item"], entry["count"]) for entry in items}


def matched_slots(expected, observed):
    if observed != expected:
        raise ValueError("A chest's occupied slots, item types or counts changed")
    return len(observed)


def city_record(folder):
    opened = read(folder / "explore1-city-loot.json")
    saved = {
        tuple(chest[axis] for axis in "xyz"): slots(chest["Items"], saved=True)
        for chest in read(folder / "explore-city-saved.json")
    }
    reopened = {
        tuple(chest["chest"]): slots(chest["loot"])
        for chest in read(folder / "explore-city-rechecked.json")
    }
    chests = []
    for source in opened:
        position = tuple(source["chest"])
        original = slots(source["loot"])
        remaining = slots(source["remaining"])
        echo = [[slot, count] for slot, (item, count) in sorted(original.items()) if item == ECHO_SHARD]
        if remaining != {slot: stack for slot, stack in original.items() if stack[0] != ECHO_SHARD}:
            raise ValueError("Taking echo shards also changed other chest contents")
        chests.append({
            "echo_shard_slots": echo,
            "player_echo_shards": [source["before"], source["after"]],
            "occupied_slots_before": len(original),
            "occupied_slots_after": len(remaining),
            "remaining_item_count": sum(count for _, count in remaining.values()),
            "occupied_slots_matched_on_disk": matched_slots(remaining, saved[position]),
            "occupied_slots_matched_on_reopen": (
                matched_slots(remaining, reopened[position]) if position in reopened else None
            ),
        })

    latest = read(folder / "explore1-rejoined.json")
    return {
        "chests_opened": len(opened),
        "chests_with_echo_shards": sum(bool(chest["echo_shard_slots"]) for chest in chests),
        "chests_reopened": len(reopened),
        "chests": chests,
        "after_restart": {
            "echo_shards": latest["inventory"]["counts"][ECHO_SHARD],
            "dimension": latest["state"]["dimension"],
            "game_mode": latest["state"]["gamemode"],
        },
    }


def stronghold_record(folder):
    def frames(capture):
        result = {}
        for frame in capture:
            if frame["block"] != "minecraft:end_portal_frame" or not frame["loaded"]:
                raise ValueError("Expected a loaded End Portal Frame")
            state = frame["state"].split("[", 1)[1].removesuffix("]")
            properties = dict(property_value.split("=", 1) for property_value in state.split(","))
            result[tuple(frame["pos"])] = properties["facing"], properties["eye"] == "true"
        return result

    before = frames(read(folder / "explore-frames.json"))
    filled = read(folder / "explore-filled.json")
    after = frames(filled["frames"])
    if before.keys() != after.keys():
        raise ValueError("Different portal frame positions before and after filling")
    center = [sorted(block[axis] for block in filled["portal"])[4] for axis in range(3)]

    def offsets(position):
        if position[1] != center[1]:
            raise ValueError("Portal blocks and frame must share a plane")
        return position[0] - center[0], position[2] - center[2]

    layout = []
    for position, (facing, empty_eye) in sorted(before.items()):
        changed_facing, filled_eye = after[position]
        if changed_facing != facing:
            raise ValueError("Filling an eye changed a frame's facing")
        layout.append([*offsets(position), facing, empty_eye, filled_eye])

    arrival = read(folder / "explore1-end-arrival.json")
    return {
        "portal_center": center,
        "frame_layout_relative_to_portal": layout,
        "portal_blocks_relative_to_center": [list(offset) for offset in sorted(map(offsets, filled["portal"]))],
        "eyes_supplied": 12,
        "eyes_left_after_filling": filled["inventory"].get("minecraft:ender_eye", 0),
        "arrival": {
            "entry_method": "teleport_onto_activated_portal",
            "dimension": arrival["state"]["dimension"],
            "game_mode": arrival["state"]["gamemode"],
        },
    }


def trip_record(folder):
    def capture(name):
        return read(folder / f"explore1-{name}.json")

    def item_counts(name, *items):
        counts = capture(name)["inventory"]["counts"]
        return {item: counts.get(item, 0) for item in items}

    def trace(item, *names):
        return [item_counts(name, item)[item] for name in names]

    def drop_counts(name, item):
        drops = read(folder / f"explore-{name}.json")
        return [entry["item"]["count"] for entry in drops if entry["item"]["item"] == item]

    breath = "minecraft:dragon_breath"
    shell = "minecraft:shulker_shell"
    rod = "minecraft:blaze_rod"
    soul_sand = "minecraft:soul_sand"
    skull = "minecraft:wither_skeleton_skull"
    star = "minecraft:nether_star"
    relay = "infinity_core:relay"
    processor = "ae2:engineering_processor"
    core = "infinity_core:infinity_core"
    vault = Counter()
    for entry in read(folder / "explore-vault.json")["slots"]:
        if 300 <= entry["slot"] < 327 and entry["item"] is not None:
            vault[entry["item"]] += entry["count"]
    batch = read(folder / "explore-skulls1.json")
    shape = read(folder / "explore-wither-t.json")
    x, y, z, _ = min(shape["blocks"], key=lambda block: block[1])
    fight = read(folder / "explore-duel.json")
    required = (soul_sand, skull)
    craft_checkpoints = ("before-core", "core-rejoin", "core-inputs", "result", "final")
    tracked = (ECHO_SHARD, star, relay, processor, core, rod, breath, shell)
    return {
        "assistance": {
            "teleports_and_other_commands": True,
            "known_coordinates_used": True,
            "supplied": ["bottles", "equipment", "enchantments", "effects"],
            "tick_targets": {"dragon_breath": [55, 20], "blaze_spawner": [60, 20], "skeleton_platform": [64, 20]},
        },
        "older_items_in_vault": {
            "carried_after_sorting": item_counts("sorted", core, rod, breath, shell),
            "stored_after_final_reload": vault,
        },
        "end_loot": {
            "bottles": trace("minecraft:glass_bottle", "sorted", "breath"),
            "dragon_breath": trace(breath, "sorted", "breath"),
            "shulker_shells": trace(shell, "cityend", "shells"),
            "shell_drop_stacks": drop_counts("shelldrops", shell),
        },
        "nether_loot": {
            "blaze_rods": trace(rod, "nether", "firstblaze"),
            "summoned_batch_location": {
                "dimension": capture("skulls1")["state"]["dimension"],
                "surface": "minecraft:obsidian",
            },
            "skeleton_kills_before_batch_without_skulls": {"natural_fortress": 1, "summoned": 1},
            "summoned_kills_in_logged_batch": sum(
                action["ok"] and action["hit"] and not action["alive"] for _, action, _ in batch),
            "skulls_after_each_batch_kill": [count for _, _, count in batch],
            "skulls_carried_after_batch": item_counts("skulls1", skull)[skull],
        },
        "wither": {
            "soul_sand_before_mining_and_after": trace(soul_sand, "skulls1", "summoning"),
            "materials_before_summoning": item_counts("summoning", *required),
            "materials_after_reopening": item_counts("summoning-reopened", *required),
            "partial_t_before_final_head": sorted(
                [bx - x, by - y, bz - z, state.split("[", 1)[0]] for bx, by, bz, state in shape["blocks"]),
            "materials_after_spawn": item_counts("wither", *required),
            "final_head_control_reported_failure": True,
            "boss_seen": bool(fight) and all(entity["type"] == "minecraft:wither" for entity, _ in fight),
            "health_before_after_each_attack": [
                [round(action["health_before"], 2), round(action["health"], 2)]
                for _, action in fight],
            "damaging_hits": sum(action["health_before"] > action["health"] for _, action in fight),
            "boss_alive_after_last_attack": fight[-1][1]["alive"],
            "nether_star_ground_stacks": drop_counts("netherstar", star),
            "stars_carried": trace(star, "wither", "victory"),
            "xp_before_after_fight": [
                capture(name)["state"]["player"]["xp"]["total"] for name in ("wither", "victory")],
        },
        "repeat_core": {
            "checkpoint_order": ["before_reload", "after_reload", "ingredients_ready", "crafted", "final_reload"],
            "inventory_counts": {item: trace(item, *craft_checkpoints) for item in tracked},
            "supplied_ingredients": {relay: 2, processor: 2},
            "xp": [capture(name)["state"]["player"]["xp"]["total"] for name in craft_checkpoints],
            "dimension": capture("final")["state"]["dimension"],
        },
    }


class OutlandsExplorationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        receipt = read(TESTS / "outlands-exploration.json")
        cls.city = receipt["ancient_city"]
        cls.stronghold = receipt["stronghold"]
        cls.trip = receipt["assisted_trip"]

    def test_natural_city_loot_and_player_inventory_survive_restart(self):
        rows = self.city["chests"]
        self.assertEqual(len(rows), self.city["chests_opened"])
        self.assertEqual(self.city["chests_opened"], 8)
        self.assertEqual(self.city["chests_with_echo_shards"], 3)
        self.assertEqual(sum(bool(chest["echo_shard_slots"]) for chest in rows), self.city["chests_with_echo_shards"])
        carried = 0
        for chest in rows:
            echo = chest["echo_shard_slots"]
            self.assertEqual(chest["player_echo_shards"][0], carried)
            self.assertEqual(len({slot for slot, _ in echo}), len(echo))
            self.assertTrue(all(0 <= slot < 27 and count > 0 for slot, count in echo))
            carried += sum(count for _, count in echo)
            self.assertEqual(chest["player_echo_shards"][1], carried)
        self.assertEqual(self.city["after_restart"],
                         {"echo_shards": carried, "dimension": "minecraft:overworld", "game_mode": "survival"})
        self.assertEqual(carried, 5)

    def test_chest_slots_match_disk_and_reopened_inventories(self):
        self.assertEqual(self.city["chests_reopened"], 3)
        reopened = 0
        for number, chest in enumerate(self.city["chests"], 1):
            with self.subTest(chest=number):
                remaining = chest["occupied_slots_after"]
                self.assertEqual(chest["occupied_slots_before"] - remaining, len(chest["echo_shard_slots"]))
                self.assertLessEqual(remaining, chest["remaining_item_count"])
                self.assertEqual(chest["occupied_slots_matched_on_disk"], remaining)
                checked = chest["occupied_slots_matched_on_reopen"]
                self.assertEqual(checked is not None, bool(chest["echo_shard_slots"]))
                if checked is not None:
                    self.assertEqual(checked, remaining)
                    reopened += 1
        self.assertEqual(reopened, self.city["chests_reopened"])

    def test_stronghold_frame_fills_and_opens_the_end_portal(self):
        stronghold = self.stronghold
        layout = stronghold["frame_layout_relative_to_portal"]
        positions = {(x, z, facing) for x, z, facing, _, _ in layout}
        self.assertEqual(len(layout), 12)
        expected = {
            position for offset in range(-1, 2) for position in (
                (offset, -2, "south"), (offset, 2, "north"),
                (-2, offset, "east"), (2, offset, "west"),
            )
        }
        self.assertEqual(positions, expected)
        self.assertTrue(all(not before and after for _, _, _, before, after in layout))
        self.assertEqual(stronghold["eyes_supplied"] - stronghold["eyes_left_after_filling"], len(layout))
        portal = stronghold["portal_blocks_relative_to_center"]
        self.assertEqual(sorted(portal), [[x, z] for x in range(-1, 2) for z in range(-1, 2)])
        self.assertEqual(stronghold["arrival"], {
            "entry_method": "teleport_onto_activated_portal",
            "dimension": "minecraft:the_end",
            "game_mode": "survival",
        })

    def test_end_and_nether_loot_are_new_inventory_items(self):
        stored = self.trip["older_items_in_vault"]
        self.assertEqual(stored["stored_after_final_reload"], {
            "infinity_core:infinity_core": 1, "minecraft:blaze_rod": 1,
            "minecraft:dragon_breath": 1, "minecraft:shulker_shell": 1,
        })
        self.assertEqual(stored["carried_after_sorting"],
                         dict.fromkeys(stored["stored_after_final_reload"], 0))
        end = self.trip["end_loot"]
        self.assertEqual(end["bottles"], [6, 5])
        self.assertEqual(end["dragon_breath"], [0, 1])
        self.assertEqual(end["shell_drop_stacks"], [1, 1, 1])
        self.assertEqual(end["shulker_shells"], [0, sum(end["shell_drop_stacks"])])
        self.assertEqual(self.trip["nether_loot"]["blaze_rods"], [0, 3])
        for target in self.trip["assistance"]["tick_targets"].values():
            self.assertEqual(target[-1], 20)

    def test_skull_batch_real_t_and_wither_drop(self):
        nether = self.trip["nether_loot"]
        self.assertEqual(nether["skeleton_kills_before_batch_without_skulls"],
                         {"natural_fortress": 1, "summoned": 1})
        counts = nether["skulls_after_each_batch_kill"]
        self.assertEqual(len(counts), nether["summoned_kills_in_logged_batch"])
        self.assertEqual(len(counts), 38)
        self.assertEqual([index for index, pair in enumerate(zip([0, *counts], counts), 1)
                          if pair[0] != pair[1]], [8, 9, 38])
        self.assertEqual(counts[-1], nether["skulls_carried_after_batch"])
        self.assertEqual(counts[-1], 3)

        wither = self.trip["wither"]
        sand, head = "minecraft:soul_sand", "minecraft:wither_skeleton_skull"
        self.assertEqual(wither["soul_sand_before_mining_and_after"], [0, 4])
        self.assertEqual(wither["materials_before_summoning"], {sand: 4, head: 3})
        self.assertEqual(wither["materials_after_reopening"], wither["materials_before_summoning"])
        self.assertEqual(
            {tuple(block) for block in wither["partial_t_before_final_head"]},
            {(0, 0, 0, sand), (-1, 1, 0, sand), (0, 1, 0, sand), (1, 1, 0, sand),
             (-1, 2, 0, head), (1, 2, 0, head)},
        )
        self.assertEqual(wither["materials_after_spawn"], {sand: 0, head: 0})
        self.assertTrue(wither["final_head_control_reported_failure"])
        self.assertTrue(wither["boss_seen"])
        self.assertFalse(wither["boss_alive_after_last_attack"])
        pairs = wither["health_before_after_each_attack"]
        self.assertEqual(len(pairs), 12)
        self.assertEqual(sum(before > after for before, after in pairs), wither["damaging_hits"])
        self.assertEqual((wither["damaging_hits"], pairs[-1][-1]), (9, 0))
        self.assertEqual(wither["nether_star_ground_stacks"], [1])
        self.assertEqual(wither["stars_carried"], [0, sum(wither["nether_star_ground_stacks"])])
        self.assertEqual(wither["xp_before_after_fight"], [731, 781])

    def test_repeat_core_consumes_exact_ingredients_without_repeating_xp(self):
        trial = self.trip["repeat_core"]
        item_counts = trial["inventory_counts"]
        self.assertEqual(trial["checkpoint_order"],
                         ["before_reload", "after_reload", "ingredients_ready", "crafted", "final_reload"])
        recipe = read(TESTS / "outlands-finish.json")["core_craft"]["ingredients_before"]
        for item, needed in recipe.items():
            with self.subTest(ingredient=item):
                found, reopened, ready, crafted, final = item_counts[item]
                self.assertEqual(found, reopened)
                self.assertEqual(ready - reopened, trial["supplied_ingredients"].get(item, 0))
                self.assertEqual(ready - crafted, needed)
                self.assertEqual(crafted, final)
        self.assertEqual(item_counts[ECHO_SHARD], [5, 5, 5, 1, 1])
        self.assertEqual(item_counts["infinity_core:infinity_core"], [0, 0, 0, 1, 1])
        self.assertEqual(trial["dimension"], "minecraft:overworld")
        self.assertEqual(trial["xp"], [781] * len(trial["checkpoint_order"]))

    def test_matches_optional_local_capture(self):
        location = os.getenv("INFINITY_OUTLANDS_EXPLORATION_DIR")
        if not location:
            self.skipTest("Set INFINITY_OUTLANDS_EXPLORATION_DIR to compare the local captures")
        self.assertEqual(self.city, city_record(Path(location)))
        self.assertEqual(self.stronghold, stronghold_record(Path(location)))
        self.assertEqual(self.trip, trip_record(Path(location)))


if __name__ == "__main__":
    unittest.main()
