import json
from collections import Counter
from copy import deepcopy
import runpy
import tempfile
import unittest
from pathlib import Path

tools = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/test-waila-reconnect.py"))
guest = tools["Guest"]("West", Path("a.sock"), Path("a.log"), "chest", "emerald")
reply = r'waila: first reply for minecraft:chest: 1 stacks (Some("{\"id\":\"minecraft:emerald\"}")), progress 0/0'


def inventory(stacks=None):
    stacks = stacks or {}
    counts = Counter()
    for row in stacks.values():
        counts[row["item"]] += row["count"]

    def slot(index):
        return {"slot": index, **stacks.get(index, {"item": None})}

    return {"carried": None, "selected": 1, "held": deepcopy(stacks.get(0)), "counts": dict(counts),
            "hotbar": [slot(index) for index in range(9)], "main": [slot(index) for index in range(9, 36)],
            "armor": [slot(index) | {"part": part} for index, part in
                      enumerate(("head", "chest", "legs", "feet"), 560)], "offhand": slot(564)}


class ReconnectTests(unittest.TestCase):
    def test_recipe_index_requires_a_single_complete_rejoin(self):
        read = "JEI crafting read: 5588 recipes, 8695998 bytes, host 49 ms, snapshot 3 ms"
        first = "JEI crafting host read starting"
        last = "JEI crafting ready: 5588 recipes, 23 slices, longest 4 ms"
        lines = "\n".join((first, read, reply, last))
        check = tools["verify_round"]
        self.assertTrue(check(reply, guest, False))
        self.assertFalse(check(reply, guest, True))
        self.assertFalse(check(lines.replace(reply, ""), guest, True))
        self.assertFalse(check(lines.replace(last, ""), guest, True))
        self.assertEqual(check(lines, guest, True), {
            "recipes": 5588, "bytes": 8695998, "host_ms": 49, "snapshot_ms": 3, "slices": 23, "longest_ms": 4,
        })
        for data in (lines + first, lines + lines, lines.replace("23 slices", "21 slices"),
                     lines.replace("5588", "5587", 1), lines.replace("host 49", "host XX"),
                     lines.replace(first, ""), lines + "\nJEI crafting unavailable",
                     lines + "\nwasm trap: interrupt"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                check(data, guest, True)

    def test_published_build_matches_live_trial(self):
        root = Path(__file__).resolve().parents[1]
        record = json.loads((root / "tests/waila-replies.json").read_bytes())
        pin = json.loads((root / "pack/waila-replies.json").read_bytes())
        build = record["full_install"]
        self.assertEqual(record["horizon"], pin["horizon"])
        self.assertEqual(record["registry"]["version"], pin["source"]["version"])
        self.assertEqual(build["sha256"], pin["sha256"])
        self.assertEqual(build["version"], pin["version"])
        self.assertEqual(build["mod_traps"], 0)
        self.assertEqual(build["guests"], 2)
        self.assertGreaterEqual(sum(build["paired_rounds"]), 30)
        self.assertEqual(build["correct_target_rejoins"], 2 * sum(build["paired_rounds"]))
        self.assertEqual(build["total_logins"], build["correct_target_rejoins"] + 2)
        self.assertTrue(build["visual_checks"]["barrel_locked_contents_hidden"])
        solo = record["solo"]
        self.assertEqual(solo["replaced_with_amethyst_shards"], solo["amethyst_shards_after_reopen"])

    def test_validate_guest_and_first_response(self):
        verify = tools["verify_reply"]
        self.assertTrue(verify(reply, guest))
        self.assertFalse(verify(reply.replace("chest", "barrel"), guest))
        for wrong in (reply.replace("emerald", "diamond"), reply.replace("1 stacks", "11 stacks"),
                      "wasm trap:", "disconnected: a mod's payload handler failed (gearbox_waila)"):
            with self.assertRaises(ValueError):
                verify(wrong + "\n" + reply, guest)

    def test_refuse_open_menu_occupied_cursor_or_unverified_inventory(self):
        idle = {"screen": "playing"}
        empty = inventory()
        for state, data in [({"screen": "inventory"}, empty), ({"screen": "container"}, empty),
                            (idle, empty | {"carried": {"count": 1}}), (idle, {"counts": {}}),
                            (idle, {"carried": None}), (None, empty)]:
            with self.subTest(state=state, data=data), self.assertRaises(ValueError):
                tools["check_inventories"]({"status": [idle, state], "inventory": [empty, data]}.__getitem__)

    def test_verify_per_guest_ownership_even_if_totals_match(self):
        players = [inventory({0: {"item": "minecraft:cobblestone", "count": n}}) for n in (9, 18)]
        answers = {"status": [{"screen": "playing"}] * 2, "inventory": players}
        check = tools["check_inventories"]
        baseline = check(answers.__getitem__)
        self.assertEqual(check(answers.__getitem__, baseline), baseline)
        answers["inventory"] = players[::-1]
        with self.assertRaisesRegex(ValueError, "slots changed"):
            check(answers.__getitem__, baseline)

    def test_inventory_slots_and_nested_json_key_order_are_normalized(self):
        potion = {"item": "minecraft:potion", "count": 1,
                  "components": '{"minecraft:potion_contents":{"custom_color":12,"potion":"water"},"minecraft:damage":0}'}
        original = inventory({0: potion, 560: {"item": "minecraft:iron_helmet", "count": 1}, 564: potion})
        shuffled = deepcopy(original)
        for key in ("hotbar", "main", "armor"):
            shuffled[key].reverse()
        for row in (shuffled["hotbar"][-1], shuffled["offhand"], shuffled["held"]):
            row["components"] = '{"minecraft:damage":0,"minecraft:potion_contents":{"potion":"water","custom_color":12}}'
        self.assertEqual(tools["inventory_snapshot"](original), tools["inventory_snapshot"](shuffled))

    def test_inventory_detects_slot_swaps_component_loss_and_wear_with_equal_totals(self):
        helmet = {"item": "minecraft:iron_helmet", "count": 1, "damage": 3, "max_damage": 165, "durability_left": 162}
        shield = {"item": "minecraft:shield", "count": 1, "damage": 1, "max_damage": 336, "durability_left": 335}
        tool = {"item": "minecraft:iron_pickaxe", "count": 1, "components": '{"minecraft:custom_name":"test"}'}
        base = {0: tool, 9: {"item": "minecraft:oak_log", "count": 5}, 560: helmet, 564: shield}
        before = inventory(base)
        answer = {"status": [{"screen": "playing"}] * 2, "inventory": [before, inventory()]}
        check = tools["check_inventories"]
        baseline = check(answer.__getitem__)
        for stacks in (base | {0: base[9], 9: tool}, base | {560: shield, 564: helmet},
                       base | {560: helmet | {"damage": 4, "durability_left": 161}},
                       base | {564: shield | {"damage": 2, "durability_left": 334}},
                       base | {0: {"item": tool["item"], "count": 1}}):
            with self.subTest(stacks=stacks), self.assertRaisesRegex(ValueError, "slots changed"):
                changed = inventory(stacks)
                self.assertEqual(changed["counts"], before["counts"])
                answer["inventory"][0] = changed
                check(answer.__getitem__, baseline)

    def test_inventory_refuses_missing_duplicate_or_malformed_slot_data(self):
        baseline = inventory({0: {"item": "minecraft:iron_pickaxe", "count": 1,
                                  "damage": 2, "max_damage": 250, "durability_left": 248}})
        for changes in ({"main": baseline["main"][:-1]}, {"armor": baseline["armor"][:-1]}, {"offhand": {}},
                        {"hotbar": baseline["hotbar"][:-1] + baseline["hotbar"][-2:-1]},
                        {"hotbar": [{"slot": False, "item": None}] + baseline["hotbar"][1:]},
                        {"held": None}, {"counts": {}}, {"counts": {"minecraft:iron_pickaxe": True}},
                        {"hotbar": [baseline["hotbar"][0] | {"damage": 3}] + baseline["hotbar"][1:]},
                        {"hotbar": [baseline["hotbar"][0] | {"components": '{"private":"x",}'}] + baseline["hotbar"][1:]},
                        {"hotbar": [baseline["hotbar"][0] | {"components": '{bad:}'}] + baseline["hotbar"][1:]}):
            answers = {"status": [{"screen": "playing"}] * 2, "inventory": [baseline, baseline | changes]}
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "complete guest inventory slots"):
                tools["check_inventories"](answers.__getitem__)

    def test_compact_snbt_components_compare_exactly_and_reject_corruption(self):
        snapshot = tools["component_snapshot"]
        original = r'''{"minecraft:custom_data":{marker:1b,values:[I;1,2],note:'say "hi"\x01'}}'''
        self.assertEqual(snapshot(original), ("snbt", original))
        self.assertNotEqual(snapshot(original), snapshot(original.replace("1b", "1s")))
        for malformed in ("{a:[I;1,]}", "{a:[B;1]}", "{a:[1b,2s}", '{"a":1,"a":2}', "{a:[I;1],a:2b}"):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                snapshot(malformed)

    def test_only_new_replies_count(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.log"
            p.write_bytes(reply.encode())
            offset = p.stat().st_size
            self.assertFalse(tools["verify_reply"](tools["segment"](p, offset), guest))
            p.write_bytes(b"")
            with self.assertRaises(ValueError):
                tools["segment"](p, offset)

    def test_refuse_public_server_before_running_commands(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "server.toml").write_text('[server]\nbind = "0.0.0.0"\nport = 25565\n')
            with self.assertRaisesRegex(ValueError, "loopback"):
                tools["run"](p, p, [guest, guest], 10)
