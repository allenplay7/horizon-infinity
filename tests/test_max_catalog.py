"""Build the three entries offline with two public versions of a shared mod."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


CAT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_catalog.py"))
TAB = CAT["TAB"]
IMPORT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_import.py"))


class CatalogTests(unittest.TestCase):
    @staticmethod
    def row(key, kind, pin, remote=True):
        name = key + (".hpack" if kind == "modpack" else ".hmod")
        base = CAT["RELEASES"] + key + "/" if remote else "file:///local/"
        file = dict(url=base + name, name=name, sha256=pin["sha256"], size=100)
        return dict(id=key, kind=kind, versions=[dict(version=pin["version"], game="26.4.1", file=file)])

    def setUp(self):
        pins = TAB["pins"]("nightly")
        # Include one local exception also pinned to an older public version by Plus.
        self.private_id = "repurposed_structures"
        projects = {}
        for key, pin in pins.items():
            if key != self.private_id:
                projects[key] = self.row(key, pin["kind"], pin)
        signed = projects["jade_horizon"]
        signed["key"] = "fixture-key"
        signed["versions"][0]["file"]["signature"] = "fixture-signature"
        for pack, data in list(TAB["EDITIONS"]["editions"]())[:2]:
            key = pack["id"]
            release = self.row(key, "modpack", dict(version=pack["version"], sha256=sha256(data).hexdigest()))
            release["versions"][0]["requires"] = pack["mods"]
            projects[key] = release
            for req in pack["mods"]:
                k = req["id"]
                item = self.row(k, "mod", req)
                if k not in projects:
                    projects[k] = item
                elif req["version"] not in {r["version"] for r in projects[k]["versions"]}:
                    projects[k]["versions"].extend(item["versions"])
        self.public = dict(schema=1, projects=list(projects.values()), revoked=[])
        self.private = dict(schema=1, projects=[
            self.row(self.private_id, "mod", pins[self.private_id], remote=False),
            self.row(CAT["PACK"], "modpack", TAB["metadata"]("nightly"), remote=False)
        ], revoked=[])

    def build(self):
        return CAT["select"](self.public, self.private, "nightly")

    def test_panel_catalog_uses_new_snapshot_and_exact_locks(self):
        self.assertNotEqual(CAT["snapshot_for"]("apiary"), CAT["snapshot_for"]("panels"))
        pins = TAB["pins"]("panels")
        self.assertEqual(len(pins), 119)
        self.assertEqual(TAB["metadata"]("panels")["version"], "0.1.0-experimental.119.8.22")
        self.assertEqual(pins["infinity_nexus_miner"]["version"], "1.0.5")
        self.assertEqual(pins["infinity_local_world_registrations"]["version"], "0.1.8")
        with self.assertRaisesRegex(ValueError, "compact"):
            CAT["prepare"](None, None, "panels", compact=True, cached=True)

    def test_zoom_import_and_reopen_evidence(self):
        evidence = json.loads(Path(__file__).with_name("max-zoom.json").read_bytes())
        meta = TAB["metadata"]("zoom")
        self.assertEqual(evidence["sha256"], meta["sha256"])
        self.assertEqual(evidence["version"], meta["version"])
        self.assertEqual(evidence["checked_public_snapshot"], CAT["snapshot_for"]("zoom"))
        self.assertFalse(evidence["published"])
        self.assertEqual(evidence["public_files"] + sum(evidence["gaps"].values()), 119)
        self.assertEqual(set(evidence["editions"]), {p["id"] for p, _ in TAB["EDITIONS"]["editions"]()})
        for name, cli in evidence["fresh_cli"].items():
            self.assertEqual(cli["public_downloads"], 0 if name == "cached" else evidence["public_files"])
            self.assertEqual((cli["verified"], cli["enabled"], cli["selection_checks"]), (119, 86, 2))
        upgraded = evidence["upgrade"]
        self.assertEqual(upgraded["previous"], TAB["metadata"]("inscriber")["version"])
        self.assertEqual(upgraded["changed"], ["zoom"])
        self.assertEqual((upgraded["archives"], upgraded["instances"], upgraded["verified"]), (2, 1, 119))
        self.assertTrue(upgraded["selected"] and upgraded["all_overrides_match"])
        self.assertTrue(evidence["window"]["home_populated_after_reopen"])
        self.assertFalse(upgraded["trust_changes"])
        self.assertEqual((upgraded["held"], upgraded["disabled"]), (0, 33))
        client = evidence["client"]
        self.assertEqual((client["mods_saved"], client["native_reused"]), (119, 33))
        for name, size in (("defaults", 1), ("compact", .5), ("reopen", .5)):
            view = client["checks"][name]
            self.assertEqual(view["size"], size)
            self.assertEqual(view["fov"], [1, .25, .16, 1])
            self.assertEqual(view["jade_toggle_checks"], 5)
            self.assertTrue(view["returned_inventory"])
            self.assertEqual(len(view["screenshots"]), 8)
            self.assertGreater(view["minimum_title_pixels"], 25)
            self.assertGreater(view["minimum_provider_pixels"], 25)

    def test_zoom_preserves_both_older_editions_and_authenticates_each_shared_release(self):
        # Upgrading a shared project in Max must leave the old public release
        # available to the exact Outlands and Plus manifests, including on cache hits.
        pins = TAB["pins"]("zoom")
        meta = TAB["metadata"]("zoom")
        older = TAB["pins"]("inscriber")["zoom"]
        self.assertNotEqual(CAT["snapshot_for"]("zoom"), CAT["snapshot_for"]("inscriber"))
        self.assertEqual(meta["version"], "0.1.0-experimental.119.8.24")
        public = {p["id"]: p for p in self.public["projects"] if p["kind"] == "modpack"}
        for key, pin in pins.items():
            public[key] = self.row(key, pin["kind"], pin)
        for project in list(public.values()):
            if project["kind"] == "modpack":
                for pin in project["versions"][0]["requires"]:
                    row = public[pin["id"]]
                    if all(v["version"] != pin["version"] for v in row["versions"]):
                        row["versions"].extend(self.row(pin["id"], "mod", pin)["versions"])
        official = dict(self.public, projects=list(public.values()))
        local = dict(self.private, projects=[self.row(CAT["PACK"], "modpack", meta, remote=False)])
        index, files = CAT["select"](official, local, "zoom")
        self.assertEqual(len(files), 119)
        self.assertEqual(files["zoom"]["sha256"], pins["zoom"]["sha256"])
        for key in ("zoom", "papillon_combat"):
            item = next(p for p in index["projects"] if p["id"] == key)
            self.assertEqual(len(item["versions"]), 2)
        shared = next(p for p in index["projects"] if p["id"] == "zoom")
        self.assertEqual(CAT["release"](shared, older)["version"], "3.0.5")
        cached = deepcopy(index)
        for entry in cached["projects"]:
            if entry["id"] in pins:
                CAT["release"](entry, pins[entry["id"]])["file"]["url"] = "file:///cache/" + entry["id"] + ".hmod"
        self.assertEqual(CAT["review"](official, cached, "zoom", cached=True), files)
        old = next(p for p in cached["projects"] if p["id"] == "zoom")
        CAT["release"](old, older)["file"]["url"] = "file:///cache/zoom.hmod"
        with self.assertRaises(ValueError):
            CAT["review"](official, cached, "zoom", cached=True)

    def test_cached_trial_review_protects_upstream_metadata_and_sibling_versions(self):
        fixture, downloads = self.build()
        combined = deepcopy(fixture)
        original = deepcopy(self.public)
        pins = TAB["pins"]("nightly")
        meta = TAB["metadata"]("nightly")
        for project in combined["projects"]:
            key = project["id"]
            if key in downloads:
                row = CAT["release"](project, pins[key])
                row["file"]["url"] = "file:///cache/" + key + ".hmod"
        # Reuse the multi-version fixture as the expected local lock.
        with patch.dict(TAB, pins=lambda target: pins, metadata=lambda target: meta):
            for target in ("panels", "inscriber", "zoom"):
                with self.subTest(target=target):
                    self.assertEqual(CAT["review"](self.public, combined, target, cached=True), downloads)
                    self.assertEqual(self.public, original)
                    broken = deepcopy(combined)
                    jade = next(p for p in broken["projects"] if p["id"] == "jade_horizon")
                    CAT["release"](jade, pins["jade_horizon"])["file"]["signature"] = "wrong"
                    with self.assertRaisesRegex(ValueError, "metadata"):
                        CAT["review"](self.public, broken, target, cached=True)
                    with self.assertRaisesRegex(ValueError, "every Max project"):
                        CAT["review"](self.public, fixture, target, cached=True)

    def test_cached_import_needs_an_authenticated_snapshot_and_a_nightly(self):
        for target in ("panels", "inscriber", "zoom"):
            with self.subTest(target=target):
                with self.assertRaisesRegex(ValueError, "public-index"):
                    IMPORT["smoke"](None, None, target, None, cached=True)
                with self.assertRaisesRegex(ValueError, "nightly"):
                    IMPORT["smoke"](None, None, target, None, cached=True, public_index="unused")

    def test_cache_keeps_public_key_and_other_edition_version(self):
        pins = {"jade_horizon": TAB["pins"]("panels")["jade_horizon"]}
        row = deepcopy(next(p for p in self.public["projects"] if p["id"] == "jade_horizon"))
        local = deepcopy(row)
        local["versions"][0]["file"]["url"] = "file:///cache/jade.hmod"
        earlier = dict(version="0.0.1", file={"url": "https://example.org/earlier.hmod"})
        row["versions"].append(deepcopy(earlier))
        catalog = {"projects": [row]}
        source = {"projects": [local, {"id": CAT["PACK"]}]}
        CAT["local_delivery"](catalog, source, pins)
        self.assertEqual(row["versions"], [local["versions"][0], earlier])
        self.assertEqual(row["key"], "fixture-key")
        for key, value in (("signature", "bad"), ("size", 2), ("name", "../jade.hmod")):
            changed = deepcopy(source)
            changed["projects"][0]["versions"][0]["file"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "metadata"):
                CAT["local_delivery"](catalog, changed, pins)
        local["key"] = "wrong-key"
        with self.assertRaisesRegex(ValueError, "project metadata"):
            CAT["local_delivery"](catalog, source, pins)
        with self.assertRaisesRegex(ValueError, "every Max project"):
            CAT["local_delivery"](catalog, {"projects": []}, pins)

    def test_patch_records_are_separate_from_older_structure_overlays(self):
        refs = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_references.py"))
        trial = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_patch_features.py"))
        provider = TAB["pins"]("panels")[refs["PROVIDER"]]
        self.assertEqual(provider["sha256"], trial["TRIAL_18"])
        self.assertEqual(refs["GEM_PROVIDERS"][trial["TRIAL_18"]], provider["version"])
        self.assertIn(trial["TRIAL_18"], refs["GARDEN_PROVIDERS"])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "overlay.zip"
            with ZipFile(path, "w") as z:
                for name in trial["expected_members"]():
                    z.writestr(name, b"changed")
            with ZipFile(path) as z, self.assertRaisesRegex(ValueError, "plant overlay"):
                refs["patch_additions"](z)
        data = {"data/regions_unexplored/worldgen/placed_feature/mineral_pool.json": {"sample": 1},
                "data/regions_unexplored/worldgen/feature/other.json": {}}
        self.assertEqual(refs["placed_regions"](data), {"regions_unexplored:mineral_pool": {"sample": 1}})

    def test_compact_names_leave_public_siblings_and_local_origins_untouched(self):
        local = {"file": {"name": "some_very_long_filename.hmod", "url": "file:///private/a.hmod",
                          "sha256": "a" * 64}}
        upstream = {"file": {"name": "official.hmod", "url": "https://example.org/f.hmod", "signature": "s"}}
        pack = {"file": {"name": "preview.hpack", "url": "file:///private/preview.hpack"}}
        before = deepcopy([local, upstream, pack])
        cat = {"projects": [dict(id="example", kind="mod", versions=[local, upstream]),
                            dict(id="pack", kind="modpack", versions=[pack])]}
        CAT["compact_names"](cat)
        before[0]["file"]["name"] = "example.hmod"
        self.assertEqual([local, upstream, pack], before)

    def test_compact_names_keep_already_short_local_filenames(self):
        file = {"name": "p.hmod", "url": "file:///private/p.hmod", "sha256": "a" * 64}
        row = {"file": file}
        catalog = {"projects": [dict(id="long_mod_id", kind="mod", versions=[row])]}
        CAT["compact_names"](catalog)
        self.assertEqual(row["file"], file)

    def test_exact_rows_and_multiple_editions(self):
        before = deepcopy(self.public)
        merged, files = self.build()
        self.assertEqual(before, self.public)
        self.assertEqual(len(files), 118)
        self.assertEqual(CAT["review"](self.public, merged, "nightly"), files)
        self.assertEqual(files["jade_horizon"]["signature"], "fixture-signature")
        by_id = {p["id"]: p for p in merged["projects"]}
        self.assertEqual(by_id["jade_horizon"]["key"], "fixture-key")
        self.assertEqual(len(by_id[self.private_id]["versions"]), 2)
        self.assertEqual(len(by_id["papillon_combat"]["versions"]), 2)
        self.assertEqual(sum(p["kind"] == "modpack" for p in by_id.values()), 3)

    def test_public_import_revalidates_origins_and_metadata(self):
        for field in ("url", "signature", "sha256", "size"):
            with self.subTest(field=field):
                index, _ = self.build()
                index = deepcopy(index)
                row = next(p for p in index["projects"] if p["id"] == "jade_horizon")
                row["versions"][0]["file"][field] = "changed"
                with self.assertRaises(ValueError):
                    CAT["review"](self.public, index, "nightly")

    def test_public_conflicts_stop_the_build(self):
        by_id = {p["id"]: p for p in self.public["projects"]}
        by_id["horizon_infinity_plus"]["versions"][0]["requires"].pop()
        with self.assertRaisesRegex(ValueError, "pack requirements"):
            self.build()

    def test_cannot_replace_a_signed_release_with_an_unsigned_one(self):
        signed = next(p for p in self.public["projects"] if p["id"] == "jade_horizon")
        del signed["versions"][0]["file"]["signature"]
        with self.assertRaisesRegex(ValueError, "signature"):
            self.build()

    def test_invalid_or_revoked_origins_are_rejected(self):
        with TemporaryDirectory() as temp:
            altered = Path(temp) / "index.json"
            altered.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "reviewed"):
                CAT["verified_snapshot"](altered)
        self.public["revoked"].append(dict(id=self.private_id))
        with self.assertRaisesRegex(ValueError, "Revoked"):
            self.build()

    def test_unreviewed_local_release_is_rejected(self):
        self.private["projects"][0]["versions"][0]["file"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "one exact release"):
            self.build()

    def test_local_release_requires_a_launcher_file_origin(self):
        entry = self.private["projects"][0]["versions"][0]["file"]
        for value in ("file://outside.example/a.hmod", "file:///local/a.hmod?query=yes",
                      "file:/local/a.hmod", "file:////outside.example/share/a.hmod"):
            with self.subTest(origin=value):
                entry["url"] = value
                with self.assertRaisesRegex(ValueError, "local release"):
                    self.build()

    def test_preflight_defers_public_asset_providers_to_installed_verification(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            pack_id = IMPORT["PACK"]
            pack = root / "max.hpack"
            local_file = root / "local with space.hmod"
            with ZipFile(local_file, "w") as archive:
                archive.writestr("horizon-mod.toml", (
                    'id = "local"\nversion = "1.0.0"\n[native]\n'
                    'game = "26.4.1"\nhorizon = "revision"\nmixins = "mixins"\n'
                ))
            local_hash = sha256(local_file.read_bytes()).hexdigest()
            pins = {
                "placement": dict(kind="mod", version="1.0.0", sha256="a" * 64),
                "art": dict(kind="mod", version="1.0.0", sha256="b" * 64),
                "local": dict(kind="native-mod", version="1.0.0", sha256=local_hash),
            }
            requires = [dict(id=k, version=p["version"], sha256=p["sha256"])
                        for k, p in pins.items()]
            manifest = [f'id = "{pack_id}"', 'version = "1.0.0"']
            for req in requires:
                manifest.append("[[mods]]")
                manifest.extend(f'{key} = "{value}"' for key, value in req.items())
            with ZipFile(pack, "w") as archive:
                archive.writestr("horizon-modpack.toml", "\n".join(manifest))

            meta = dict(version="1.0.0", sha256=sha256(pack.read_bytes()).hexdigest())
            packed = self.row(pack_id, "modpack", meta, remote=False)
            packed["versions"][0].update(requires=requires)
            packed["versions"][0]["file"].update(url="file:///" + pack.as_posix().lstrip("/"),
                                                  size=pack.stat().st_size)
            projects = {key: self.row(key, pin["kind"], pin, remote=key != "local")
                        for key, pin in pins.items()}
            local = projects["local"]["versions"][0]
            local.update(game="26.4.1", api="native-1/revision/mixins")
            local_ref = local["file"]
            local_ref.update(url="file:///" + local_file.as_posix().lstrip("/"),
                             size=local_file.stat().st_size)
            public = {key: projects[key]["versions"][0]["file"] for key in ("placement", "art")}
            index = dict(schema=1, projects=[packed, *projects.values()], revoked=[])

            with patch.dict(IMPORT["TAB"], {"pins": lambda _: pins, "metadata": lambda _: meta,
                                            "PLACEMENT_FEATURES": {"placement": ()},
                                            "ART_PROVIDERS": {"art"}}), patch.dict(
                                                IMPORT["preflight"].__globals__,
                                                {"COUNTS": {"mod": 2, "native-mod": 1}}):
                self.assertEqual(IMPORT["preflight"](index, "nightly", public_files=public)[0],
                                 meta | {"kind": "modpack"})
                with self.assertRaisesRegex(ValueError, "local pack archive"):
                    IMPORT["preflight"](index, "nightly")
                local_ref["url"] = local_file.as_uri()
                with self.assertRaises(OSError):
                    IMPORT["preflight"](index, "nightly", public_files=public)
                local_ref["url"] = "file:///" + local_file.as_posix().lstrip("/")
                local_file.write_bytes(b"changed local archive")
                with self.assertRaisesRegex(ValueError, "local"):
                    IMPORT["preflight"](index, "nightly", public_files=public)

    def test_installed_public_verdicts_match_signature_policy(self):
        with TemporaryDirectory() as temp:
            home = Path(temp)
            record = home / "mod-browser.json"
            rows = [{"project": "signed", "verdict": "Verified"},
                    {"project": "unsigned", "verdict": "Unsigned"}]
            record.write_text(json.dumps(dict(entries=rows)), encoding="utf-8")
            public = {"signed": {"signature": "fixture"}, "unsigned": {}}
            self.assertEqual(IMPORT["verify_download_trust"](home, public), 1)
            rows[0]["verdict"] = "Unsigned"
            record.write_text(json.dumps(dict(entries=rows)), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "signed"):
                IMPORT["verify_download_trust"](home, public)


if __name__ == "__main__":
    unittest.main()
