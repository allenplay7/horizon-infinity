import json
import runpy
import tempfile
import unittest
from pathlib import Path

tools = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/test-waila-reconnect.py"))
guest = tools["Guest"]("West", Path("a.sock"), Path("a.log"), "chest", "emerald")
reply = r'waila: first reply for minecraft:chest: 1 stacks (Some("{\"id\":\"minecraft:emerald\"}")), progress 0/0'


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
        empty = {"carried": None, "counts": {}}
        for state, data in [({"screen": "inventory"}, empty), ({"screen": "container"}, empty),
                            (idle, {"carried": {"count": 1}, "counts": {}}),
                            (idle, {"counts": {}}), (idle, {"carried": None})]:
            with self.subTest(state=state, data=data), self.assertRaises(ValueError):
                tools["check_inventories"]({"status": [idle, state], "inventory": [empty, data]}.__getitem__)

    def test_verify_per_guest_ownership_even_if_totals_match(self):
        players = [{"carried": None, "counts": {"minecraft:cobblestone": n}} for n in (9, 18)]
        answers = {"status": [{"screen": "playing"}] * 2, "inventory": players}
        check = tools["check_inventories"]
        baseline = check(answers.__getitem__)
        self.assertEqual(check(answers.__getitem__, baseline), baseline)
        answers["inventory"] = players[::-1]
        with self.assertRaisesRegex(ValueError, "counts changed"):
            check(answers.__getitem__, baseline)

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
