"""Exercise release verification without contacting GitHub or Horizon."""

from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/verify-registry-release.py"))


class ReleaseAssetTests(unittest.TestCase):
    def setUp(self):
        self.pack, data = TOOL["BUILD"]["archive"]()
        version = self.pack["version"]
        self.tag = f"v{version}"
        self.name = f"{self.pack['id']}-{version}.hpack"
        self.digest = sha256(data).hexdigest()
        self.local = {self.name: data, self.name + ".sha256": f"{self.digest}  {self.name}\n".encode()}
        self.committed = self.local.copy()
        self.public = {self.release_url(name): content for name, content in self.local.items()}
        self.index = {"schema": 1, "revoked": [], "projects": [
            {"id": pin["id"], "kind": "mod", "versions": [{
                "api": "0.2", "game": self.pack["game"], "version": pin["version"],
                "file": {"sha256": pin["sha256"]},
            }]} for pin in self.pack["mods"]
        ]}

    def release_url(self, filename):
        return f"{TOOL['RELEASES']}/{self.tag}/{filename}"

    def fetch(self, url, limit):
        if url == TOOL["INDEX"]:
            return json.dumps(self.index).encode()
        return self.public[url]

    def verify(self):
        return TOOL["verify"](self.local.__getitem__, self.committed.__getitem__, self.fetch)

    def test_reports_matching_assets_before_and_after_listing(self):
        expected = self.tag, len(self.pack["mods"]), self.digest
        self.assertEqual(self.verify(), (*expected, False))
        url = f"https://github.com/horizon-rust/horizon-mods/releases/download/{self.name.removesuffix('.hpack')}/{self.name}"
        self.public[url] = self.local[self.name]
        listed_version = {"version": self.pack["version"], "game": self.pack["game"], "api": "1",
                          "requires": self.pack["mods"][::-1], "file": {"sha256": self.digest,
                                  "url": url, "name": self.name, "size": len(self.public[url])}}
        self.index["projects"].append({"id": self.pack["id"], "kind": "modpack", "versions": [listed_version]})
        self.assertEqual(self.verify(), (*expected, True))
        for obj, field, bad in [(listed_version, "requires", self.pack["mods"][:-1]),
                                (listed_version, "game", "26.3"), (listed_version, "api", "2"),
                                (listed_version["file"], "url", "file:///local.hpack"),
                                (listed_version["file"], "size", 1)]:
            with self.subTest(field=field):
                original, obj[field] = obj[field], bad
                with self.assertRaisesRegex(ValueError, "dependency list differs"):
                    self.verify()
                obj[field] = original
        self.public[url] = b"broken"
        with self.assertRaisesRegex(ValueError, "registry download differs"):
            self.verify()
        listed_version["file"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Registry lists a different checksum"):
            self.verify()

    def test_rejects_mismatches_in_local_committed_and_public_files(self):
        for assets, name, error in [
            (self.local, self.name, "Local dist"),
            (self.committed, self.name, "Committed dist"),
            (self.public, self.release_url(self.name), "GitHub release"),
            (self.public, self.release_url(self.name + ".sha256"), "GitHub release"),
        ]:
            with self.subTest(name=name, source=error):
                original = assets[name]
                assets[name] = bytes([original[0] ^ 1]) + original[1:]
                with self.assertRaisesRegex(ValueError, error):
                    self.verify()
                assets[name] = original

    def test_rejects_modified_and_revoked_dependency_pins(self):
        pin = self.pack["mods"][0]
        message = "Unpublished, mismatched or revoked registry entry for " + pin["id"]
        version = self.index["projects"][0]["versions"][0]
        version["file"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, message):
            self.verify()
        version["file"]["sha256"] = pin["sha256"]
        for revocation in [pin, {"id": pin["id"]}]:
            self.index["revoked"] = [revocation]
            with self.subTest(revocation=revocation), self.assertRaisesRegex(ValueError, message):
                self.verify()


if __name__ == "__main__":
    unittest.main()
