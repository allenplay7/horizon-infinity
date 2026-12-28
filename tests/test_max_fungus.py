"""Exercise the Max fungus overlay without touching any installed worlds."""
from gzip import compress
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import shutil
from struct import pack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile


TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_fungus.py"))
INSTALL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/install-workshop.py"))
STAGE = TOOL["stage"]
NAME = TOOL["NAME"]


def saved_level(entries):
    def string(value):
        data = value.encode()
        return pack(">H", len(data)) + data
    data = b"".join(b"\x0a" + string(key) for key in ("", "Data", "DataPacks"))
    data += b"\x09" + string("Enabled") + b"\x08" + pack(">i", len(entries))
    return compress(data + b"".join(map(string, entries)) + b"\0\0\0")


class FungusTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "repurposed_structures.hmod"
        self.packs = root / "InfinityHarvest/datapacks"
        self.packs.mkdir(parents=True)
        self.world = root / "InfinityFungusTest"
        self.args = self.source, self.packs, self.world
        self.pins = TOOL["world_pins"]()
        self.assertEqual(len(self.pins), 13)
        for name in self.pins:
            path = self.packs / name
            with ZipFile(path, "w") as z:
                z.writestr("pack.mcmeta", '{"pack": {}}')
                z.writestr("data/fixture/example.json", json.dumps(name))
            self.pins[name] = sha256(path.read_bytes()).hexdigest()
        with ZipFile(self.source, "w") as z:
            for kind in ("crimson", "warped"):
                block = f"minecraft:{kind}_fungus"
                pred = {"type": "minecraft:would_survive", "state": {"Name": block}}
                rule = {"type": "minecraft:block_predicate_filter", "predicate": pred}
                name = f"data/repurposed_structures/worldgen/placed_feature/huge_{kind}_fungus.json"
                z.writestr(name, json.dumps({"feature": block, "placement": [rule]}))
            z.writestr("data/unrelated.json", "{}")
        pin = sha256(self.source.read_bytes()).hexdigest()
        self.enterContext(patch.dict(TOOL["CONTENT"], locked_pins=lambda: {TOOL["KEY"]: pin}))
        self.enterContext(patch.dict(STAGE.__globals__, world_pins=lambda: self.pins))

    def test_canonical_overlay_changes_only_the_two_states(self):
        payload = TOOL["build"](self.source)
        self.assertEqual(sha256(payload).hexdigest(),
                         "8807555414c2c82d83d9f41ba12d16d4ef1cbfd94c56e52615fad55ae798e836")
        with ZipFile(self.source) as stock, ZipFile(BytesIO(payload)) as z:
            self.assertEqual(set(z.namelist()), TOOL["FEATURES"] | {"pack.mcmeta"})
            for name in TOOL["FEATURES"]:
                expected = json.loads(stock.read(name))
                state = expected["placement"][0]["predicate"]["state"]
                state["id"] = state.pop("Name")
                self.assertEqual(json.loads(z.read(name)), expected)

    def test_copies_pinned_zips_and_verifies_saved_enablement(self):
        (self.packs.parent / "level.dat").write_bytes(b"private")
        pins = STAGE(*self.args)
        self.assertEqual(pins.keys(), self.pins.keys() | {NAME})
        self.assertEqual([p.name for p in self.world.iterdir()], ["datapacks"])
        for name in self.pins:
            path = self.world / "datapacks" / name
            self.assertFalse(path.samefile(self.packs / name))
            self.assertEqual(path.read_bytes(), (self.packs / name).read_bytes())
        self.assertEqual((self.packs.parent / "level.dat").read_bytes(), b"private")
        self.assertFalse((self.packs / NAME).exists())
        with self.assertRaises(FileNotFoundError):
            STAGE(*self.args, check=True)
        enabled = ["vanilla"] + ["file/" + name for name in pins]
        level = self.world / "level.dat"
        for invalid in (enabled[:-1], enabled + [enabled[-1]], enabled[::-1]):
            level.write_bytes(saved_level(invalid))
            with self.assertRaisesRegex(ValueError, "enabled"):
                STAGE(*self.args, check=True)
        level.write_bytes(saved_level(enabled))
        self.assertEqual(STAGE(*self.args, check=True), pins)
        (self.world / "datapacks" / NAME).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed world pack"):
            STAGE(*self.args, check=True)

    def test_bad_inputs_never_publish(self):
        for destination in (self.packs.parent, self.packs.parent / "trial", self.packs / "new"):
            with self.assertRaisesRegex(ValueError, "separate"):
                STAGE(self.source, self.packs, destination)
        path = self.packs / next(iter(self.pins))
        with ZipFile(path, "a") as z:
            z.writestr(next(iter(TOOL["FEATURES"])), "{}")
        with self.assertRaisesRegex(ValueError, "Changed world pack"):
            STAGE(*self.args)
        self.pins[path.name] = sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Competing"):
            STAGE(*self.args)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "pack list"):
            STAGE(*self.args)
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "pinned Repurposed"):
            STAGE(*self.args)
        self.assertFalse(self.world.exists())

    def test_existing_world_is_never_replaced(self):
        self.world.mkdir()
        marker = self.world / "level.dat"
        marker.write_bytes(b"existing")
        with self.assertRaisesRegex(ValueError, "existing"):
            STAGE(*self.args)
        self.assertEqual(marker.read_bytes(), b"existing")

    def fresh_pair(self):
        root = self.source.parent / "stage"
        client = root / "client"
        (client / "horizon-mods").mkdir(parents=True)
        shutil.copyfile(self.source, client / "horizon-mods" / self.source.name)
        inventory = {"client": {"sample": "a"}, "server": {"sample": "a"}, "resources": {}}
        native = {key: pin["sha256"] for key, pin in
                  INSTALL["projects"](atm_seeds=True, safe_quarry=True).items()}
        pair = INSTALL["PAIR"] | dict(inventory=Mock(return_value=inventory),
                                      native_check=Mock(return_value=native),
                                      verify_lock=Mock(), complete=Mock(), check=Mock())
        worlds = pair["worlds"](root)
        for world in worlds:
            shutil.copytree(self.packs, world / "datapacks")
        record = inventory | {"native": native, "world": self.pins}
        (root / pair["RECEIPT"]).write_text(json.dumps(record))
        return root, pair, worlds, record

    def test_finish_only_adds_to_max_and_reuses_workshop_input(self):
        root, pair, worlds, original = self.fresh_pair()
        tools = {"bind-combined": {"bind": Mock()}, "max_fungus": TOOL}
        finish = INSTALL["finish"]
        args = (root, "build", "resources", "cache", self.packs)
        with patch.dict(finish.__globals__, PAIR=pair, tool=tools.__getitem__):
            finish(*args)
            self.assertEqual(json.loads((root / pair["RECEIPT"]).read_bytes()), original)
            for world in worlds:
                self.assertFalse((world / "datapacks" / NAME).exists())
            finish(*args, full_max=True)
        pair["complete"].assert_called_with(root, "cache", apply=True, reuse=self.packs)
        self.assertEqual(pair["check"].call_count, 2)
        self.assertEqual({path.name for path in self.packs.iterdir()}, self.pins.keys())
        expected = self.pins | {NAME: TOOL["SHA256"]}
        self.assertEqual(json.loads((root / pair["RECEIPT"]).read_bytes()), original | {"world": expected})
        for world in worlds:
            TOOL["verify"](world / "datapacks", expected)
        TOOL["check_max"](root, root / "client", pair)
        pair["verify_lock"].assert_called_once_with(original)

    def test_refuse_started_world_before_writing_either_copy(self):
        root, pair, worlds, original = self.fresh_pair()
        (worlds[1] / "level.dat").write_bytes(b"saved")
        with self.assertRaisesRegex(ValueError, "uninitialized"):
            TOOL["stage_max"](root, pair)
        self.assertEqual(json.loads((root / pair["RECEIPT"]).read_bytes()), original)
        for world in worlds:
            self.assertFalse((world / "datapacks" / NAME).exists())

    def test_max_rejects_missing_extra_changed_disabled_or_unrecorded_packs(self):
        root, pair, worlds, _ = self.fresh_pair()

        def check():
            TOOL["check_max"](root, root / "client", pair)

        with self.assertRaisesRegex(ValueError, "14 world packs"):
            check()
        TOOL["stage_max"](root, pair)
        enabled = ["vanilla"] + ["file/" + name for name in [*self.pins, NAME]]
        for world in worlds:
            level = world / "level.dat"
            level.write_bytes(saved_level(enabled[:-1]))
            with self.assertRaisesRegex(ValueError, "enabled"):
                check()
            level.write_bytes(saved_level(enabled))
            path = world / "datapacks" / NAME
            other = path.with_name("extra.zip")
            other.write_bytes(path.read_bytes())
            with self.assertRaisesRegex(ValueError, "pack list"):
                check()
            other.unlink()
            path.unlink()
            with self.assertRaisesRegex(ValueError, "pack list"):
                check()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Changed world pack"):
                check()
            path.write_bytes(TOOL["build"](self.source))
            check()
        receipt = root / pair["RECEIPT"]
        record = json.loads(receipt.read_bytes())
        receipt.write_text(json.dumps(record | {"client": {}}))
        with self.assertRaisesRegex(ValueError, "differ from stage receipt"):
            check()
        receipt.write_text(json.dumps(record | {"world": self.pins | {NAME: "wrong"}}))
        with self.assertRaisesRegex(ValueError, "14 world packs"):
            check()

    def test_installed_check_selects_max_and_validates_after_publication(self):
        root, pair, _, original = self.fresh_pair()
        TOOL["stage_max"](root, pair)
        home = root.parent / "launcher"
        (root / "client").rename(home)
        extra = home / INSTALL["EXTRA"]
        root.rename(extra)
        (extra / "combined.json").write_text(json.dumps({"native_sources": original["native"]}))
        (extra / "server/server.toml").write_text(
            f'[engine]\npath="{home.as_posix()}/horizon-client.exe"\nresources="{home.as_posix()}"\n'
            '[server]\nonline_mode=true\n')
        instance = {"home": str(home), "name": INSTALL["MAX_NAME"], "version": "test"}
        check_home = INSTALL["check_home"]

        icons = INSTALL["tool"]("infinity-icons")
        icons["stage"](home)
        native = {"verify_trees": Mock(), "verify_libraries": Mock()}
        (home / "native-mods.json").write_text('{"libraries": []}')
        def tool(name):
            if name == "max_native":
                return native
            return TOOL if name == "max_fungus" else INSTALL["tool"](name)

        with patch.dict(check_home.__globals__, PAIR=pair, tool=tool, consent=lambda _: True,
                        prepared_resources=lambda _: home, verify_engine=Mock(return_value=home)):
            check_home(instance, home)
            expected = INSTALL["projects"](safe_quarry=True, atm_seeds=True)
            native["verify_trees"].assert_called_once_with(home, original["native"], expected)
            native["verify_libraries"].assert_called_once_with(home, {"libraries": []}, expected)
            pair["check"].assert_not_called()
            pair["verify_lock"].assert_called_once_with(original)
            (home / "options.txt").write_text("resourcePacks:[]")
            with self.assertRaisesRegex(ValueError, "Enable the Infinity"):
                check_home(instance, home)
            icons["stage"](home)
            icon = home / "resourcepacks" / icons["NAME"]
            icon.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed Infinity"):
                check_home(instance, home)
            icon.unlink()
            with self.assertRaisesRegex(ValueError, "Missing"):
                check_home(instance, home)
            icons["stage"](home)
            (home / "saves" / pair["WORLD"] / "datapacks" / NAME).unlink()
            with self.assertRaisesRegex(ValueError, "pack list"):
                check_home(instance, home)
            check_home(instance | {"name": INSTALL["NAME"]}, home)
            pair["check"].assert_called_once_with(extra, client=home)


if __name__ == "__main__":
    unittest.main()
