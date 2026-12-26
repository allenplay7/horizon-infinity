import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "probe-storage.py"
SPEC = importlib.util.spec_from_file_location("probe_storage", SCRIPT)
storage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(storage)


class StorageProbeTests(unittest.TestCase):
    def setUp(self):
        self.console = Mock()
        printer = patch("builtins.print")
        printer.start()
        self.addCleanup(printer.stop)

    def test_setup_seeds_only_raw_iron_and_an_empty_cell(self):
        storage.setup(self.console)
        blocks = [(call.args[0], call.args[1]) for call in self.console.setblock.call_args_list]
        self.assertIn((storage.HOPPER, "minecraft:hopper[facing=east]"), blocks)
        self.assertTrue(any(position == storage.FEED and 'id:"minecraft:raw_iron",count:2' in block
                            for position, block in blocks))
        self.assertTrue(any(position == storage.DRIVE and 'id:"ae2:item_storage_cell_1k",count:1' in block
                            for position, block in blocks))
        self.assertFalse(any("ae2:cell" in block or "minecraft:iron_ingot" in block for _, block in blocks))
        self.assertFalse(any("ae2:import_bus" in block or "ae2:export_bus" in block for _, block in blocks))

    def test_import_requires_hopper_delivery_and_an_empty_cell_before_placing_bus(self):
        storage.enable_import(self.console)
        commands = [call.args[0] for call in self.console.expect.call_args_list]
        self.assertTrue(any(f"if data block {storage.TRANSFER} " in command
                            and 'id:"minecraft:iron_ingot",count:2' in command for command in commands))
        self.assertIn(f"execute unless data block {storage.DRIVE} {storage.STOCK}", commands)
        self.console.setblock.assert_called_once_with(storage.IMPORT, "ae2:import_bus[facing=west]")

    def test_import_accepts_exact_cell_payload_and_export_configures_filter(self):
        self.console.expect.return_value = (
            '39, 68, 7 has the following block data: {k: ["minecraft:iron_ingot|0|0|"], a: [L; 2L]}'
        )
        storage.enable_export(self.console)
        self.console.setblock.assert_called_once_with(
            storage.EXPORT,
            'ae2:export_bus[facing=east]{ae2_filter:{id:"minecraft:iron_ingot",count:1}}',
        )

    def test_wrong_item_or_amount_blocks_export(self):
        for payload in (
            '{k: ["minecraft:copper_ingot|0|0|"], a: [L; 2L]}',
            '{k: ["minecraft:iron_ingot|0|0|"], a: [L; 20L]}',
            '{k: ["minecraft:iron_ingot|0|0|","minecraft:copper_ingot|0|0|"], a: [L; 2L, 1L]}',
        ):
            with self.subTest(payload=payload):
                self.console.expect.return_value = payload
                with self.assertRaisesRegex(storage.native.ProbeError, "Expected exactly 2 iron ingots"):
                    storage.enable_export(self.console)
                self.console.setblock.assert_not_called()

    def test_export_checks_destination_and_drained_cell(self):
        storage.verify_export(self.console)
        commands = [call.args[0] for call in self.console.expect.call_args_list]
        self.assertTrue(any(f"if data block {storage.OUTPUT} " in command
                            and 'id:"minecraft:iron_ingot",count:2' in command for command in commands))
        self.assertIn(f"execute unless data block {storage.OUTPUT} Items[1]", commands)
        self.assertIn(f"execute unless data block {storage.DRIVE} {storage.STOCK}", commands)
        self.console.setblock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
