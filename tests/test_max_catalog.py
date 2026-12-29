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
