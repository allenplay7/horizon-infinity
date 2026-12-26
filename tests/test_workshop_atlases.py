"""Offline coverage for the reviewed Workshop atlas and log contract."""
from collections import Counter
from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
import zlib


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/check-workshop-atlases.py"))
EXPECTED = TOOL["EXPECTED"]
SERVER_START = "[12:00:01] [Server thread/INFO]: Starting minecraft server version 26.4.1\n"


class WorkshopAtlasTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.counts = Counter({mod: len(record[0]) for mod, record in EXPECTED.items()})
        self.server = self.root / "server.log"
        self.client = self.root / "client.log.gz"

    def make_sources(self):
        for mod, (atlases, blocks, other) in EXPECTED.items():
            mod_assets = self.root / mod / "assets"
            definitions = mod_assets / "minecraft/atlases"
            definitions.mkdir(parents=True)
            for atlas in atlases:
                data = {"sources": [{"type": f"{mod}:layers"}]}
                (definitions / f"{atlas}.json").write_text(json.dumps(data), encoding="utf-8")
            masks = {}
            assets = mod_assets / mod
            for folder, count in (("block", blocks), ("item", other)):
                for index in range(count):
                    sprite = f"{folder}/sample_{index}"
                    payload = b"\x89PNG\r\n\x1a\n" + sprite.encode()
                    mask = assets / "textures" / (sprite + ".png")
                    mask.parent.mkdir(parents=True, exist_ok=True)
                    mask.write_bytes(payload)
                    masks[sprite] = {"crc": zlib.crc32(payload)}
            (assets / "layers.json").write_text(json.dumps(masks), encoding="utf-8")

    def skips(self, mod, index=0):
        return (f"[12:00:00] [Server thread/ERROR]: a pack's atlas file skipped: "
                f"sources[{index}]: unknown sprite source type {mod}:layers\n")

    def expected_server_log(self):
        return "".join(self.skips(mod) * count for mod, count in self.counts.items()) + SERVER_START

    def test_source_counts_and_crc(self):
        self.make_sources()
        counts, sprites = TOOL["inspect_sources"](self.root)
        self.assertEqual(counts, self.counts)
        self.assertEqual(sum(sum(pair) for pair in sprites.values()), 56)
        png = self.root / "things/assets/things/textures/block/sample_1.png"
        png.write_bytes(png.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "CRC mismatch"):
            TOOL["inspect_sources"](self.root)

    def test_rejects_extra_native_layer_and_wrong_mask_count(self):
        self.make_sources()
        extra = self.root / "things/assets/minecraft/atlases/items.json"
        extra.write_text('{"sources":[{"type":"unexpected:layers"}]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unexpected layered atlas source"):
            TOOL["inspect_sources"](self.root)
        extra.unlink()
        layers = self.root / "things/assets/things/layers.json"
        layers.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "expected 2 block"):
            TOOL["inspect_sources"](self.root)

    def test_dedicated_requires_exact_counts_one_early_startup(self):
        good = self.expected_server_log()
        self.server.write_text(good, encoding="utf-8")
        self.assertEqual(TOOL["inspect_log"](self.server, dedicated=True, expected=self.counts), (self.counts, []))
        for changed in (
            self.skips("farmersdelight") + good,
            good.replace(self.skips("things"), ""),
            good + good,
            good.replace(self.skips("things"), self.skips("things", index=1)),
            good + self.skips("unknown"),
            good + self.skips("things"),
        ):
            with self.subTest(changed=changed):
                self.server.write_text(changed, encoding="utf-8")
                _, errors = TOOL["inspect_log"](self.server, dedicated=True, expected=self.counts)
                self.assertTrue(errors)

    def test_client_rejects_atlas_skips_and_missing_sprites(self):
        with gzip.open(self.client, "wt", encoding="utf-8") as stream:
            stream.write("Horizon: block sprites: 56 layers\n")
            stream.write("Horizon: runtime sprite miner:gui/known skipped: the texture already exists\n")
        self.assertEqual(TOOL["inspect_log"](self.client), (Counter(), []))
        with gzip.open(self.client, "at", encoding="utf-8") as stream:
            stream.write(self.skips("things"))
            stream.write("Horizon: missing sprite things:block/gleaming_ore\n")
            stream.write("Horizon: texture things:block/unexpected not found\n")
        _, errors = TOOL["inspect_log"](self.client)
        self.assertEqual(len(errors), 3)

    def test_cli_checks_both_roles(self):
        self.make_sources()
        self.server.write_text(self.expected_server_log(), encoding="utf-8")
        with gzip.open(self.client, "wt", encoding="utf-8") as stream:
            stream.write("Horizon: block sprites: 56 layers\n")
        args = [str(self.root), "--client-log", str(self.client), "--server-log", str(self.server)]
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(TOOL["main"](args), 0)
        self.assertIn("6 expected atlas skips", output.getvalue())


if __name__ == "__main__":
    unittest.main()
