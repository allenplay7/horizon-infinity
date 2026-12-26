import json
import runpy
import tempfile
import unittest
from pathlib import Path

tools = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/test-waila-reconnect.py"))
guest = tools["Guest"]("West", Path("a.sock"), Path("a.log"), "chest", "emerald")
reply = r'waila: first reply for minecraft:chest: 1 stacks (Some("{\"id\":\"minecraft:emerald\"}")), progress 0/0'


class ReconnectTests(unittest.TestCase):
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
