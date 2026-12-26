"""Offline checks for the local world registry companion."""

import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/world-registrations.py"))
INSTALLER = runpy.run_path(str(ROOT / "tools/install-world-registrations.py"))


class WorldRegistrations(unittest.TestCase):
    def make_inputs(self, directory):
        lock = {}
        for namespace, (slug, kind) in TOOL["PROVIDERS"].items():
            path = directory / f"{slug}.zip"
            meta = {"pack": {"min_format": 129, "max_format": 129}}
            if namespace == "explorify":
                meta["overlays"] = {"entries": [
                    {"min_format": 121, "max_format": 129, "directory": "new"},
                    {"min_format": [129, 1], "max_format": 130, "directory": "future"},
                ]}
            with ZipFile(path, "w") as archive:
                archive.writestr("pack.mcmeta", json.dumps(meta))
                entry = f"data/{namespace}/worldgen/{kind}/selected.json"
                if kind == "structure":
                    archive.writestr(entry, '{ "type": "minecraft:jigsaw", "start_pool": "test:default", "biomes": [] }')
                    if namespace == "explorify":
                        archive.writestr("new/" + entry,
                                         '{ "type": "minecraft:jigsaw", "start_pool": "test:new", "biomes": [] }')
                        archive.writestr("future/" + entry,
                                         '{ "type": "minecraft:jigsaw", "start_pool": "test:future", "biomes": [] }')
                else:
                    archive.writestr(entry,
                                     '{ "features": [], "temperature": 0.4, "downfall": 0.1, "has_precipitation": false }')
                archive.writestr(f"data/{namespace}/worldgen/structure_set/not_copied.json", "{}")
                archive.writestr(f"data/{namespace}/function/not_copied.mcfunction", "say do not copy")
            content = path.read_bytes()
            lock[slug] = {
                "size": len(content), "version": "test", "format": meta["pack"],
                "sha256": hashlib.sha256(content).hexdigest(),
                "sha512": hashlib.sha512(content).hexdigest(),
            }
        return lock

    def fixture_log(self, errors):
        packs = " ".join(f"[file/{slug}.zip (world)]" for slug, _ in TOOL["PROVIDERS"].values())
        return (
            'Starting minecraft server version 26.4.1\nPreparing level "InfinityHarvest"\n'
            + "\n".join(f"Couldn't load tag {tag} as it is missing following references: {ids}" for tag, ids in errors)
            + f"\nThere are 6 data pack(s) enabled: [vanilla (built-in)] {packs}\n"
        )

    def test_companion_keeps_only_verbatim_effective_definitions(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            lock = self.make_inputs(directory)
            log = self.fixture_log([
                ("test:biomes", "nullscape:selected"),
                ("test:structures", "explorify:selected, #test:other, unsupported:ignored"),
            ])
            payload, report = TOOL["prepare"](directory, log, lock)
            self.assertEqual(report["input_tag_errors"], 2)
            self.assertEqual(report["registration_counts"], {"biome": 1, "structure": 1})
            self.assertEqual(report["other_missing_ids"], ["unsupported:ignored"])
            self.assertEqual(payload, TOOL["prepare"](directory, log, lock)[0])
            with ZipFile(io.BytesIO(payload)) as archive:
                self.assertEqual(archive.namelist(), [
                    "horizon-mod.toml", "data/explorify/worldgen/structure/selected.json",
                    "data/nullscape/worldgen/biome/selected.json",
                ])
                manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
                self.assertEqual(manifest["side"], "both")
                self.assertEqual(manifest["namespaces"], ["explorify", "nullscape"])
                with ZipFile(directory / "explorify.zip") as source:
                    name = "data/explorify/worldgen/structure/selected.json"
                    self.assertEqual(archive.read(name), source.read("new/" + name))
            self.assertEqual({p.name for p in directory.iterdir()}, {
                f"{slug}.zip" for slug, _ in TOOL["PROVIDERS"].values()
            })

    def test_reviewed_rebuild_needs_no_log_and_refuses_a_changed_member_pin(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            lock = self.make_inputs(directory)
            payload, original = TOOL["prepare"](
                directory, self.fixture_log([("test:biomes", "nullscape:selected")]), lock
            )
            rebuilt, report = TOOL["prepare_reviewed"](directory, lock, original)
            self.assertEqual(rebuilt, payload)
            self.assertEqual(report["mode"], "reviewed")
            row = original["definitions"][0] | {"sha256": "0" * 64}
            with self.assertRaisesRegex(ValueError, "differs from reviewed definitions"):
                TOOL["prepare_reviewed"](directory, lock, original | {"definitions": [row]})

    def test_published_review_contains_metadata_for_all_98_registrations(self):
        review = TOOL["reviewed_metadata"]()
        self.assertEqual(review["registration_counts"], {"biome": 4, "structure": 94})
        self.assertEqual(len({row["id"] for row in review["definitions"]}), 98)
        self.assertTrue(all(set(row) == {"id", "member", "registry", "sha256", "zip"}
                            for row in review["definitions"]))
        self.assertEqual(review["sha256"], "01b69041de38eb2f3b61a6f68f9dfbcb5f6379aef4468425ba7a9a62d714c0aa")

    def test_modified_archive_is_refused_even_if_not_in_the_diagnostic(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            lock = self.make_inputs(directory)
            path = directory / "structory.zip"
            data = bytearray(path.read_bytes())
            data[40] ^= 1
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "checksum differs: structory.zip"):
                TOOL["prepare"](directory, self.fixture_log([("test:tag", "nullscape:selected")]), lock)

    def test_startup_and_enabled_pack_scope(self):
        valid = self.fixture_log([("test:structures", "structory:selected")])
        for log, reason in (
            (valid + 'Starting minecraft server version 26.4.0\n', "26.4.1"),
            (valid.replace("InfinityHarvest", "ExistingWorld"), "InfinityHarvest"),
            (valid.replace("[file/structory.zip (world)]", ""), "missing from enabled"),
            (valid.replace("structory:selected", "structory:../selected"), "Invalid registry identifier"),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError, reason):
                    TOOL["evidence"](log)

    def test_unknown_locked_id_and_tag_only_report_do_not_create_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            lock = self.make_inputs(directory)
            for ref, reason in (
                ("structory:absent", "Missing locked definition"),
                ("#structory:selected", "no missing registrations"),
            ):
                with self.subTest(ref=ref):
                    with self.assertRaisesRegex(ValueError, reason):
                        TOOL["prepare"](directory, self.fixture_log([("test:tag", ref)]), lock)



class InstallerTests(unittest.TestCase):
    def fixture(self, root):
        server, client, second = (root / name for name in ("server", "client", "second"))
        for home in (server, client, second):
            (home / "horizon-mods").mkdir(parents=True)
            (home / "horizon-mods.txt").write_bytes(b"# existing\r\nmod.example:false")
        (server / "server.toml").write_text('[world]\nname = "LocalTrial"\n', encoding="utf8")
        world = server / "LocalTrial"
        (world / "datapacks").mkdir(parents=True)
        (world / "level.dat").write_bytes(b"synthetic")
        payload = io.BytesIO()
        with ZipFile(payload, "w") as archive:
            archive.writestr("horizon-mod.toml", f'id = "{INSTALLER["MOD_ID"]}"\n')
        data = payload.getvalue()
        return server, [client, second], data, {
            "sha256": hashlib.sha256(data).hexdigest(), "registration_counts": {"biome": 4, "structure": 94}
        }

    def test_preflight_apply_preserves_flags_and_links_one_verified_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            server, clients, data, report = self.fixture(root)
            output = root / "artifact.hmod"
            install = INSTALLER["install"]
            with patch.dict(INSTALLER["GENERATOR"], {"prepare_reviewed": lambda *_: (data, report)}):
                preview = install(server, clients, output)
                self.assertEqual(len(preview["new_links"]), 3)
                self.assertFalse(output.exists())
                install(server, clients, output, apply=True)
                again = install(server, clients, output, apply=True)
                self.assertFalse(again["new_links"])
                self.assertFalse(again["flag_updates"])
            for home in [server, *clients]:
                link = home / "horizon-mods" / INSTALLER["NAME"]
                self.assertTrue(link.samefile(output))
                self.assertEqual(link.read_bytes(), data)
                self.assertEqual(
                    (home / "horizon-mods.txt").read_bytes(),
                    f"# existing\r\nmod.example:false\r\nmod.{INSTALLER['MOD_ID']}:true\r\n".encode(),
                )

    def test_flag_failure_rolls_back_links_and_prior_flags(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            server, clients, data, report = self.fixture(root)
            real_replace = INSTALLER["HARVEST"]["replace_flags"]

            def fail_second(path, before, after):
                if path.parent == clients[0]:
                    raise OSError("simulated flag write failure")
                real_replace(path, before, after)

            with (
                patch.dict(INSTALLER["GENERATOR"], {"prepare_reviewed": lambda *_: (data, report)}),
                patch.dict(INSTALLER["HARVEST"], {"replace_flags": fail_second}),
                self.assertRaisesRegex(OSError, "simulated"),
            ):
                INSTALLER["install"](server, clients, root / "artifact.hmod", apply=True)
            for home in [server, *clients]:
                self.assertFalse(list((home / "horizon-mods").glob("*.hmod")))
                self.assertEqual((home / "horizon-mods.txt").read_bytes(), b"# existing\r\nmod.example:false")


if __name__ == "__main__":
    unittest.main()
