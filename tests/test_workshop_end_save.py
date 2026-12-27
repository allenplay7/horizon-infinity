"""Exercise the End fight save check and optionally verify a closed Workshop world."""
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/worldgen/check_end_fight.py"))
END_WORLD = os.environ.get("INFINITY_END_WORLD")


class WorkshopEndSave(unittest.TestCase):
    def test_reads_portal_across_chunks_and_gateway_entity(self):
        columns = {}
        entities = {}

        def put(x, y, z, name):
            section = columns.setdefault((x // 16, z // 16), {}).setdefault(
                y // 16, {"block_states": ["minecraft:air"] * 4096}
            )
            section["block_states"][(y % 16) * 256 + (z % 16) * 16 + x % 16] = name

        y = 62
        for x in range(-2, 3):
            for z in range(-2, 3):
                if 0 < x * x + z * z < 6.25:
                    put(x, y, z, CHECK["PORTAL"])
        put(0, y, 0, CHECK["BEDROCK"])
        put(0, y + 4, 0, CHECK["EGG"])
        put(-96, 75, 1, CHECK["GATEWAY"])
        entities[-96, 75, 1] = {"id": CHECK["GATEWAY"]}
        data = {
            "dragon_killed": 1, "previously_killed": 1, "needs_state_scanning": 0,
            "exit_portal_location": (0, y, 0), "gateways": tuple(range(19)),
        }
        snapshot, validate = CHECK["snapshot"], CHECK["validate"]
        with patch.dict(snapshot.__globals__, {
            "_read_bounded": lambda _: b"", "_inflate": lambda *_: b"",
            "_NBT": lambda _: type("FightFile", (), {"root": lambda _: {"data": data}})(),
            "chunks": lambda *_: [(key, key) for key in columns],
            "decode": lambda key: (*key, columns[key]),
            "block_entities": lambda _: entities,
        }):
            state = snapshot(".")
            validate(state)
            self.assertEqual(state["active_portal_blocks"], 20)
            self.assertEqual(state["dragon_egg"], (0, 66, 0))
            self.assertEqual(state["saved_gateways"], [(-96, 75, 1)])
            put(-1, y, -1, "minecraft:air")
            with self.assertRaisesRegex(ValueError, "20 active exit portal"):
                validate(snapshot("."))
            put(-1, y, -1, CHECK["PORTAL"])
            entities.clear()
            with self.assertRaisesRegex(ValueError, "block and block entity"):
                validate(snapshot("."))
            data["horizon_pending_gateways"] = (-96, 75, 1)
            with self.assertRaisesRegex(ValueError, "remains queued"):
                validate(snapshot("."))
            data["dragon_killed"] = 0
            with self.assertRaisesRegex(ValueError, "settled dragon victory"):
                validate(snapshot("."))

    @unittest.skipUnless(END_WORLD, "Set INFINITY_END_WORLD to a closed Workshop world")
    def test_closed_workshop_world(self):
        state = CHECK["snapshot"](Path(END_WORLD))
        CHECK["validate"](state)
        record = json.loads((ROOT / "tests/workshop-end.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(state)), record["closed_save"])

    def test_gateway_links_verify_blocks_and_reciprocal_destinations(self):
        source, target = (-92, 75, 29), (-1133, 197, 359)
        columns = {}
        entities = {}
        for x, y, z in (source, target):
            key = x // 16, z // 16
            blocks = ["minecraft:air"] * 4096
            blocks[(y % 16) * 256 + (z % 16) * 16 + x % 16] = CHECK["GATEWAY"]
            columns[key] = {y // 16: {"block_states": blocks}}
            entities[key] = {(x, y, z): {"id": CHECK["GATEWAY"]}}
        inner, outer = list(columns)
        entities[inner][source]["exit_portal"] = target
        entities[outer][target]["ExitPortal"] = dict(zip("XYZ", source))

        def saved_chunks(_, keys):
            for key in columns.keys() & set(keys):
                yield key, columns[key], key

        links = CHECK["gateway_links"]
        with TemporaryDirectory() as directory, patch.dict(links.__globals__, {
            "_saved_chunks": saved_chunks, "block_entities": lambda key: entities[key],
        }):
            world = Path(directory)
            (world / "level.dat").touch()
            self.assertEqual(links(world), [
                {"source": source, "destination": target, "return": source, "status": "paired"},
            ])
            entities[outer][target]["ExitPortal"] = dict(zip("XYZ", (0, 75, 0)))
            self.assertEqual(links(world)[0]["status"], "destination does not link back from the outer End")
            entities[outer].clear()
            self.assertEqual(links(world)[0]["status"], "missing destination gateway block entity")
            columns.pop(outer)
            self.assertEqual(links(world)[0]["status"], "missing destination gateway block")
            del entities[inner][source]["exit_portal"]
            self.assertEqual(links(world)[0]["status"], "unpaired")

    @unittest.skipUnless(END_WORLD, "Set INFINITY_END_WORLD to a closed Workshop world")
    def test_closed_workshop_gateway_pair(self):
        self.assertEqual(CHECK["gateway_links"](Path(END_WORLD)), [{
            "source": (-92, 75, 29),
            "destination": (-1133, 197, 359),
            "return": (-92, 75, 29),
            "status": "paired",
        }])


if __name__ == "__main__":
    unittest.main()
