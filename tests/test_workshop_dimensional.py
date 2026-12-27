"""Check the DimStorage verifier and optionally inspect a closed Workshop save."""
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "integrations/automation/check_dimensional.py"))
LAPIS = "minecraft:lapis_lazuli"


def stack(count, slot=0):
    return {"Slot": slot, "id": LAPIS, "count": count}


def nbt_text(text):
    data = text.encode()
    return len(data).to_bytes(2, "big") + data


def item_fields(count, item_id=LAPIS):
    return (b"\x08" + nbt_text("id") + nbt_text(item_id)
            + b"\x03" + nbt_text("count") + count.to_bytes(4, "big"))


def store_line(slot, count):
    encoded = b"\x0a" + item_fields(count) + b"\0"
    return f"i {slot} hex:{encoded.hex()}\n"


def player_nbt(dimension, items):
    records = b"".join(
        b"\x01" + nbt_text("Slot") + bytes([item["Slot"]]) + item_fields(item["count"], item["id"]) + b"\0"
        for item in items
    )
    return (b"\x0a\0\0\x08" + nbt_text("Dimension") + nbt_text(dimension)
            + b"\x03" + nbt_text("playerGameType") + b"\0" * 4
            + b"\x09" + nbt_text("Inventory") + b"\x0a" + len(items).to_bytes(4, "big")
            + records + b"\0")


STORE_PREFIX = "# dimstorage 1\nf public,271\n" + store_line(0, 64) + "f public,4274\n"
FIXTURE = {
    "items": {
        "source": [], "hopper": [], "output": [stack(19)],
        "overworld_chest": [stack(12, 4)], "nether_chest": [stack(12, 4)],
        "amber_barrel": [stack(16)], "violet_barrel": [stack(17)],
    },
    "mirrors": {
        "overworld_chest": {"frequency": "public,4274", "uid": 10},
        "nether_chest": {"frequency": "public,4274", "uid": 11},
    },
    "store": [stack(12, 4)],
    "players": {
        "pairamber": {"dimension": "minecraft:overworld", "mode": 0, "items": []},
        "pairviolet": {"dimension": "minecraft:the_nether", "mode": 0,
                       "items": [{"Slot": 0, "id": "minecraft:amethyst_shard", "count": 37}]},
    },
}


RECORD = Path(__file__).with_name("workshop-dimensional.json")


class WorkshopDimensionalSave(unittest.TestCase):
    def test_recorded_run(self):
        run = json.loads(RECORD.read_bytes())
        self.assertEqual(run["intermediate"]["stages"][-1]["contested_8"], [8, 8])
        final = run["after"]
        self.assertEqual(sum(final["input"]), 64)
        self.assertEqual(len(final["simultaneous"]), 12)
        self.assertEqual(len(final["staggered"]), len(final["overworld_first_delay_ms"]))
        winners = final["simultaneous"] + final["staggered"]
        self.assertEqual(len(winners), 24)
        self.assertEqual({tuple(row) for row in winners}, {(12, 0), (0, 12)})
        state = final["before_restart"]
        CHECK["validate"](state)
        self.assertEqual(state["store"], [stack(16)])
        self.assertEqual(state["items"]["amber_barrel"], [stack(12)])
        self.assertEqual(state["items"]["violet_barrel"], [stack(12)])
        self.assertEqual(state["items"]["output"], [stack(24)])
        self.assertEqual(final["after_restart"], state)
    def test_completed_fixture(self):
        CHECK["validate"](FIXTURE)

    def test_saved_changes_fail(self):
        changes = (
            (("mirrors", "nether_chest", "frequency"), "public,4272", "both DimStorage chests"),
            (("mirrors", "nether_chest", "uid"), 10, "distinct DimStorage chest IDs"),
            (("items", "nether_chest"), [stack(12, 5)], "mirror nether_chest differs"),
            (("store",), [stack(12, 4), stack(3, 4)], "Invalid item stack for backing store"),
            (("store",), [stack(12, 54)], "Invalid item stack for backing store"),
            (("items", "source"), [stack(1)], "empty source barrel and hopper"),
            (("items", "hopper"), [stack(1)], "empty source barrel and hopper"),
            (("items", "output"), [stack(18)], "Expected 64 lapis"),
            (("items", "amber_barrel"), [], "both players' barrels"),
            (("players", "pairamber", "dimension"), "minecraft:the_nether", "pairamber in Survival"),
            (("players", "pairviolet", "mode"), 1, "pairviolet in Survival"),
            (("players", "pairviolet", "items"), [stack(18)], "final inventory for pairviolet"),
        )
        for path, value, message in changes:
            with self.subTest(path=path, value=value):
                state = deepcopy(FIXTURE)
                field = state
                for key in path[:-1]:
                    field = field[key]
                field[path[-1]] = value
                with self.assertRaisesRegex(ValueError, message):
                    CHECK["validate"](state)

    def test_store_parser(self):
        parse = CHECK["parse_store"]
        self.assertEqual(parse(STORE_PREFIX + store_line(4, 12) + "f public,4272\n"), FIXTURE["store"])
        for suffix in ("i 4 hex:0a\n", "i 4 hex:0000\n", "f public,4274\n"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                parse(STORE_PREFIX + suffix)
        with self.assertRaisesRegex(ValueError, "Missing frequency"):
            parse("# dimstorage 1\nf public,271\n")

    def test_snapshot_reads_both_dimensions_and_players(self):
        columns, entities = {}, {}
        for name, (dimension, pos, block) in CHECK["PARTS"].items():
            x, y, z = pos
            key = dimension, (x // 16, z // 16)
            column = columns.setdefault(key, {})
            section = column.setdefault(y // 16, {"block_states": ["minecraft:air"] * 4096})
            section["block_states"][(y % 16) * 256 + (z % 16) * 16 + x % 16] = block
            entities.setdefault(key, {})[pos] = {
                "id": block, "Items": FIXTURE["items"][name], **FIXTURE["mirrors"].get(name, {}),
            }
        snapshot = CHECK["snapshot"]
        with TemporaryDirectory() as directory:
            world = Path(directory)
            (world / "dimstorage").mkdir()
            (world / "dimstorage/inventories.dat").write_text(STORE_PREFIX + store_line(4, 12))
            player_data = world / "players/data"
            player_data.mkdir(parents=True)
            for name, player in FIXTURE["players"].items():
                path = player_data / f'{CHECK["guest_id"](name)}.dat'
                path.write_bytes(gzip.compress(player_nbt(player["dimension"], player["items"])))
            with patch.dict(
                snapshot.__globals__,
                chunks=lambda _, dimension: [(key[1], key) for key in columns if key[0] == dimension],
                decode=lambda key: (*key[1], columns[key]),
                block_entities=lambda key: entities[key],
            ):
                self.assertEqual(snapshot(world), FIXTURE)
                del entities["minecraft:the_nether", (2, 2)][38, 119, 38]
                with self.assertRaisesRegex(ValueError, "dimensional_chest.*the_nether"):
                    snapshot(world)

    @unittest.skipUnless(os.environ.get("INFINITY_DIMENSIONAL_WORLD"), "local Workshop DimStorage save")
    def test_closed_world(self):
        state = CHECK["snapshot"](Path(os.environ["INFINITY_DIMENSIONAL_WORLD"]))
        CHECK["validate"](state)
        self.assertEqual(state, json.loads(RECORD.read_bytes())["after"]["after_restart"])
