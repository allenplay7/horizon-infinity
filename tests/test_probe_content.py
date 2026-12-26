"""Offline tests for the read-only Harvest registry batch."""

from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROBE = runpy.run_path(str(ROOT / "tools/probe-content.py"))


class Console:
    def __init__(self, untrusted_items=False):
        self.commands = []
        self.untrusted_items = untrusted_items

    def expect(self, command, pattern):
        self.commands.append(command)
        return ("There are 2 of a max of 8 players online: "
                "TestOne (f7f720ba-fa12-454c-b1a0-900a8a4a6d6b), "
                "TestTwo (0b076deb-e0a6-480d-b747-f2ac77d99127)")

    def query(self, command):
        self.commands.append(command)
        if command == "scoreboard objectives list":
            return "There are 2 objectives: [daycounter], [ss_mined]"
        if PROBE["MISSING"] in command:
            if self.untrusted_items and "if items" in command:
                return "Test failed"
            if "locate structure" in command:
                return "There is no structure with type infinity_probe_missing:no_such_registration"
            return "Unknown item 'infinity_probe_missing:no_such_registration'"
        if "locate structure" in command:
            return "Could not find a structure of type betterfortresses:fortress nearby"
        return "Test failed"


class HarvestProbe(unittest.TestCase):
    def test_guard_requires_marker_port_and_world(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            world = directory / "InfinityHarvest"
            world.mkdir()
            (world / "level.dat").write_bytes(b"fake")
            config = directory / "server.toml"
            body = '[server]\nbind="127.0.0.1"\nport=29479\n[world]\nname="InfinityHarvest"\n'
            config.write_text(body, "utf8")
            with self.assertRaisesRegex(PROBE["ProbeError"], "marker"):
                PROBE["guard"](directory)
            (directory / PROBE["MARKER"]).write_text(PROBE["marker_text"](directory), "utf8")
            self.assertEqual(PROBE["guard"](directory), directory)
            config.write_text(body.replace("29479", "29480"), "utf8")
            with self.assertRaisesRegex(PROBE["ProbeError"], "29479"):
                PROBE["guard"](directory)

    def test_archive_file_can_only_select_a_fixed_command_template(self):
        choose = PROBE["choose_probe"]
        self.assertIsNone(choose("demo", ["data/demo/horizon/item/evil\nstop.json"]))
        choice = choose("demo", ["data/demo/horizon/item/safe.json", "data/demo/horizon/block/safe.json"])
        self.assertEqual(choice, ("block", "demo:safe"))
        self.assertEqual(PROBE["query_kind"](*choice), "execute if block -2 64 -7 demo:safe")
        for bad in ("demo:item\nstop", "demo:../item", "demo:item ; stop"):
            with self.assertRaises(PROBE["ProbeError"]):
                PROBE["query_kind"]("item", bad)

    def test_live_batch_templates_are_read_only_and_ticketed_by_controls(self):
        rows = {
            "demo": {"probe": ("item", "demo:hammer")},
            "f": {"probe": ("structure", "betterfortresses:fortress")},
            "day_counter": {"probe": ("objective", "daycounter")},
            "recipe_only": {"probe": None},
        }
        console = Console()
        outcomes = PROBE["run_batch"](console, rows)
        self.assertEqual(outcomes["demo"]["status"], "registered")
        self.assertEqual(outcomes["f"]["status"], "registered_not_found_nearby")
        self.assertEqual(outcomes["day_counter"]["status"], "objective_observed")
        self.assertEqual(outcomes["recipe_only"]["status"], "manual_gameplay_check")
        self.assertTrue(all(command.startswith(("list uuids", "execute ", "scoreboard objectives list"))
                            for command in console.commands))
        self.assertEqual(console.commands.count("list uuids"), 2)
        inconclusive = Console(untrusted_items=True)
        second = PROBE["run_batch"](inconclusive, rows, skip_locate=True)
        self.assertEqual(second["demo"]["status"], "unverified_control")
        self.assertEqual(second["f"]["status"], "manual_gameplay_check")
        self.assertFalse(any("locate structure" in c or "demo:hammer" in c for c in inconclusive.commands))

    def test_restart_comparison_accepts_located_to_registered_without_loss(self):
        row = {"version": "1.0.0", "probe": ["structure", "mod:tower"], "status": "located"}
        prior = {"results": {"mod": row}}
        current = {"results": {"mod": row | {"probe":tuple(row["probe"]), "status": "registered_not_found_nearby"}}}
        self.assertEqual(PROBE["compare_reports"](prior, current), [])
        current["results"]["mod"]["status"] = "unregistered"
        self.assertEqual(PROBE["compare_reports"](prior, current), ["mod"])


if __name__ == "__main__":
    unittest.main()
