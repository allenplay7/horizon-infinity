"""Offline parser and guard tests for the disposable Importer probe."""

from hashlib import sha256
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


PROBE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/probe-importer.py"))
SCOPE = PROBE["console"].__globals__
MINER = f'data get block {PROBE["MINER"]} Items'
DRIVE = f'data get block {PROBE["DRIVE"]} Items'
ENERGY = f'data get block {PROBE["CONTROLLER"]} energy'
NO_ITEMS = "Found no elements matching Items"


def block_data(position, value):
    return f"{position.replace(' ', ', ')} has the following block data: {value}"


def source(amount):
    return block_data(PROBE["MINER"], f'[{{count: {amount}, Slot: 0b, id: "minecraft:cobblestone"}}]')


def disk(amount=None, disk_id="refined_storage_horizon:disco_1k"):
    components = r'components: {"minecraft:custom_name": {text: "Input \"A\""}'
    if amount is not None:
        components += (
            ', "minecraft:custom_data": {ayudantes_disk_items: '
            f'[{{n: {amount}L, stack: {{count: 1, id: "minecraft:cobblestone"}}}}]}}'
        )
    return block_data(PROBE["DRIVE"], f'[{{{components}}}, count: 1, Slot: 0b, id: "{disk_id}"}}]')


class ImporterProbeTests(unittest.TestCase):
    def test_console_requires_loopback_disposable_name_and_exact_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            server = root / "fixture"
            mods = server / "horizon-mods"
            mods.mkdir(parents=True)
            pin_dir = root / "pack"
            pin_dir.mkdir()
            archive = mods / "storage.hmod"
            original = b"reviewed archive"
            (pin_dir / "miner-power.json").write_text(json.dumps({
                "file": archive.name,
                "sha256": sha256(original).hexdigest(),
            }))
            cases = (
                ("0.0.0.0", "InfinityPress", original, "disposable InfinityPress loopback"),
                ("127.0.0.1", "InfinityOutlandsPlus", original, "disposable InfinityPress loopback"),
                ("127.0.0.1", "InfinityPress", b"tampered", "Unexpected storage build"),
            )
            with patch.dict(SCOPE, {"ROOT": root}), patch.object(
                SCOPE["subprocess"], "check_output", side_effect=AssertionError("Game process forbidden")
            ) as process:
                for bind, world, content, message in cases:
                    with self.subTest(bind=bind, world=world, message=message):
                        (server / "server.toml").write_text(
                            f'[server]\nbind = "{bind}"\n[world]\nname = "{world}"\n'
                        )
                        archive.write_bytes(content)
                        with self.assertRaisesRegex(ValueError, message):
                            PROBE["console"](root / "horizon-server.exe", server)
                archive.write_bytes(original)
                self.assertTrue(callable(PROBE["console"](root / "horizon-server.exe", server)))
                process.assert_not_called()

    def test_wrong_fixture_block_stops_before_any_tick_or_inventory_command(self):
        command = f'execute if block {PROBE["MINER"]} infinity_nexus_miner:miner'
        for stage in ("start", "resume", "break-full"):
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "Expected infinity_nexus_miner:miner"):
                PROBE["run"]({command: "Test failed"}.__getitem__, stage)

    def test_inventory_distinguishes_absent_disk_from_empty_and_stored_counts(self):
        for observations, expected in (
            ({MINER: NO_ITEMS, DRIVE: NO_ITEMS}, (0, None)),
            ({MINER: source(37), DRIVE: disk()}, (37, 0)),
            ({MINER: source(36), DRIVE: disk(1024)}, (36, 1024)),
            ({MINER: NO_ITEMS, DRIVE: disk(37)}, (0, 37)),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(PROBE["inventory"](observations.__getitem__), expected)

    def test_inventory_refuses_wrong_disk_slot_or_item_and_extra_stacks(self):
        good_source, good_disk = source(37), disk(1009)
        for observations in (
            {MINER: good_source, DRIVE: disk(1009, "refined_storage_horizon:disco_64k")},
            {MINER: good_source, DRIVE: good_disk.replace("Slot: 0b", "Slot: 1b")},
            {MINER: good_source, DRIVE: good_disk.replace("minecraft:cobblestone", "minecraft:tuff")},
            {MINER: good_source.replace("minecraft:cobblestone", "minecraft:tuff"), DRIVE: good_disk},
            {MINER: good_source.replace("}]", '}, {Slot: 1b, count: 1, id: "minecraft:cobblestone"}]'),
             DRIVE: good_disk},
            {MINER: good_source, DRIVE: good_disk.replace("n: 1009L", "n: 1009L, n: 1L")},
        ):
            with self.subTest(observations=observations), self.assertRaises(ValueError):
                PROBE["inventory"](observations.__getitem__)

    def test_rejects_output_stranded_in_an_upgrade_slot(self):
        for slot in (9, 10, 11, 12):
            observations = {MINER: source(36).replace("Slot: 0b", f"Slot: {slot}b"), DRIVE: disk(988)}
            with self.subTest(slot=slot), self.assertRaisesRegex(ValueError, "upgrade slot"):
                PROBE["inventory"](observations.__getitem__)

    def test_counts_split_drops_and_rejects_missing_duplicate_or_unexpected_items(self):
        def stack(name, count):
            return f'Item has the following entity data: {{count: {count}, id: "{name}"}}'

        miner = stack("infinity_nexus_miner:miner", 1)
        blocks = [stack("minecraft:cobblestone", n) for n in (20, 10, 7)]
        check = PROBE["check_drops"]
        check("\n".join([miner, *blocks]))
        check("\n".join([stack("minecraft:cobblestone", 37), miner]))
        for lines in ([], blocks, [miner, *blocks[:-1]], [miner, miner, *blocks],
                      [miner, *blocks, blocks[0]], [miner, *blocks, stack("minecraft:dirt", 1)],
                      [miner, *blocks, "No entity was found"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                check("\n".join(lines))

    def test_break_requires_empty_output_full_disk_and_clear_area_before_writing(self):
        area = f'execute positioned {PROBE["MINER"]} unless entity '
        for items, space, loose, players in (
            (source(1), 1024, True, True), (NO_ITEMS, 1023, True, True),
            (NO_ITEMS, 1024, False, True), (NO_ITEMS, 1024, True, False),
        ):
            responses = {
                MINER: items, DRIVE: disk(space),
                area + "@e[type=minecraft:item,distance=..6]": "Test passed" if loose else "Test failed",
                area + "@a[distance=..6]": "Test passed" if players else "Test failed",
            }
            with self.subTest(responses=responses), self.assertRaises(ValueError):
                PROBE["break_full"](responses.__getitem__, "unexpected write")

    def test_check_rejects_loss_duplication_wrong_start_and_power_loss(self):
        for result, before, after, energy, message in (
            (36, (37, 0), (0, 37), 200, r"expected \(0, 37\), found \(0, 36\)"),
            (38, (37, 0), (0, 37), 200, r"expected \(0, 37\), found \(0, 38\)"),
            (38, (37, 0), (0, 38), 200, r"expected \(0, 38\), found \(0, 38\)"),
            (37, (38, 0), (0, 37), 200, r"expected \(38, 0\), found \(37, 0\)"),
            (37, (37, 0), (0, 37), 0, "Controller power lost"),
        ):
            responses = {
                MINER: iter((source(37), NO_ITEMS)),
                DRIVE: iter((disk(), disk(result))),
                ENERGY: iter((block_data(PROBE["CONTROLLER"], str(energy)),)),
            }
            with self.subTest(result=result, before=before, after=after, energy=energy), patch.dict(
                SCOPE, {"step": lambda *_: None}
            ), self.assertRaisesRegex(ValueError, message):
                PROBE["check"](lambda command: next(responses[command]), "writable", before, after)


if __name__ == "__main__":
    unittest.main()
