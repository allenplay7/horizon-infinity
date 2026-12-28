import contextlib
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
import os
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile


TOOL = runpy.run_path(str(Path(__file__).with_name("build-regions-noise.py")))
MATERIALIZE = TOOL["materialize"]
MAIN = TOOL["main"]
MANIFEST = "horizon-mod.toml"
SHIELD = "data/regions_unexplored/worldgen/noise/shield.json"
WEIGHTED = "data/regions_unexplored/worldgen/noise/weighted.json"


def fixture():
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, 'id = "regions_unexplored"\nversion = "0.5.12"\nside = "both"\n')
        archive.writestr(SHIELD, '{"firstOctave":-5,"amplitudes":[1,1,1]}')
        archive.writestr(WEIGHTED, '{"firstOctave":0,"amplitudes":[1]}')
        archive.writestr("data/regions_unexplored/worldgen/biome/shield.json", b'{"features":[]}')
        archive.writestr("assets/regions_unexplored/lang/en_us.json", b'{"test":"untouched"}')
        archive.comment = b"stock comment"
    return buffer.getvalue()


class RegionsNoiseTests(unittest.TestCase):
    def setUp(self):
        self.stock = fixture()
        mock_pin = patch.dict(MATERIALIZE.__globals__, STOCK_SHA256=sha256(self.stock).hexdigest())
        mock_pin.start()
        self.addCleanup(mock_pin.stop)

    def test_only_noises_and_version_change(self):
        result = MATERIALIZE(self.stock)
        self.assertEqual(result, MATERIALIZE(self.stock))
        with ZipFile(BytesIO(self.stock)) as stock, ZipFile(BytesIO(result)) as candidate:
            self.assertEqual(candidate.namelist(), stock.namelist())
            self.assertEqual(candidate.comment, stock.comment)
            changed = {name for name in stock.namelist() if stock.read(name) != candidate.read(name)}
            self.assertEqual(changed, {SHIELD, WEIGHTED, MANIFEST})
            self.assertEqual(tomllib.loads(candidate.read(MANIFEST).decode()), {
                "id": "regions_unexplored", "side": "both", "version": "0.5.12+infinity.1"
            })
            for path, first_octave, count in [(SHIELD, -5, 3), (WEIGHTED, 0, 1)]:
                with self.subTest(path=path):
                    noise = json.loads(candidate.read(path))
                    self.assertEqual(noise["base_octave"], first_octave)
                    self.assertEqual(noise.get("octave_count", 1), count)
                    self.assertEqual(noise.get("amplitude_modifiers", [1.0] * count), [1.0] * count)
                    self.assertTrue(noise.get("normalize", True))
                    # For unit modifiers, the new normalized amplitude is
                    # the sum of octave weights divided by their deviation.
                    weights = [0.5 ** index for index in range(count)]
                    spread = 0.2702247831245211 * math.sqrt(2 * sum(w * w for w in weights))
                    normalized = sum(weights) / (3 * spread)
                    legacy = 0.5 / (3 * 0.1 * (1 + 1 / count))
                    self.assertAlmostEqual(noise["base_amplitude"] * normalized, legacy, places=14)

    def test_unknown_archive_refused(self):
        with self.assertRaisesRegex(ValueError, "exact stock"):
            MATERIALIZE(self.stock + b"wrong digest")

    def test_cli_keeps_existing_output_and_stock(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "stock.hmod"
            output = Path(directory) / "trial.hmod"
            source.write_bytes(self.stock)
            with contextlib.redirect_stdout(StringIO()):
                MAIN([str(source), str(output)])
            first = output.read_bytes()
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                MAIN([str(source), str(output)])
            self.assertEqual(output.read_bytes(), first)
            self.assertEqual(source.read_bytes(), self.stock)


@unittest.skipUnless(os.getenv("INFINITY_OUTLANDS_CPU_DIR"), "requires stopped Workshop server captures")
class WorkshopNoiseTrial(unittest.TestCase):
    def test_stock_trial_and_restored_host(self):
        qa = Path(os.environ["INFINITY_OUTLANDS_CPU_DIR"])
        pair = qa / "workshop-core-pair"
        prepared = json.loads((pair / "noise1-expected.json").read_bytes())
        hashes = [value for key, value in prepared.items() if key.endswith("regions_unexplored.hmod")]
        self.assertEqual(hashes, [sha256((qa / "regions-v1.hmod").read_bytes()).hexdigest()] * 3)
        for phase, count in (("stock", 1), ("candidate", 0), ("back", 1)):
            with self.subTest(phase=phase):
                log = (pair / f"noise1-{phase}.log").read_text(encoding="utf8")
                self.assertIn("Horizon: content from 105 mod(s)", log)
                self.assertIn("worldgen data loaded", log)
                self.assertIn("Saving worlds", log)
                self.assertEqual(log.count("invalid world generation field: base_octave"), count)
                if phase == "candidate":
                    self.assertIn("regions_unexplored, saved with 0.5.12, now 0.5.12+infinity.1", log)
                    self.assertNotIn("Horizon: mod regions_unexplored:", log)
                elif phase == "back":
                    self.assertIn("regions_unexplored, saved with 0.5.12+infinity.1, now 0.5.12", log)
        before, after = [json.loads((pair / name).read_bytes())
                         for name in ("noise1-world.json", "noise1-back-world.json")]
        self.assertEqual(before["datapacks"], after["datapacks"])
        self.assertIn("14 data pack(s) enabled", after["datapacks"])
