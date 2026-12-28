"""Reject incomplete original downloads or different runtime registrations."""
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "tools/max_references.py"))
VERIFY = TOOL["verify_selection"]
LOG = "Horizon: worldgen data loaded in 0.5s"


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.jars, entries, definitions = [], [], {}
        tables = {"structure": {}, "biome": {}}
        for namespace, count in TOOL["COUNTS"].items():
            take = []
            binary = BytesIO()
            with ZipFile(binary, "w") as jar:
                jar.writestr("irrelevant.txt", "ignored")
                for i in range(count):
                    kind = "biome" if namespace == "nullscape" else "structure"
                    key = f"{namespace}:test_{i}"
                    name = f"data/{namespace}/worldgen/{kind}/test_{i}.json"
                    text = json.dumps({"id": key})
                    take.append(name)
                    jar.writestr(name, text)
                    tables[kind][key] = text
                    definitions[name] = sha256(text.encode()).hexdigest()
            digest = sha512(binary.getvalue()).hexdigest()
            (self.home / (digest + ".jar")).write_bytes(binary.getvalue())
            row = dict(id=namespace, sha512=digest, version="1")
            self.jars.append(dict(row, take=take, url="https://example.invalid/test.jar"))
            entries.append(dict(jar=row, url=self.jars[-1]["url"], owners=[TOOL["PROVIDER"]], side="both"))
        (self.home / "horizon-mod-jar-inputs.json").write_text(json.dumps(entries))
        (self.home / "worldgen").mkdir()
        for kind, table in tables.items():
            (self.home / "worldgen" / (kind + "s.json")).write_text(json.dumps(table))
        canonical = json.dumps(definitions, sort_keys=True, separators=(",", ":")).encode()
        self.digest = sha256(canonical).hexdigest()

    def verify(self):
        with patch.dict(VERIFY.__globals__, DEFINITIONS=self.digest):
            return VERIFY({"jar": self.jars}, self.home, cache=self.home, log=LOG)

    def test_registered_client_and_server_materialized_the_same_inputs(self):
        record = json.loads((ROOT / "tests/max-references.json").read_bytes())
        lock = json.loads((ROOT / "registry/max-tab.json").read_bytes())
        self.assertEqual(record["sha256"], lock["references"]["sha256"])
        self.assertEqual(record["imported"], dict(verified=119, enabled=86, held_native=33, selection_checks=2))
        self.assertEqual(record["provider_payload"], ["horizon-mod.toml"])
        upgrade = record["direct_upgrade"]
        self.assertTrue(upgrade["same_selected_instance"] and upgrade["marker_preserved"]
                        and upgrade["user_zip_preserved"])
        self.assertEqual(upgrade["inputs"], record["installed_inputs"])
        self.assertEqual(upgrade["verified"], 119)
        self.assertEqual(len(upgrade["overrides"]["missing"]), 4)
        for side in ("runtime", "dedicated"):
            build = record["build"][side]
            self.assertTrue(build["hyacinth_verified"])
            self.assertEqual(build["registrations"], dict(
                originals=4, definitions=98, bound=98, sha256=TOOL["DEFINITIONS"]))
        save = record["assisted_survival"]
        self.assertEqual(save["jei_apples_transferred"], 9)
        self.assertEqual(save["items_after_reload"]["cratedelight:apple_crate"], 2)
        self.assertTrue(all(n > 0 for n in save["frames"]))

    def test_upgraded_multiplayer_guest_keeps_its_smelting_output(self):
        record = json.loads((ROOT / "tests/max-references.json").read_bytes())
        guest = record["upgrade_guest"]
        self.assertEqual(guest["defaults"]["missing"], record["direct_upgrade"]["overrides"]["missing"])
        self.assertFalse(guest["defaults"]["resource_packs_match"])
        self.assertEqual(guest["runtime"]["registrations"]["worldgen_source"], "dedicated")
        self.assertEqual(guest["runtime"]["registrations"]["bound"], 98)
        self.assertEqual(guest["decode_errors"], 0)
        furnace = guest["foundry"]
        ingot = "minecraft:iron_ingot"
        self.assertEqual(furnace["initial"]["minecraft:raw_iron"], furnace["jei_raw_iron"])
        self.assertEqual(furnace["output"], furnace["jei_raw_iron"])
        self.assertEqual(furnace["initial"][ingot] + furnace["output"], furnace["inventory"][ingot])
        self.assertGreater(furnace["xp_gained"], 0)
        self.assertEqual(furnace["second_payout"], 0)
        self.assertFalse(furnace["saved_stacks"] or furnace["saved_recipe_credit"])

    def test_complete_originals_and_bindings(self):
        self.assertEqual(self.verify(), dict(definitions=98, bound=98, originals=4, sha256=self.digest))
        with self.assertRaisesRegex(ValueError, "reviewed 98"):
            VERIFY({"jar": self.jars}, self.home)

    def test_changed_original(self):
        (self.home / (self.jars[0]["sha512"] + ".jar")).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed original"):
            self.verify()

    def test_directory_instead_of_exact_members(self):
        self.jars[0]["take"][0] = "data/nullscape"
        with self.assertRaisesRegex(ValueError, "Ambiguous or missing"):
            self.verify()

    def test_rejected_or_replaced_registration(self):
        path = self.home / "worldgen/biomes.json"
        table = json.loads(path.read_bytes())
        table["nullscape:test_0"] = "{}"
        path.write_text(json.dumps(table))
        with self.assertRaisesRegex(ValueError, "missing world registration"):
            self.verify()

    def test_remote_worldgen_requires_the_matching_loopback_server(self):
        source = TOOL["generation_source"]
        guest = "Horizon: first frame after 1 ms\nchunkmap: map data folder worlds/mp_127_0_0_1_12345\n"
        server = LOG + "\nStarting Minecraft server on 127.0.0.1:12345\n"
        login = "Guest[/127.0.0.1:13579] logged in with entity id 1"
        self.assertEqual(source(guest, server + login), "dedicated")
        self.assertEqual(source(LOG, None), "local")
        for other in (None, server, server.replace("12345", "12346") + login, server.replace(LOG, "") + login):
            with self.assertRaisesRegex(ValueError, "world generation"):
                source(guest, other)

    def test_missing_accepted_origins(self):
        (self.home / "horizon-mod-jar-inputs.json").write_text("[]")
        with self.assertRaisesRegex(ValueError, "missing original inputs"):
            self.verify()
