"""Test the offline Compact Blocks migration preflight with disposable Anvil saves."""
import gzip
import json
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import runpy
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID
import zlib


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/check-compression-migration.py"))
NBT = runpy.run_path(str(ROOT / "integrations/materials/test_horizon_chunks.py"))
compound, nbt_list, palette, region_record, section, text = (
    NBT[name] for name in ("compound", "nbt_list", "palette", "region_record", "section", "text")
)
CHUNK = (-1, 33)
PLAYER = UUID("02d42dc6-811a-42c7-bda9-32b2d4e74183")
SAMPLE = tuple(f"compact_blocks:{prefix}tuff" for prefix in TOOL["TIERS"])
ALL_IDS = tuple(TOOL["ITEM_TIERS"])
OVERLAY = TOOL["OVERLAY"]
CACHE = Path(os.environ.get("INFINITY_CACHE", ROOT / ".cache"))
CANDIDATE = Path(os.environ.get("INFINITY_COMPACT_CANDIDATE", CACHE / "compact_blocks-0.1.1.hmod"))


def root(*fields):
    return b"\x0a\0\0" + compound(*fields)


def integer(key, n):
    return 3, key, struct.pack(">i", n)


def stack(slot, name, count, *, marked=False):
    fields = [(1, "Slot", struct.pack(">b", slot)), (8, "id", text(name))]
    if count is not None:
        fields.append(integer("count", count))
    if marked:
        fields.append((10, "components", compound(
            (10, "minecraft:custom_data", compound((8, "marker", text("migration")))),
        )))
    return compound(*fields)


def fixture(world, overlay, *, changed=None, reverse=False):
    packs = world / "datapacks"
    packs.mkdir(parents=True, exist_ok=True)
    (packs / OVERLAY).write_bytes(overlay)
    enabled = [] if changed == "disabled overlay" else [text("file/" + OVERLAY)]
    (world / "level.dat").write_bytes(gzip.compress(root(
        (10, "Data", compound((10, "DataPacks", compound((9, "Enabled", nbt_list(8, *enabled)))))),
    )))
    ids = list(ALL_IDS)
    if changed == "missing placement":
        ids.pop()
    if changed == "unknown placement":
        ids[-1] = "compact_blocks:unregistered"
    chest = "minecraft:air" if changed == "ghost container" else "minecraft:chest"
    chest_index = len(ALL_IDS)
    block_ids = ids + ["minecraft:air"] * (4096 - len(ids))
    block_ids[chest_index] = chest
    position = (CHUNK[0] * 16 + chest_index % 16, 192 + chest_index // 256, CHUNK[1] * 16 + chest_index // 16 % 16)
    ordered = sorted(set(block_ids), reverse=reverse)
    indices = [ordered.index(name) for name in block_ids]
    bits = max(4, (len(ordered) - 1).bit_length())
    data = section(12, palette([compound((8, "id", text(name))) for name in ordered],
                              bits, indices, item=10), palette([text("minecraft:plains")]))
    chest_stacks = [stack(slot, name, 11 + slot, marked=slot == 0 and changed != "lost component")
                    for slot, name in enumerate(SAMPLE)]
    if changed == "moved container slot":
        chest_stacks[-1] = stack(5, SAMPLE[-1], 13)
    if reverse:
        chest_stacks.reverse()
    chest_entity = compound(
        (8, "id", text("minecraft:chest")), *(integer(axis, n) for axis, n in zip("xyz", position, strict=True)),
        (9, "Items", nbt_list(10, *chest_stacks)),
    )
    raw = root(
        integer("xPos", CHUNK[0]), integer("zPos", CHUNK[1]), integer("DataVersion", 5141),
        (8, "status", text("minecraft:full")), (9, "sections", nbt_list(10, data)),
        (9, "block_entities", nbt_list(10, chest_entity)),
    )
    region = world / "dimensions/minecraft/overworld/region/r.-1.1.mca"
    region.parent.mkdir(parents=True, exist_ok=True)
    codec, payload = (1, gzip.compress(raw)) if reverse else (2, zlib.compress(raw))
    region_record(region, codec, payload)

    player_path = world / "players" / "data" / f"{PLAYER}.dat"
    player_path.parent.mkdir(parents=True, exist_ok=True)
    player_stacks = [stack(0, SAMPLE[0], None), stack(1, SAMPLE[1], 6 if changed == "lost player item" else 7)]
    if changed != "missing player tier":
        player_stacks.append(stack(2, SAMPLE[2], 17))
    if changed == "duplicate player slot":
        player_stacks.append(stack(2, SAMPLE[2], 17))
    player_path.write_bytes(gzip.compress(root((9, "Inventory", nbt_list(10, *player_stacks)))))
    return region, player_path


class SaveFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.before = self.folder / "before"
        self.after = self.folder / "after"
        self.overlay = b"pinned test compression overlay"
        self.enterContext(patch.dict(TOOL["LOCK"]["overlay"], {"sha256": sha256(self.overlay).hexdigest()}))

    def read(self, world):
        return TOOL["snapshot"](world, [CHUNK], [PLAYER])

    def test_stable_positions_inventory_counts_and_components(self):
        files = fixture(self.before, self.overlay) + fixture(self.after, self.overlay, reverse=True)
        original = [(path.read_bytes(), path.stat().st_mtime_ns) for path in files]
        before, after = self.read(self.before), self.read(self.after)
        self.assertEqual(set(before["placed blocks"].values()), set(ALL_IDS))
        self.assertEqual(before["player stacks"][PLAYER][0]["count"], 1)
        TOOL["verify_coverage"](before)
        TOOL["compare_worlds"](before, after)
        self.assertEqual([(path.read_bytes(), path.stat().st_mtime_ns) for path in files], original)

    def test_changed_placed_blocks_slots_components_and_counts_fail(self):
        fixture(self.before, self.overlay)
        before = self.read(self.before)
        for change, location in (
            ("missing placement", "placed blocks"),
            ("moved container slot", "container stacks"),
            ("lost component", "container stacks"),
            ("lost player item", "player stacks"),
        ):
            with self.subTest(change=change):
                fixture(self.after, self.overlay, changed=change)
                with self.assertRaisesRegex(ValueError, f"{location} changed at"):
                    TOOL["compare_worlds"](before, self.read(self.after))

    def test_invalid_fixture_references_are_rejected(self):
        for change, message in (
            ("disabled overlay", "Compression ZIP is disabled"),
            ("unknown placement", "Unregistered Compact Blocks block"),
            ("duplicate player slot", "duplicate inventory slot"),
            ("ghost container", "Missing container block"),
        ):
            with self.subTest(change=change):
                fixture(self.before, self.overlay, changed=change)
                with self.assertRaisesRegex(ValueError, message):
                    self.read(self.before)
        fixture(self.before, b"changed overlay")
        with self.assertRaisesRegex(ValueError, "Unexpected compression ZIP"):
            self.read(self.before)

    def test_missing_tier_cannot_pass_as_a_baseline(self):
        fixture(self.before, self.overlay, changed="missing player tier")
        with self.assertRaisesRegex(ValueError, r"player stacks is missing Compact Blocks tiers \[3\]"):
            TOOL["verify_coverage"](self.read(self.before))


class UpgradeEvidenceTests(unittest.TestCase):
    def test_rehearsal_matches_reviewed_archives_and_all_three_tiers(self):
        reports = ROOT / "tests"
        trial = json.loads((reports / "compression-migration.json").read_bytes())
        review = json.loads((reports / "compression-update.json").read_bytes())
        self.assertEqual(trial["before"]["archive"], review["compared_with"]["sha256"])
        self.assertEqual(trial["after_reopen"]["archive"], review["compact_blocks"]["sha256"])
        self.assertEqual(trial["before"]["placed"], len(ALL_IDS))
        self.assertEqual(trial["before"] | {"archive": review["compact_blocks"]["sha256"]},
                         trial["after_reopen"])
        for key, counts in (("chest", [11, 12, 13]), ("hotbar", [3, 5, 7])):
            slots = trial["before"][key]
            self.assertEqual([s["slot"] for s in slots], [0, 1, 2])
            self.assertEqual(tuple(s["item"] for s in slots), SAMPLE)
            self.assertEqual([s["count"] for s in slots], counts)


class CachedArchiveTests(unittest.TestCase):
    @unittest.skipUnless(CANDIDATE.is_file(), "Set INFINITY_COMPACT_CANDIDATE to the reviewed 0.1.1 archive")
    def test_exact_cached_archives_with_disposable_save_copies(self):
        old, vast = (CACHE / TOOL["LOCK"]["inputs"][key]["file"] for key in ("compact_blocks", "vastcompressed"))
        if not old.is_file() or not vast.is_file():
            self.skipTest("Set INFINITY_CACHE to the cache with the pinned 0.1.0 and VastCompressed archives")
        payload, _ = TOOL["RECIPES"]["prepare"](old, vast, with_valor=False)
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            before, after = folder / "before", folder / "after"
            fixture(before, payload)
            fixture(after, payload, reverse=True)
            args = [
                str(CANDIDATE), str(before), "--after", str(after), "--chunk", "-1", "33",
                "--player", str(PLAYER), "--cache", str(CACHE),
            ]
            with patch("sys.stdout", new_callable=StringIO) as output:
                TOOL["main"](args)
            self.assertIn("Verified 51 Compact Blocks IDs", output.getvalue())
            self.assertIn("slots match across the supplied fixture saves", output.getvalue())
            with self.assertRaisesRegex(ValueError, "Archive checksum differs"):
                TOOL["verify_archives"](CACHE, old)


if __name__ == "__main__":
    unittest.main()
