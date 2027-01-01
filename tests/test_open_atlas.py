import contextlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import tempfile
import unittest
from unittest.mock import patch

TOOL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/open_atlas.py"))
CAMP = "infinity_expedition:camp_kit"
HARVEST = "infinity_expedition_harvest:pack_the_bench"
CAPSTONE = "infinity_workshop_capstone:beacon_core"


class OpenAtlasTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.home = self.root / "game"
        self.template = self.root / "pack assets" / "atlas.html"
        self.template.parent.mkdir()
        self.template.write_text(
            '<html><head><title>Atlas</title></head><body><!-- LOCAL_SAVES --></body></html>',
            encoding="utf-8",
        )

    def world(self, name):
        world = self.home / "saves" / name
        advancements = world / "players/advancements"
        advancements.mkdir(parents=True)
        (world / "level.dat").touch()
        return advancements

    def test_distinguishes_worlds_and_players(self):
        first = self.world("Dunes")
        second = self.world("Forest")
        player = "12345678-abcd-1234-4321-123456789abc.json"
        contents = json.dumps({
            "DataVersion": 5000,
            CAMP: {"done": True},
            HARVEST: {"done": True},
            CAPSTONE: {"done": False},
            "minecraft:story/smelt_iron": {"done": True},
            "infinity_expedition:root": {"done": True},
        }).encode()
        (first / player).write_bytes(contents)
        (first / "guest.json").write_text('{"DataVersion": 5000}')
        (second / player).write_text(json.dumps({"DataVersion": 5000, CAPSTONE: {"done": True}}))
        (second / "unreadable.json").write_text("not JSON")
        self.assertEqual(list(TOOL["snapshots"](self.home)), [
            {"world": "Dunes", "player": "12345678…9abc", "completed": [CAMP, HARVEST]},
            {"world": "Dunes", "player": "guest", "completed": []},
            {"world": "Forest", "player": "12345678…9abc", "completed": [CAPSTONE]},
        ])
        self.assertEqual((first / player).read_bytes(), contents)

    def test_empty_and_oversized_files(self):
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])
        folder = self.world("Fresh")
        with (folder / "oversized.json").open("wb") as file:
            file.write(b'{"DataVersion": 5000}')
            file.truncate(TOOL["MAX_SAVE_BYTES"] + 1)
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])

    def test_ignores_redirected_save_directory(self):
        folder = self.world("Fresh")
        external = self.root / "external"
        external.mkdir()
        (external / "remote.json").write_text('{"DataVersion": 5000}')
        folder.rmdir()
        try:
            folder.symlink_to(external, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(list(TOOL["snapshots"](self.home)), [])

    def test_safe_json_and_relative_assets(self):
        saved = [{"world": "</script><script>alert(1)</script>", "player": "a", "completed": [CAMP]}]
        page = TOOL["render"](self.template, saved)
        self.assertIn(self.template.parent.as_uri() + "/", page)
        entry = re.search(r'<script type="application/json" id="local-saves">(.*?)</script>', page)[1]
        self.assertEqual(json.loads(entry), saved)
        self.assertNotIn("<", entry)

    def test_no_browser_generates_empty_snapshot_locally(self):
        output = self.root / "local" / "atlas.html"
        main = TOOL["main"]
        with patch.dict(main.__globals__, {"ATLAS": self.template}), patch("webbrowser.open") as browser:
            self.assertEqual(main(["--home", str(self.home), "--output", str(output), "--no-browser"]), 0)
        browser.assert_not_called()
        self.assertIn('id="local-saves">[]</script>', output.read_text(encoding="utf-8"))


    def default_profile_record(self, profile, world):
        self.home = self.root / "HorizonInfinity" / profile / TOOL["PACK_HOME"]
        return self.world(world) / "guest.json"

    def run_default(self, *args):
        main = TOOL["main"]
        with (patch.dict(main.__globals__, {"ATLAS": self.template}),
              patch.object(Path, "home", return_value=self.root),
              patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "local")}),
              contextlib.redirect_stdout(io.StringIO()) as output):
            self.assertEqual(main([*args, "--no-browser"]), 0)
        return Path(output.getvalue().strip())

    def local_saves(self, output):
        page = output.read_text(encoding="utf-8")
        return json.loads(re.search(r'<script type="application/json" id="local-saves">(.*?)</script>', page)[1])

    def test_default_prefers_readable_new_profile_and_isolates_its_cache(self):
        old = self.default_profile_record("Max1826", "Old")
        old.write_text('{"DataVersion": 5000}')
        newer = self.default_profile_record("Max1827", "New")
        newer.write_text("not an advancement file")
        old_page = self.run_default()
        self.assertEqual(old_page.parent.name, "Max1826")
        self.assertEqual([row["world"] for row in self.local_saves(old_page)], ["Old"])
        newer.write_text('{"DataVersion": 5000}')
        new_page = self.run_default()
        self.assertEqual(new_page.parent.name, "Max1827")
        self.assertEqual(self.local_saves(new_page), [{"world": "New", "player": "guest", "completed": []}])
        self.assertEqual([row["world"] for row in self.local_saves(old_page)], ["Old"])
        latest = self.default_profile_record("Max1829", "Latest")
        latest.write_text('{"DataVersion": 5000}')
        page = self.run_default()
        self.assertEqual(page.parent.name, "Max1829")
        self.assertEqual([row["world"] for row in self.local_saves(page)], ["Latest"])
        self.assertEqual([row["world"] for row in self.local_saves(new_page)], ["New"])
        power = self.default_profile_record("Max1830", "Machines")
        power.write_text('{"DataVersion": 5000}')
        active = self.run_default()
        self.assertEqual(active.parent.name, "Max1830")
        self.assertEqual([row["world"] for row in self.local_saves(active)], ["Machines"])
        self.assertEqual([row["world"] for row in self.local_saves(page)], ["Latest"])
        storage = self.default_profile_record("Max1831", "Network")
        storage.write_text('{"DataVersion": 5000}')
        current = self.run_default()
        self.assertEqual(current.parent.name, "Max1831")
        self.assertEqual([row["world"] for row in self.local_saves(current)], ["Network"])
        self.assertEqual([row["world"] for row in self.local_saves(active)], ["Machines"])
        terminal = self.default_profile_record("Max1832", "Terminal")
        terminal.write_text('{"DataVersion": 5000}')
        updated = self.run_default()
        self.assertEqual(updated.parent.name, "Max1832")
        self.assertEqual([row["world"] for row in self.local_saves(updated)], ["Terminal"])
        self.assertEqual([row["world"] for row in self.local_saves(current)], ["Network"])
        trail = self.default_profile_record("Max1833", "Spellbook")
        trail.write_text('{"DataVersion": 5000}')
        newest = self.run_default()
        self.assertEqual(newest.parent.name, "Max1833")
        self.assertEqual([row["world"] for row in self.local_saves(newest)], ["Spellbook"])
        self.assertEqual([row["world"] for row in self.local_saves(updated)], ["Terminal"])
        fuel = self.default_profile_record("Max1834", "FuelLab")
        fuel.write_text('{"DataVersion": 5000}')
        latest = self.run_default()
        self.assertEqual(latest.parent.name, "Max1834")
        self.assertEqual([row["world"] for row in self.local_saves(latest)], ["FuelLab"])
        self.assertEqual([row["world"] for row in self.local_saves(newest)], ["Spellbook"])
        signal = self.default_profile_record("Max1835", "SignalBox")
        signal.write_text('{"DataVersion": 5000}')
        chosen = self.run_default()
        self.assertEqual(chosen.parent.name, "Max1835")
        self.assertEqual([row["world"] for row in self.local_saves(chosen)], ["SignalBox"])
        self.assertEqual([row["world"] for row in self.local_saves(latest)], ["FuelLab"])
        spirit = self.default_profile_record("Max1836", "SpiritHall")
        spirit.write_text('{"DataVersion": 5000}')
        current = self.run_default()
        self.assertEqual(current.parent.name, "Max1836")
        self.assertEqual([row["world"] for row in self.local_saves(current)], ["SpiritHall"])
        self.assertEqual([row["world"] for row in self.local_saves(chosen)], ["SignalBox"])
        circle = self.default_profile_record("Max1837", "Foliot")
        circle.write_text('{"DataVersion": 5000}')
        guide = self.run_default()
        self.assertEqual(guide.parent.name, "Max1837")
        self.assertEqual([row["world"] for row in self.local_saves(guide)], ["Foliot"])
        self.assertEqual([row["world"] for row in self.local_saves(current)], ["SpiritHall"])
        crusher = self.default_profile_record("Max1838", "Crusher")
        crusher.write_text('{"DataVersion": 5000}')
        active = self.run_default()
        self.assertEqual(active.parent.name, "Max1838")
        self.assertEqual([row["world"] for row in self.local_saves(active)], ["Crusher"])
        self.assertEqual([row["world"] for row in self.local_saves(guide)], ["Foliot"])
        explicit = self.run_default("--home", str(old.parents[4]))
        self.assertEqual(explicit, old_page)
        self.assertEqual([row["world"] for row in self.local_saves(explicit)], ["Old"])

    def test_default_without_any_safe_saved_progress_keeps_legacy_empty_page(self):
        page = self.run_default()
        self.assertEqual(page.parent.name, "Max1826")
        self.assertEqual(self.local_saves(page), [])

    def test_default_skips_a_redirected_profile_and_refuses_redirected_cache(self):
        record = self.default_profile_record("Max1826", "Old")
        record.write_text('{"DataVersion": 5000}')
        profiles = self.root / "HorizonInfinity"
        cache = self.root / "local/HorizonInfinity"
        cache.mkdir(parents=True)
        try:
            (profiles / "Max1827").symlink_to(profiles / "Max1826", target_is_directory=True)
            (cache / "Max1826").symlink_to(self.root / "unrelated", target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.run_default()
        self.assertEqual(error.exception.code, 1)
        self.assertFalse((self.root / "unrelated").exists())
        (cache / "Max1826").unlink()
        page = self.run_default()
        self.assertEqual(page.parent.name, "Max1826")
        self.assertEqual([row["world"] for row in self.local_saves(page)], ["Old"])

    def dedicated_world(self):
        server = self.root / "server"
        world = server / "MaxClaim"
        records = world / "players/advancements"
        records.mkdir(parents=True)
        (server / "server.properties").write_text("level-name=MaxClaim\n", encoding="utf-8")
        (server / "usercache.json").write_text('[{"name":"Private Name"}]', encoding="utf-8")
        (world / "level.dat").touch()
        return world, records

    def test_dedicated_world_keeps_players_and_private_fields_separate(self):
        world, records = self.dedicated_world()
        first = "12345678-abcd-1234-4321-123456789abc"
        second = "12345678-abcd-1234-4321-000000009abc"
        (records / f"{first}.json").write_text(json.dumps({
            "DataVersion": 5000,
            CAMP: {"done": True, "criteria": {"collected": "sensitive timestamp"}},
            "minecraft:story/smelt_iron": {"done": True},
        }), encoding="utf-8")
        (records / f"{second}.json").write_text(json.dumps({
            "DataVersion": 5000,
            CAPSTONE: {"done": True},
        }), encoding="utf-8")
        (records / "PlayerName.json").write_text('{"DataVersion": 5000}', encoding="utf-8")
        originals = {path: path.read_bytes() for path in world.rglob("*") if path.is_file()}
        output = self.root / "notes/atlas.html"
        main = TOOL["main"]
        with patch.dict(main.__globals__, {"ATLAS": self.template}), patch("webbrowser.open") as browser:
            main(["--world", str(world), "--output", str(output), "--no-browser"])
        browser.assert_not_called()
        page = output.read_text(encoding="utf-8")
        raw = re.search(r'<script type="application/json" id="local-saves">(.*?)</script>', page)[1]
        profiles = json.loads(raw)
        self.assertEqual([p["completed"] for p in profiles], [[CAPSTONE], [CAMP]])
        self.assertEqual({p["world"] for p in profiles}, {"MaxClaim"})
        self.assertEqual(len({p["player"] for p in profiles}), 2)
        self.assertEqual({path: path.read_bytes() for path in world.rglob("*") if path.is_file()}, originals)
        for private in (first, second, "Private Name", "PlayerName", "sensitive timestamp", "minecraft:story"):
            self.assertNotIn(private, raw)

        with patch.dict(main.__globals__, {"ATLAS": self.template}):
            main(["--world", str(world), "--player", first.upper(), "--output", str(output), "--no-browser"])
        only = re.search(r'<script type="application/json" id="local-saves">(.*?)</script>',
                         output.read_text(encoding="utf-8"))[1]
        self.assertEqual(json.loads(only), [profiles[1]])

    def test_rejects_game_data_destinations(self):
        world, _ = self.dedicated_world()
        main = TOOL["main"]
        for output in (world / "write.html", world.parent / "write.html", self.template):
            with self.subTest(output=output), patch.dict(main.__globals__, {"ATLAS": self.template}), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--world", str(world), "--output", str(output), "--no-browser"])
        self.assertFalse((world / "write.html").exists())
        self.assertFalse((world.parent / "write.html").exists())
        self.assertIn("<!-- LOCAL_SAVES -->", self.template.read_text(encoding="utf-8"))

    def test_rejects_output_redirected_into_world(self):
        world, _ = self.dedicated_world()
        alias = self.root / "world-link"
        try:
            alias.symlink_to(world, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            TOOL["main"](["--world", str(world), "--output", str(alias / "write.html"), "--no-browser"])
        self.assertFalse((world / "write.html").exists())

    def test_dedicated_only_accepts_world_paths_and_exclusive_source(self):
        world, _ = self.dedicated_world()
        main = TOOL["main"]
        output = self.root / "atlas.html"
        for arguments in (
            ["--world", str(world.parent)],
            ["--world", str(world), "--home", str(self.home)],
            ["--world", str(world), "--player", "a name"],
            ["--world", str(world), "--player", ""],
            ["--player", "12345678-abcd-1234-4321-123456789abc"],
        ):
            with self.subTest(arguments=arguments), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                main([*arguments, "--output", str(output), "--no-browser"])
        self.assertFalse(output.exists())

    def test_same_named_worlds_have_separate_default_pages_and_aliases(self):
        world, records = self.dedicated_world()
        other = self.root / "other-server/MaxClaim"
        record = "12345678-abcd-1234-4321-123456789abc.json"
        (other / "players/advancements").mkdir(parents=True)
        (other / "level.dat").touch()
        for folder in (records, other / "players/advancements"):
            (folder / record).write_text('{"DataVersion": 5000}', encoding="utf-8")
        main = TOOL["main"]
        with patch.dict(main.__globals__, {"ATLAS": self.template}), patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.root / "local"),
        }), contextlib.redirect_stdout(io.StringIO()):
            for selected in (world, other):
                main(["--world", str(selected), "--no-browser"])
        location = self.root / "local/HorizonInfinity/Max1826/worlds"
        self.assertEqual(len(list(location.glob("*.html"))), 2)
        players = {TOOL["dedicated_snapshots"](selected)[0]["player"] for selected in (world, other)}
        self.assertEqual(len(players), 2)


    def test_roster_names_keep_the_same_scope_through_renames(self):
        world, records = self.dedicated_world()
        identity = "12345678-abcd-1234-4321-123456789abc"
        stranger = "98765432-abcd-1234-4321-123456789abc"
        for player in (identity, stranger):
            (records / f"{player}.json").write_text('{"DataVersion": 5000}', encoding="utf-8")
        whitelist = world.parent / "whitelist.json"
        baseline = TOOL["dedicated_snapshots"](world)
        for name in ("FirstName", "Renamed"):
            whitelist.write_text(json.dumps([{"uuid": identity.upper(), "name": name}]), encoding="utf-8")
            before = whitelist.read_bytes()
            output = self.root / "local/atlas.html"
            main = TOOL["main"]
            with patch.dict(main.__globals__, {"ATLAS": self.template}), contextlib.redirect_stdout(io.StringIO()):
                main(["--world", str(world), "--roster", str(whitelist), "--output", str(output), "--no-browser"])
            payload = re.search(r'<script type="application/json" id="local-saves">(.*?)</script>',
                                output.read_text(encoding="utf-8"))[1]
            recognized, unknown = json.loads(payload)
            self.assertEqual(recognized, {**baseline[0], "player": name, "scope": baseline[0]["player"]})
            self.assertEqual(unknown, baseline[1])
            self.assertNotIn(identity, payload.lower())
            self.assertNotIn(stranger, payload)
            self.assertEqual(whitelist.read_bytes(), before)

    def test_roster_ignores_unsafe_and_ambiguous_labels(self):
        roster = self.root / "whitelist.json"
        shared_first = "12345678-abcd-1234-4321-000000000001"
        shared_second = "12345678-abcd-1234-4321-000000000002"
        conflicting = "12345678-abcd-1234-4321-000000000003"
        safe = "12345678-abcd-1234-4321-000000000004"
        roster.write_text(json.dumps([
            {"uuid": shared_first, "name": "Duplicate"},
            {"uuid": shared_second, "name": "duplicate"},
            {"uuid": conflicting, "name": "First"},
            {"uuid": conflicting, "name": "Second"},
            {"uuid": "12345678-abcd-1234-4321-000000000005", "name": "<script>"},
            {"uuid": "12345678-abcd-1234-4321-000000000006", "name": "a" * 17},
            {"uuid": "12345678-abcd-1234-4321-000000000007", "name": "Name\u202e"},
            {"uuid": safe, "name": "Saved_Name1"},
            {"uuid": "not-a-uuid", "name": "Ignore"},
        ]), encoding="utf-8")
        self.assertEqual(TOOL["read_roster"](roster), {safe: "Saved_Name1"})

    def test_roster_must_be_a_readable_array_and_cannot_be_overwritten(self):
        world, _ = self.dedicated_world()
        roster = self.root / "roster.html"
        roster.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "array"):
            TOOL["read_roster"](roster)
        roster.write_text("[]", encoding="utf-8")
        main = TOOL["main"]
        for arguments in (
            ["--roster", str(roster)],
            ["--world", str(world), "--roster", str(roster), "--output", str(roster)],
        ):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(arguments)
        self.assertEqual(roster.read_text(encoding="utf-8"), "[]")

    def test_single_player_default_page_does_not_overwrite_world_page(self):
        world, records = self.dedicated_world()
        first = "12345678-abcd-1234-4321-000000000001"
        second = "12345678-abcd-1234-4321-000000000002"
        for identity in (first, second):
            (records / f"{identity}.json").write_text('{"DataVersion": 5000}', encoding="utf-8")
        main = TOOL["main"]
        with patch.dict(main.__globals__, {"ATLAS": self.template}), patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.root / "local"),
        }), contextlib.redirect_stdout(io.StringIO()):
            main(["--world", str(world), "--no-browser"])
            location = self.root / "local/HorizonInfinity/Max1826/worlds"
            all_players, = location.glob("*.html")
            previous = all_players.read_bytes()
            for identity in (first, second):
                main(["--world", str(world), "--player", identity, "--no-browser"])
        self.assertEqual(all_players.read_bytes(), previous)
        self.assertEqual(len(list(location.glob("*.html"))), 3)


if __name__ == "__main__":
    unittest.main()
