"""Test the offline Compact Blocks migration preflight with disposable Anvil saves."""
import gzip
import json
from hashlib import sha256
from io import BytesIO, StringIO
import os
from pathlib import Path
import runpy
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID
import zlib
from zipfile import ZipFile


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
WORKSHOP_OVERLAY = TOOL["WORKSHOP_OVERLAY"]
CACHE = Path(os.environ.get("INFINITY_CACHE", ROOT / ".cache"))
CANDIDATE = Path(os.environ.get("INFINITY_COMPACT_CANDIDATE", CACHE / "compact_blocks-0.1.1.hmod"))
REVIEW = TOOL["read_comparison"](TOOL["DEFAULT_COMPARISON"])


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


def fixture(world, overlay, *, overlay_file=OVERLAY, changed=None, reverse=False):
    packs = world / "datapacks"
    packs.mkdir(parents=True, exist_ok=True)
    (packs / overlay_file).write_bytes(overlay)
    enabled = [] if changed == "disabled overlay" else [text("file/" + overlay_file)]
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

    def read(self, world):
        return TOOL["snapshot"](world, [CHUNK], [PLAYER], {"sha256": sha256(self.overlay).hexdigest()})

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

    def test_workshop_default_combines_historical_pins(self):
        workshop = json.loads(TOOL["WORKSHOP_COMPARISON"].read_bytes())
        comparison = TOOL["read_comparison"](workshop=True)
        self.assertEqual(comparison["compared_with"], REVIEW["compared_with"])
        for key in ("compact_blocks", "vastcompressed"):
            self.assertEqual(comparison[key], workshop[key])
            self.assertEqual(comparison[key], REVIEW[key])
        self.assertEqual(comparison["overlay"], workshop["overlay"])
        self.assertEqual(comparison["overlay"]["file"], WORKSHOP_OVERLAY)


def package_fixture(path, key, version, *, changed=False):
    with ZipFile(path, "w") as archive:
        archive.writestr("horizon-mod.toml", f'id = "{key}"\nversion = "{version}"\napi = "0.2"\nside = "both"\n')
        for material in TOOL["RECIPES"]["MATERIALS"]:
            previous = f"minecraft:{material}"
            for tier, prefix in enumerate(TOOL["TIERS"], 1):
                recipes = f"data/{key}/recipe/"
                if key == TOOL["MOD"]:
                    block = prefix + material
                    target = f"{key}:{block}"
                    forward, reverse = recipes + block, recipes + block + "_unpack"
                    archive.writestr(f"data/{key}/horizon/block/{block}.json",
                                     json.dumps({"changed": True} if changed else {}))
                    archive.writestr(f"assets/{key}/items/{block}.json", "{}")
                else:
                    target = f"{key}:{material}_{tier}"
                    forward = recipes + f"compress/{material}_{tier}"
                    reverse = recipes + f"decompress/{material}_{tier}"
                archive.writestr(forward + ".json", json.dumps({
                    "type": "minecraft:crafting_shaped", "key": {"#": previous},
                    "pattern": ["###"] * 3, "result": {"id": target},
                }))
                archive.writestr(reverse + ".json", json.dumps({
                    "type": "minecraft:crafting_shapeless", "ingredients": [target],
                    "result": {"id": previous, "count": 9},
                }))
                previous = target
    return {"file": path.name, "version": version, "sha256": sha256(path.read_bytes()).hexdigest()}


class ComparisonLockTests(unittest.TestCase):
    def test_explicit_versions_work_without_active_pins_and_still_reject_changed_data(self):
        mod, vast = TOOL["MOD"], TOOL["VAST"]
        recipes = TOOL["RECIPES"]
        with TemporaryDirectory() as temporary:
            cache = Path(temporary)
            baseline = cache / "baseline.hmod"
            candidate = cache / "candidate.hmod"
            companion = cache / "companion.hmod"
            pins = {
                "compared_with": package_fixture(baseline, mod, "9.0.1"),
                mod: package_fixture(candidate, mod, "9.0.2"),
                vast: package_fixture(companion, vast, "8.0.0"),
            }
            inspected = recipes["EXPAND"]["inspect"](baseline)
            for edition, flag, name in (("Outlands", [], OVERLAY), ("Workshop", ["--workshop"], WORKSHOP_OVERLAY)):
                with self.subTest(edition=edition):
                    overlay, _ = recipes["assemble"](baseline, companion, inspected, with_valor=bool(flag))
                    pins["overlay"] = {"file": name, "sha256": sha256(overlay).hexdigest()}
                    lock = cache / f"{edition}.json"
                    lock.write_text(json.dumps(pins))
                    before, after = cache / edition / "before", cache / edition / "after"
                    fixture(before, overlay, overlay_file=name)
                    fixture(after, overlay, overlay_file=name, reverse=True)
                    args = [
                        str(candidate), str(before), "--after", str(after), "--chunk", "-1", "33",
                        "--player", str(PLAYER), "--cache", str(cache), "--comparison-lock", str(lock),
                    ]
                    with patch.dict(recipes["CATALOG"], clear=True), patch("sys.stdout", new_callable=StringIO) as output:
                        TOOL["main"](args + flag)
                    self.assertIn(f"pinned {edition} compression ZIP", output.getvalue())
                    self.assertIn("Compared Compact Blocks 9.0.1 and 9.0.2.", output.getvalue())
                    self.assertIn("slots match across the supplied fixture saves", output.getvalue())
                    mismatch = [] if flag else ["--workshop"]
                    wrong_edition = "Outlands" if flag else "Workshop"
                    with patch("sys.stderr", new_callable=StringIO) as error, self.assertRaises(SystemExit):
                        TOOL["main"](args + mismatch)
                    self.assertIn(f"Expected {wrong_edition} compression overlay", error.getvalue())

                    fixture(after, overlay, overlay_file=name, changed="disabled overlay")
                    with self.assertRaisesRegex(ValueError, "Compression ZIP is disabled"):
                        TOOL["snapshot"](after, [CHUNK], [PLAYER], pins["overlay"])

            with self.assertRaisesRegex(ValueError, "Manifest does not match"):
                TOOL["verify_archives"](cache, candidate, pins | {mod: pins[mod] | {"version": "9.0.3"}})
            pins[mod] = package_fixture(candidate, mod, "9.0.2", changed=True)
            with self.assertRaisesRegex(ValueError, "Compact Blocks data or asset changed"):
                TOOL["verify_archives"](cache, candidate, pins)


class CachedArchiveTests(unittest.TestCase):
    @unittest.skipUnless(CANDIDATE.is_file(), "Set INFINITY_COMPACT_CANDIDATE to the reviewed 0.1.1 archive")
    def test_exact_cached_archives_with_disposable_save_copies(self):
        old, vast = (CACHE / REVIEW[key]["file"] for key in ("compared_with", "vastcompressed"))
        if not old.is_file() or not vast.is_file():
            self.skipTest("Set INFINITY_CACHE to the cache with the pinned 0.1.0 and VastCompressed archives")
        recipes = TOOL["RECIPES"]
        inspected = recipes["EXPAND"]["inspect"](old)
        source_files = (old, CANDIDATE, vast)
        original = [(path.stat().st_mtime_ns, TOOL["digest"](path)) for path in source_files]
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for edition, flag in (("Outlands", []), ("Workshop", ["--workshop"])):
                with self.subTest(edition=edition):
                    comparison = TOOL["read_comparison"](workshop=bool(flag))
                    overlay = comparison["overlay"]
                    payload, _ = recipes["assemble"](old, vast, inspected, with_valor=bool(flag))
                    self.assertEqual(sha256(payload).hexdigest(), overlay["sha256"])
                    with ZipFile(BytesIO(payload)) as archive:
                        self.assertEqual(recipes["VALOR_PATH"] in archive.namelist(), bool(flag))
                        if flag:
                            self.assertEqual(json.loads(archive.read(recipes["VALOR_PATH"])), recipes["VALOR"])
                    before, after = folder / edition / "before", folder / edition / "after"
                    fixture(before, payload, overlay_file=overlay["file"])
                    fixture(after, payload, overlay_file=overlay["file"], reverse=True)
                    args = [
                        str(CANDIDATE), str(before), "--after", str(after), "--chunk", "-1", "33",
                        "--player", str(PLAYER), "--cache", str(CACHE),
                    ]
                    with patch.dict(recipes["CATALOG"], clear=True), patch("sys.stdout", new_callable=StringIO) as output:
                        TOOL["main"](args + flag)
                    self.assertIn(f"Verified 51 Compact Blocks IDs and the pinned {edition}", output.getvalue())
                    self.assertIn("slots match across the supplied fixture saves", output.getvalue())
                    # Earlier local rehearsal scripts import the two helpers without an edition argument.
                    TOOL["verify_archives"](CACHE, CANDIDATE, comparison if flag else None)
                    selected = overlay if flag else None
                    TOOL["compare_worlds"](TOOL["snapshot"](before, [CHUNK], [PLAYER], selected),
                                           TOOL["snapshot"](after, [CHUNK], [PLAYER], selected))
            with self.assertRaisesRegex(ValueError, "Archive checksum or size differs"):
                TOOL["verify_archives"](CACHE, old, REVIEW)
        self.assertEqual([(path.stat().st_mtime_ns, TOOL["digest"](path)) for path in source_files], original)


if __name__ == "__main__":
    unittest.main()
