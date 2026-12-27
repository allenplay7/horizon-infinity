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
from zipfile import ZipFile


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

    def make_sources(self, *, relocated=False):
        for mod, (atlases, blocks, other) in EXPECTED.items():
            mod_assets = self.root / mod / "assets"
            if not relocated:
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

    def client_pack_entries(self):
        return {
            "pack.mcmeta": {"pack": {"description": "Workshop atlas sources"}},
            "assets/minecraft/atlases/blocks.json": {"sources": [
                {"type": "farmersdelight:layers"}, {"type": "expandeddelight:layers"},
                {"type": "toms_storage:layers"}, {"type": "things:layers"},
            ]},
            "assets/minecraft/atlases/items.json": {"sources": [
                {"type": "farmersdelight:layers"}, {"type": "expandeddelight:layers"},
            ]},
        }

    def write_client_pack(self, entries):
        path = self.root / "client-atlases.zip"
        with ZipFile(path, "w") as pack:
            for name, contents in entries:
                pack.writestr(name, json.dumps(contents))
        return path

    def skips(self, mod, index=0):
        return (f"[12:00:00] [Server thread/ERROR]: a pack's atlas file skipped: "
                f"sources[{index}]: unknown sprite source type {mod}:layers\n")

    def expected_server_log(self):
        return "".join(self.skips(mod) * count for mod, count in self.counts.items()) + SERVER_START

    def test_relocation_keeps_shared_sources_and_all_original_masks(self):
        from hashlib import sha256
        import shutil

        self.make_sources()
        tools = Path(__file__).resolve().parents[1] / "tools"
        layer = runpy.run_path(str(tools / "workshop-layers.py"))
        source_hash = runpy.run_path(str(tools / "check-trial.py"))["source_hash"]
        original = {key: source_hash(self.root / key) for key in EXPECTED}
        sources = original.copy()
        pack_pin = json.loads((tools.parent / "pack/workshop-layers.json").read_bytes())
        self.assertEqual(sha256(layer["render"]()).hexdigest(), pack_pin["resource_sha256"])
        expected = self.root / "expected"
        expected.mkdir()
        for key in EXPECTED:
            shutil.copytree(self.root / key, expected / key, ignore=shutil.ignore_patterns("atlases"))
        pins = {key: source_hash(expected / key) for key in EXPECTED}
        saved = self.root / "shared-input"
        saved.hardlink_to(self.root / "things/assets/minecraft/atlases/blocks.json")
        payload = saved.read_bytes()
        relocate = layer["relocate"]
        args = (self.root, self.root, sources, source_hash, original)
        with self.assertRaisesRegex(ValueError, "differs from pin"):
            relocate(*args, {"native": pins, "resource_sha256": "0" * 64})
        self.assertEqual({key: source_hash(self.root / key) for key in EXPECTED}, original)
        relocate(*args, pack_pin | {"native": pins})
        self.assertEqual(sources, pins)
        self.assertEqual(saved.read_bytes(), payload)
        counts, sprites = TOOL["inspect_sources"](self.root, self.root / layer["NAME"])
        self.assertEqual(counts, self.counts)
        self.assertEqual(sum(map(sum, sprites.values())), 56)

    def test_crystalite_model_and_updated_pin(self):
        from hashlib import sha256
        from zipfile import ZipFile

        base = Path(__file__).resolve().parents[1]
        layer = runpy.run_path(str(base / "tools/workshop-layers.py"))
        pin = json.loads((base / "pack/workshop-crystalite.json").read_bytes())
        data = layer["render"](crystalite=True)
        self.assertEqual(sha256(data).hexdigest(), pin["resource_sha256"])
        path = self.root / "current.zip"
        path.write_bytes(data)
        self.assertEqual(TOOL["inspect_client_pack"](path), self.counts)
        with ZipFile(path) as pack:
            entries = {k: json.loads(pack.read(k)) for k in pack.namelist()}
        key = "assets/regions_unexplored/models/block/blue_crystalite.json"
        self.assertEqual(entries[key], {"parent": "minecraft:block/ice_crystal"})
        entries[key] = {"parent": "minecraft:block/air"}
        with self.assertRaisesRegex(ValueError, "unexpected client"):
            TOOL["inspect_client_pack"](self.write_client_pack(entries.items()))
        log = self.root / "missing.log"
        log.write_text("Horizon: missing block model regions_unexplored:block/blue_crystalite: file")
        self.assertTrue(TOOL["inspect_log"](log)[1])

    def test_cinnamon_adds_only_a_block_model_to_the_crystalite_pack(self):
        from hashlib import sha256
        from zipfile import ZipFile

        base = Path(__file__).resolve().parents[1]
        render = runpy.run_path(str(base / "tools/workshop-layers.py"))["render"]
        pin = json.loads((base / "pack/workshop-cinnamon.json").read_bytes())
        old = render(crystalite=True)
        data = render(crystalite=True, cinnamon=True)
        self.assertEqual(sha256(old).hexdigest(), pin["previous_sha256"])
        self.assertEqual(sha256(data).hexdigest(), pin["resource_sha256"])
        with self.assertRaises(ValueError):
            render(cinnamon=True)
        path = self.root / "cinnamon.zip"
        path.write_bytes(data)
        self.assertEqual(TOOL["inspect_client_pack"](path), self.counts)
        with ZipFile(path) as pack:
            entries = {k: json.loads(pack.read(k)) for k in pack.namelist()}
        key = "assets/expandeddelight/models/block/cinnamon_sapling.json"
        self.assertEqual(entries[key], {"parent": "minecraft:block/cross",
                                        "textures": {"cross": "expandeddelight:block/cinnamon_sapling"}})
        previous = self.root / "crystal.zip"
        previous.write_bytes(old)
        with ZipFile(previous) as pack:
            self.assertEqual({k: v for k, v in entries.items() if k != key},
                             {k: json.loads(pack.read(k)) for k in pack.namelist()})
        log = self.root / "missing-cinnamon.log"
        log.write_text("Horizon: missing block model minecraft:builtin/generated: file")
        self.assertTrue(TOOL["inspect_log"](log)[1])
        entries[key]["parent"] = "minecraft:item/generated"
        with self.assertRaisesRegex(ValueError, "unexpected client"):
            TOOL["inspect_client_pack"](self.write_client_pack(entries.items()))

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

    def test_relocated_sources_preserve_counts_and_crc_checks(self):
        self.make_sources(relocated=True)
        pack = self.write_client_pack(self.client_pack_entries().items())
        counts, sprites = TOOL["inspect_sources"](self.root, pack)
        self.assertEqual(counts, self.counts)
        self.assertEqual(sum(sum(pair) for pair in sprites.values()), 56)
        png = self.root / "things/assets/things/textures/block/sample_1.png"
        png.write_bytes(png.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "CRC mismatch"):
            TOOL["inspect_sources"](self.root, pack)

    def test_relocated_sources_reject_remaining_native_declarations(self):
        self.make_sources()
        pack = self.write_client_pack(self.client_pack_entries().items())
        with self.assertRaisesRegex(ValueError, "native atlas declaration remains"):
            TOOL["inspect_sources"](self.root, pack)

    def test_relocated_sources_reject_missing_foreign_and_duplicate_members(self):
        self.make_sources(relocated=True)
        entries = list(self.client_pack_entries().items())
        for changed in (entries[1:], entries + [("other", {})]):
            with self.subTest(changed=changed):
                pack = self.write_client_pack(changed)
                with self.assertRaisesRegex(ValueError, "exactly pack.mcmeta"):
                    TOOL["inspect_sources"](self.root, pack)
        with self.assertWarnsRegex(UserWarning, "Duplicate name"):
            pack = self.write_client_pack(entries + entries[:1])
        with self.assertRaisesRegex(ValueError, "exactly pack.mcmeta"):
            TOOL["inspect_sources"](self.root, pack)

    def test_relocated_sources_reject_wrong_order_and_foreign_entries(self):
        self.make_sources(relocated=True)
        entries = self.client_pack_entries()
        items = "assets/minecraft/atlases/items.json"
        correct = entries[items]["sources"]
        for changed in (list(reversed(correct)), correct[:1], correct * 2,
                        correct + [{"type": "other:layers"}]):
            with self.subTest(changed=changed):
                entries[items] = {"sources": changed}
                pack = self.write_client_pack(entries.items())
                with self.assertRaisesRegex(ValueError, "unexpected client atlas sources or order"):
                    TOOL["inspect_sources"](self.root, pack)

    def test_session_needs_real_recipe_load_guest_and_no_server_errors(self):
        wasm = "[12:00:00] [Server thread/INFO]: Horizon: wasm mods loaded (15): packages 1 ms\n"
        recipes = "[12:00:01] [Server thread/INFO]: Horizon: the network recipes are built (17871 pack files, inert packs: false)\n"
        guest = "[12:00:02] [Server thread/INFO]: tester[/127.0.0.1:55226] logged in with entity id 1 at (1,2,3)\n"
        clean = wasm + SERVER_START + recipes + guest
        self.server.write_text(clean)
        self.assertFalse(TOOL["verify_session"](self.server))
        for failed in (clean.replace(guest, ""), clean.replace("false", "true"), clean.replace("(15)", "(14)"),
                       wasm + SERVER_START + guest + recipes, clean + "[12:00:03] [load-items/ERROR]: invalid recipe\n",
                       "[12:00:00] [Server thread/ERROR]: skipped advancement\n" + clean):
            self.server.write_text(failed)
            self.assertTrue(TOOL["verify_session"](self.server))

    def test_relocated_cli_requires_clean_server_and_client_logs(self):
        self.make_sources(relocated=True)
        pack = self.write_client_pack(self.client_pack_entries().items())
        self.server.write_text(SERVER_START, encoding="utf-8")
        self.client = self.root / "client.log"
        self.client.write_text("Horizon: block sprites: 56 layers\n", encoding="utf-8")
        args = [str(self.root), "--client-pack", str(pack),
                "--client-log", str(self.client), "--server-log", str(self.server)]
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(TOOL["main"](args), 0)
        self.assertIn("Dedicated log: no atlas skips", output.getvalue())
        self.server.write_text(self.skips("things") + SERVER_START, encoding="utf-8")
        self.client.write_text("Horizon: missing sprite things:block/gleaming_ore\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(TOOL["main"](args), 1)
        self.assertIn("Unexpected atlas diagnostic", output.getvalue())
        self.assertIn("Unexpected client sprite diagnostic", output.getvalue())


if __name__ == "__main__":
    unittest.main()
