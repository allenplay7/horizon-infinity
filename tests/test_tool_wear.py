"""Only verified client archives can provide the wear warning."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/tool-wear.py"))
PIN = json.loads((ROOT / "pack/tool-wear.json").read_bytes())
BASE = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")) / PIN["file"]


class WearTests(unittest.TestCase):
    def test_reviewed_pins(self):
        self.assertEqual(PIN, TOOL["OPTIONS"]["tool_wear_pin"](ROOT, TOOL["STOCK"]))
        self.assertEqual(TOOL["STOCK"]["side"], "client")
        for extension in ("patch", "delta"):
            data = (ROOT / "integrations/wear" / ("wear." + extension)).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), PIN[extension + "_sha256"])
        row = json.loads((ROOT / "database/workshop-config-index.json").read_bytes())
        variant = row["packages"]["durabilityviewer"][PIN["version"]]
        self.assertEqual(variant["local_variant"]["replaces_version"], PIN["source"]["version"])

    def test_two_survival_guests(self):
        data = json.loads((ROOT / "tests/tool-wear.json").read_bytes())
        self.assertEqual(data["clients"], [PIN["source"]["version"], PIN["version"]])
        counts = data["solo_red_pixels"]
        self.assertGreater(counts["soloWear"], 0)
        self.assertGreater(counts["soloLast"], 0)
        self.assertEqual(counts["soloGone"], 0)
        first = data["first_warning_pixels"]
        for stage, damage, count, color in (
            ("healthy", 1550, 1, None), ("yellow", 1551, 2, "yellow"),
            ("red", 1559, 2, "red"), ("clear", 1559, 2, None),
            ("custom", 1551, 2, "yellow"), ("sixslots", 1551, 2, "yellow"),
            ("lasttwo", 1559, 2, "red"), ("left1", 1560, 3, "red"), ("left0", None, 4, None),
        ):
            with self.subTest(stage=stage):
                self.assertEqual(data["server"][stage], [{"damage": damage, "cobble": count}] * 2)
                rows = [r for r in first if r["stage"] == stage]
                self.assertEqual([r["view"] for r in rows], [0, 1])
                for row in rows:
                    for ink in ("yellow", "red"):
                        self.assertEqual(row[ink] > 0, row["view"] == 1 and ink == color)
        for event, left in (("break", 10), ("mine1", 1), ("mine0", 0)):
            pair = data["mining"][event]
            self.assertEqual(len(pair), 2)
            for attempt in pair:
                self.assertEqual(attempt["block_before"], "minecraft:stone")
                self.assertEqual(attempt["block"], "minecraft:air")
                self.assertEqual(attempt["picked_up"]["minecraft:cobblestone"], 1)
                if left:
                    self.assertEqual(attempt["held"]["durability_left"], left)
                else:
                    self.assertIsNone(attempt["held"])
                    self.assertEqual(attempt["picked_up"]["minecraft:diamond_pickaxe"], -1)

    def test_reject_changed_input(self):
        with self.assertRaisesRegex(ValueError, "input"):
            TOOL["payload"](b"not the reviewed client mod")

    @unittest.skipUnless(BASE.is_file(), "stock archive is checked separately by verify-workshop")
    def test_restore_client(self):
        patched = TOOL["payload"](BASE.read_bytes())
        with ZipFile(BytesIO(patched)) as archive:
            contents = archive.read("src/lib.rs")
            self.assertIn(b"host.local_equipment(", contents)
            self.assertNotIn(b".inventory_slots(", contents)
            self.assertIn(b"item_stack(&stack, [x, y], 16.0)", contents)
            self.assertIn(b"WARNING_LIMIT: u32 = 10", contents)
            self.assertEqual(archive.read("LICENSE"), (ROOT / "integrations/wear/LICENSE").read_bytes())
        with self.assertRaisesRegex(ValueError, "input"):
            TOOL["payload"](patched)


if __name__ == "__main__":
    unittest.main()
