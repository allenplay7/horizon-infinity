"""A full package count cannot prove that the a397cae WASM graph loaded."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parents[1] / "tools"
CHECK = runpy.run_path(str(TOOLS / "max_registered.py"))
JADE = runpy.run_path(str(TOOLS / "max_jade.py"))
TAB = CHECK["TAB"]
REFUSAL = "wasm mod infinity_workshop_capstone refused: needs infinity_expedition =0.1.0, which isn't installed"
CONTENT = "Horizon: content from 105 mod(s) in lab/mod-content/1234567890abcdef"


class LoaderControl(unittest.TestCase):
    def test_candidates_with_more_exact_public_files_can_still_break_terrain(self):
        control = json.loads(Path(__file__).with_name("max-loader-control.json").read_bytes())
        current, trial = control["preview"], control["trial"]
        self.assertEqual(current["version"], TAB["metadata"]("official-five")["version"])
        self.assertEqual((current["client"], current["server"]), (119, 104))
        self.assertEqual({k: v["ore_features"] for k, v in current["terrain_both"].items()},
                         {"overworld": 11, "the_nether": 8, "the_end": 9})
        self.assertEqual((trial["verified_archives"], trial["official_files"]), (119, 90))
        self.assertEqual(set(trial["replacements"]), {"infinity_workshop_capstone", "silentgems"})
        self.assertTrue(trial["refusal"].startswith(REFUSAL))
        self.assertIn("infinity_expedition", trial["dependency_error"])
        self.assertEqual(trial["missing_mods"], ["infinity_workshop_capstone"])
        self.assertEqual((trial["registered_mod_count"], trial["unresolved"]), (103, 28))
        self.assertFalse(trial["added_world_data_packs"])
        self.assertEqual((trial["exit"], trial["supplied_ore"]), (0, 0))
        self.assertEqual(sum(d["full_chunks"] for d in trial["dimension_ore"].values()), 209)
        for dimension in trial["dimension_ore"].values():
            self.assertEqual(dimension["ore_counts"], {})


class LoaderGraph(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / "horizon-mods").mkdir()
        self.pins = {"reactor": {"kind": "native-mod"}}

    def module(self, key, wasm=False, needs=()):
        self.pins[key] = {"kind": "mod"}
        manifest = [f'id = "{key}"', 'version = "0.1.0"']
        if wasm:
            manifest.append("[wasm]")
        if needs:
            manifest.append("[dependencies]")
            manifest.extend(f'{dep} = "=0.1.0"' for dep in needs)
        with ZipFile(self.home / "horizon-mods" / (key + ".hmod"), "w") as z:
            z.writestr("horizon-mod.toml", "\n".join(manifest))

    def test_data_dependency_cannot_supply_wasm(self):
        self.module("infinity_expedition")
        self.module("infinity_workshop_capstone", wasm=True, needs=["infinity_expedition"])
        with self.assertRaisesRegex(ValueError, "infinity_workshop_capstone.*infinity_expedition"):
            TAB["check_wasm_dependencies"](self.home, self.pins)

    def test_data_consumers_and_executable_dependencies(self):
        self.module("expedition")
        self.module("capstone", needs=["expedition"])
        self.module("plugin", wasm=True, needs=["reactor", "companion"])
        self.module("companion", wasm=True)
        TAB["check_wasm_dependencies"](self.home, self.pins)

    def test_complete_launch_logs_can_still_hide_a_refused_module(self):
        server = "\n".join([CONTENT, "Horizon: wasm mods loaded (15): initialized",
                             "[Server thread/INFO]: Done (70s)!", "[Server thread/INFO]: Saving worlds"])
        client = CONTENT + "\nHorizon: first frame after 10 ms"
        for prefix in ("", "Horizon: "):
            refused = prefix + REFUSAL + "\n"
            with self.assertRaisesRegex(ValueError, "clean dedicated"):
                CHECK["server_cache"](refused + server)
            with self.assertRaisesRegex(ValueError, "refused a WASM"):
                JADE["session_cache"](self.home, refused + client)
        chat = "[Server thread/INFO]: <Player> " + REFUSAL + "\n"
        self.assertEqual(CHECK["server_cache"](chat + server), "1234567890abcdef")
        self.assertEqual(JADE["session_cache"](self.home, chat + client).name, "1234567890abcdef")


if __name__ == "__main__":
    unittest.main()
