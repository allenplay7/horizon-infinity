import importlib.util
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


script = Path(__file__).resolve().parents[1] / "tools" / "probe-native.py"
spec = importlib.util.spec_from_file_location("probe_native", script)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class DisposableServerTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.marker = self.directory / probe.MARKER
        self.config = self.directory / "server.toml"
        self.world = self.directory / probe.WORLD
        self.world.mkdir()
        (self.world / "level.dat").touch()
        self.config.write_text('[server]\nbind = "127.0.0.1"\n[world]\nname = "InfinityLocal"\n')
        self.marker.write_text(probe.marker_text(self.directory))

    def test_accepts_marked_loopback_world(self):
        self.assertEqual(probe.guard(self.directory), self.directory)

    def test_refuses_missing_or_copied_marker(self):
        self.marker.unlink()
        with self.assertRaisesRegex(probe.ProbeError, "Missing local marker"):
            probe.guard(self.directory)
        self.marker.write_text(probe.marker_text(self.directory / "other"))
        with self.assertRaisesRegex(probe.ProbeError, "must match"):
            probe.guard(self.directory)

    def test_refuses_public_or_mismatched_world(self):
        config = self.config.read_text()
        self.config.write_text(config.replace("127.0.0.1", "0.0.0.0"))
        with self.assertRaisesRegex(probe.ProbeError, "loopback"):
            probe.guard(self.directory)
        self.config.write_text(config.replace("InfinityLocal", "production"))
        with self.assertRaisesRegex(probe.ProbeError, "configured test world"):
            probe.guard(self.directory)

    def test_refuses_stale_generated_properties(self):
        (self.directory / "server.properties").write_text(
            "server-ip=127.0.0.1\nlevel-name=other\n"
        )
        with self.assertRaisesRegex(probe.ProbeError, "disagrees"):
            probe.guard(self.directory)

    def test_console_keeps_command_as_one_argument(self):
        executable = self.directory / "horizon-server.exe"
        executable.touch()
        console = probe.Console(executable, self.directory)
        command = 'setblock 1 2 3 minecraft:chest{LootTable:"minecraft:chests/simple_dungeon"}'
        with patch.object(probe.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "Changed the block\n", "")
            self.assertEqual(console.run(command), "Changed the block")
        self.assertEqual(run.call_args.args[0], [
            str(executable), "--dir", str(self.directory), "cmd", command,
        ])

    def test_console_rejects_vanilla_failure_with_zero_exit_code(self):
        executable = self.directory / "horizon-server.exe"
        executable.touch()
        console = probe.Console(executable, self.directory)
        with patch.object(probe.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "Test failed\n", "")
            with self.assertRaisesRegex(probe.ProbeError, "Test failed"):
                probe.require_item(console, probe.SMELTER, 1, "iron_ingot", 2)


class ClaimTests(unittest.TestCase):
    one = "10000000-0000-0000-0000-000000000001"
    two = "20000000-0000-0000-0000-000000000002"

    def test_claims_require_independent_players_and_matching_owners(self):
        console = Mock()
        console.expect.return_value = (
            f"There are 2 of a max of 20 players online: TestOne ({self.one}), TestTwo ({self.two})"
        )
        online = probe.player_uuids(console)
        console.expect.side_effect = [
            "Lootr minecraft:overworld 4 64 3: 2 claims, refresh at disabled, decay at disabled.",
            "2 saved claim markers, 2 shown.\n"
            f"Claim owner UUID: {self.one.replace('-', '')}\n"
            f"Claim owner UUID: {self.two.replace('-', '')}\n",
        ]
        with patch("builtins.print"):
            probe.verify_lootr(console, online)

        console.expect.side_effect = [
            "Lootr minecraft:overworld 4 64 3: 2 claims, refresh at disabled, decay at disabled.",
            "2 saved claim markers, 2 shown.\n"
            f"Claim owner UUID: {self.one.replace('-', '')}\n" * 2,
        ]
        with self.assertRaisesRegex(probe.ProbeError, "do not match"):
            probe.verify_lootr(console, online)


class SurvivalPowerTests(unittest.TestCase):
    def test_fixture_seeds_coal_and_raw_ore_without_using_creative_power(self):
        console = Mock()
        with patch("builtins.print"):
            probe.setup_survival_power(console)
        placements = console.setblock.call_args_list
        self.assertTrue(all("creative" not in str(call) for call in placements))
        self.assertIn("basic_universal_cable", placements[-2].args[1])
        self.assertIn('id:"minecraft:coal",count:64', placements[-1].args[1])
        self.assertIn('id:"minecraft:raw_iron",count:3', placements[-3].args[1])
        self.assertIn("mekanism_routing:", placements[-3].args[1])

    def test_verifies_ejected_recipe_output_and_consumed_inputs(self):
        console = Mock()
        with patch("builtins.print"):
            probe.verify_survival_power(console)
        commands = [call.args[0] for call in console.expect.call_args_list]
        self.assertIn('id:"mekanism:dust_iron",count:4', commands[0])
        self.assertIn(probe.ENRICHMENT_OUTPUT, commands[0])
        self.assertIn(f"execute unless data block {probe.HEAT_GENERATOR} Items[0]", commands)
        self.assertIn(f"execute unless data block {probe.ENRICHMENT} Items[0]", commands)
        self.assertIn(f"execute unless data block {probe.ENRICHMENT_OUTPUT} Items[1]", commands)


if __name__ == "__main__":
    unittest.main()
