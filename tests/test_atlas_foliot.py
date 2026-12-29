"""Offline checks for the annotated Occultism circle and the two binding books."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / "progression"


class FoliotGuideTests(unittest.TestCase):
    def test_layout_matches_summon_foliot_with_four_nearby_offerings(self):
        script = (SRC / "atlas-foliot.js").read_text(encoding="utf8")
        rows = re.findall(r"^  '([.WCGTHDB]{9})'", script, re.MULTILINE)
        self.assertEqual(len(rows), 9)
        pieces = {(x - 4, z - 4): c for z, row in enumerate(rows)
                  for x, c in enumerate(row) if c != "."}
        self.assertEqual(len(pieces), 33)
        self.assertEqual(pieces.pop((0, 0)), "G")
        for x in (-1, 1):
            for z in (-1, 1):
                self.assertEqual(pieces.pop((x, z)), "C")
        for point, offering in {(0, -4): "B", (-4, 0): "T", (4, 0): "D", (0, 4): "H"}.items():
            self.assertEqual(pieces.pop(point), offering)
        marks = {(x, z) for x in range(-3, 4) for z in range(-3, 4)
                 if (x or z) and (x * z == 0 or abs(x) + abs(z) == 4)}
        self.assertEqual(pieces, {pt: "W" for pt in marks})

    def test_exact_ingredients_and_yields(self):
        entries = json.loads((SRC / "atlas-recipes.json").read_bytes())["arcane_network"]
        self.assertEqual(len(entries), 7)
        self.assertEqual([r["yield"] for r in entries], [1] * 7)
        def item(key):
            return "occultism:" + key
        def shaped(name, pattern, **keys):
            r, = [r for r in entries if r["result"] == item(name)]
            self.assertFalse(r.get("shapeless"))
            self.assertEqual(r["grid"], [keys.get(c) for c in pattern])
        def shapeless(name, *ingredients):
            r, = [r for r in entries if r["result"] == item(name)]
            self.assertTrue(r["shapeless"])
            self.assertCountEqual(filter(None, r["grid"]), ingredients)

        shapeless("dictionary_of_spirits", item("datura_seeds"), "minecraft:book")
        shaped("sacrificial_bowl", "o oooo   ", o=item("otherstone"))
        shaped("golden_sacrificial_bowl", "ggggbgggg", g="minecraft:gold_ingot", b=item("sacrificial_bowl"))
        shaped("chalk_white_impure", "ba ba ba ", b=item("burnt_otherstone"), a=item("otherworld_ashes"))
        shaped("brush", "pppwws   ", p="minecraft:oak_planks", w="minecraft:white_wool", s="minecraft:string")
        shaped("book_of_binding_foliot", "idfdtd d ", i=item("purified_ink"), d="minecraft:blue_dye",
               f=item("awakened_feather"), t=item("taboo_book"))
        shapeless("book_of_binding_bound_foliot", item("book_of_binding_foliot"), item("dictionary_of_spirits"))

    @unittest.skipUnless(shutil.which("node"), "Node.js required for offline JS checks")
    def test_all_layout_and_crafting_sprites_render(self):
        files = ["icons", "farm-icons", "machines", "arcane-icons", "foliot"]
        script = "\n".join((SRC / f"atlas-{key}.js").read_text(encoding="utf8") for key in files)
        entries = json.loads((SRC / "atlas-recipes.json").read_bytes())["arcane_network"]
        ids = sorted({v.split(":")[1] for entry in entries for v in [entry["result"], *entry["grid"]] if v})
        script += "\nconst ids=" + json.dumps(ids) + """
for(const name of [...ids,...Object.values(foliotTiles).map(row=>row[0])]){
  const svg=pixel(name)
  if(!svg.includes('<path')||svg.includes('undefined'))throw Error(name)
}
"""
        subprocess.run(["node", "-"], input=script.encode(), check=True)
