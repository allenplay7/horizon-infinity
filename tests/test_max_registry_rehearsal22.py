from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


FIXTURE = Path(__file__).with_name("max-registry-rehearsal22.json")
TOOL = runpy.run_path(str(FIXTURE.parents[1] / "tools/max_registry_trial.py"))


def lock_sha256(pins):
    locks = sorted([key, row["version"], row["sha256"]] for key, row in pins.items())
    return sha256(json.dumps(locks, separators=(",", ":")).encode()).hexdigest()


class TestMaxRegistryRehearsal22(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(FIXTURE.read_bytes())

    def test_exact_candidate_preserves_all_locks(self):
        exact = self.report["exact"]
        pack = TOOL["TRIAL"]["panels"]
        expected = TOOL["panel_pins"]()

        self.assertTrue(self.report["technical_fixture"])
        self.assertFalse(self.report["published"])
        self.assertEqual((exact["pack"]["version"], exact["pack"]["sha256"]),
                         (pack["version"], pack["sha256"]))
        self.assertEqual(len(expected), 119)
        self.assertEqual(exact["lock_sha256"], lock_sha256(expected))
        self.assertEqual(exact["chunkmap"]["sha256"], expected["chunkmap"]["sha256"])
        self.assertEqual(exact["chunkmap"]["version"], "0.3.1")
        self.assertFalse(exact["chunkmap"]["signature_present"])
        self.assertEqual(exact["exit_codes"], {"pack": 0, "review": 0, "check": 1, "build": 1})
        self.assertEqual(list(exact["stock_admission_conflicts"]), ["chunkmap"])
        self.assertIn("owner signature", exact["stock_admission_conflicts"]["chunkmap"][0])
        self.assertEqual(exact["counts"], {"public_mod": 93, "local_mod": 26, "local_pack": 1})
        self.assertEqual((exact["grouped_projects"], exact["staged_copy_bytes"]), (120, 0))

    def test_signed_control_resolves_all_locks_with_one_substitution(self):
        exact, control = (self.report[key] for key in ("exact", "control"))
        expected = TOOL["panel_pins"]()
        signed_chunkmap = control["chunkmap"]
        expected["chunkmap"] = {
            field: signed_chunkmap[field] for field in ("version", "sha256")
        }

        self.assertEqual(signed_chunkmap["version"], "0.3.0")
        self.assertTrue(signed_chunkmap["signature_present"])
        self.assertNotEqual(signed_chunkmap["sha256"], exact["chunkmap"]["sha256"])
        self.assertEqual(control["pack"]["version"], exact["pack"]["version"] + ".control.1")
        self.assertNotEqual(control["pack"]["sha256"], exact["pack"]["sha256"])
        self.assertEqual(control["exit_codes"], {"pack": 0, "review": 0, "check": 0, "build": 0})
        self.assertEqual(control["stock_admission_conflicts"], {})
        self.assertEqual(control["counts"], {"public_mod": 94, "local_mod": 25, "local_pack": 1})
        self.assertEqual((control["grouped_projects"], control["staged_copy_bytes"]), (120, 0))
        self.assertEqual(control["generated_required_locks"], 119)
        self.assertEqual(control["lock_sha256"], lock_sha256(expected))


if __name__ == "__main__":
    unittest.main()
