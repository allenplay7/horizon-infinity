import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "tests/max-xnet-route.json").read_bytes())


class XNetRouteTests(unittest.TestCase):
    def test_cobblestone_moves_only_when_enabled(self):
        lock = json.loads((ROOT / "registry/max-xnet-items-trial.json").read_bytes())
        self.assertEqual((REPORT["version"], REPORT["sha256"]), (lock["version"], lock["sha256"]))
        rows = REPORT["checkpoints"]
        self.assertEqual([r["stamp"] for r in rows], ["paused", "filtered", "queued", "queued", "resumed"])
        self.assertEqual([r["enabled"] for r in rows], [False, True, False, False, True])
        self.assertEqual([r["operations"] for r in rows], [0, 8, 8, 0, 4])
        for row, source, output in zip(rows, [8, 0, 4, 4, 0], [0, 8, 8, 8, 12], strict=True):
            expected = {"minecraft:dirt": 3}
            if source:
                expected["minecraft:cobblestone"] = source
            self.assertEqual(row["source"], expected)
            self.assertEqual(row["destination"], {"minecraft:cobblestone": output} if output else {})
        self.assertEqual(rows[2]["energy"], rows[3]["energy"])
        self.assertEqual([r["phase"] for r in rows], ["craft"] * 3 + ["reopen"] * 2)
        self.assertEqual((REPORT["awards"], REPORT["claims"]), (22, 100))

    @unittest.skipUnless(shutil.which("node"), "Node.js required for offline JS checks")
    def test_example_replays_recorded_commands_and_handles_negative_coordinates(self):
        plan = (ROOT / "progression/atlas-xnet.js").read_text(encoding="utf8")
        cases = [list(map(str, REPORT["controller"])), ["-24", "-18", "-10"],
                 ["", "0", "0"], ["0", "1.5", "0"], ["29999997", "0", "0"],
                 ["5", "0", "1 execute"], ["0", "-1", "-29999999"]]
        script = plan + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(networkPlan)))"
        result = subprocess.run(["node", "-"], input=script.encode(), capture_output=True, check=True)
        workshop, negative, *invalid = json.loads(result.stdout)
        self.assertEqual(workshop["commands"], ["/" + cmd for cmd in REPORT["commands"]])
        self.assertEqual(workshop["at"], [
            "190 110 171", "191 110 171", "192 110 171", "193 110 171",
            "194 110 171", "189 110 172", "190 110 172", "191 110 172",
        ])
        self.assertEqual(negative["commands"], [
            "/xnet connector -24 -18 -10 0 -24 -18 -11 west ext",
            "/xnet connector -24 -18 -10 0 -22 -18 -11 east ins",
        ])
        self.assertEqual(invalid, [None] * len(invalid))
