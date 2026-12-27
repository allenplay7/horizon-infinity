"""Orchestration coverage. Stub the launcher and build steps, never compile native code."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
WORKSHOP = runpy.run_path(str(ROOT / "tools/install-workshop.py"))
PARSE = runpy.run_path(str(ROOT / "tools/install.py"))["parse_args"]
BUILD = "native-0342a42-012345abcdef"


class FakeLauncher:
    def __init__(self, root):
        self.root = root
        self.rows = [dict(id="horizon", selected=True, home=str(root), version="unchanged", name="Previous")]
        self.builds = 0

    def query(self, command, action, *args):
        assert command == "instance"
        if action == "list":
            return [r.copy() for r in self.rows]
        if action == "create":
            self.rows[0]["selected"] = False
            folder = self.root / "fresh"
            folder.mkdir()
            self.rows.append(dict(id="fresh", selected=True, name=args[0], home=str(folder), version=None))
            return self.rows[-1].copy()
        if action == "select":
            for row in self.rows:
                row["selected"] = row["id"] == args[0]
        elif action == "version":
            assert args[0] == "fresh"
            self.rows[-1]["version"] = args[1]
        else:
            raise AssertionError(action)

    def build(self, source, ident):
        assert ident == "fresh" and source.name == "native-source"
        self.builds += 1
        self.rows[-1]["version"] = BUILD


class TestWorkshopInstall(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root = Path(t.name).resolve()
        self.versions = root / "versions"
        self.home = root / "fresh"
        self.engine = self.versions / BUILD
        self.client = FakeLauncher(root)
        self.args = PARSE(["--workshop", "--trust-native-code", "--reuse-structures", str(root)])
        base = self.versions / WORKSHOP["BASE"]
        for folder in ("assets", "data", "worldgen"):
            (base / ".local/horizon-client/26.4.1" / folder).mkdir(parents=True)
        (base / ".installed").touch()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, INFINITY_CACHE=str(root / "cache")))
        self.install = WORKSHOP["install"]
        self.globals = self.install.__globals__

    def stub(self, name, **kwargs):
        mock = Mock(name=name, **kwargs)
        self.stack.enter_context(patch.dict(self.globals, {name: mock}))
        return mock

    def arrange(self):
        self.stack.enter_context(patch.dict(WORKSHOP["PAIR"], verified_structures=Mock()))
        self.stub("sdk_files", return_value=self.versions)
        self.stub("consent", return_value=True)
        self.verifier = self.stub("check_home")
        self.engine_check = self.stub("verify_engine", return_value=self.engine)
        self.finish = self.stub("finish")
        self.reuse = self.stub("reuse_engine", return_value=self.engine)

        def prepare(path, sdk, outlands):
            self.assertTrue(outlands)
            (path / "client").mkdir(parents=True)
            (path / "client/options.txt").write_text("resourcePacks:[]")
            (path / "server").mkdir()
            (path / "native-source").mkdir()
            return {"native_sources": {k: v["sha256"] for k, v in WORKSHOP["projects"]().items()}}

        self.stack.enter_context(patch.dict(WORKSHOP["STAGE"], stage=prepare))

    def test_reuse_restores_selection_and_never_compiles(self):
        self.arrange()
        result = self.install(self.client, self.versions, self.args)
        self.assertEqual(result["version"], BUILD)
        self.assertEqual(self.client.builds, 0)
        self.assertTrue(self.client.rows[0]["selected"])
        self.assertTrue((self.home / "Workshop/server").is_dir())
        self.assertFalse((self.home / WORKSHOP["PENDING"]).exists())
        self.finish.assert_called_once()
        self.verifier.assert_called_once()
        with self.assertRaisesRegex(ValueError, "Existing Workshop"):
            self.install(self.client, self.versions, self.args)
        receipt = self.home / "Workshop" / WORKSHOP["PAIR"]["RECEIPT"]
        pin = WORKSHOP["PAIR"]["read"]("pack/workshop-cinnamon.json")
        for source, notice in (("previous_sha256", True), ("resource_sha256", False)):
            receipt.write_text(json.dumps({"resources": {"infinity-layers.zip": pin[source]}}))
            with patch("builtins.print") as log:
                self.install(self.client, self.versions, PARSE(["--check-workshop"]))
            self.assertEqual("repair-workshop.py" in str(log.call_args_list), notice)
        self.assertEqual(self.verifier.call_count, 3)

    def test_first_build_failure_can_resume_without_new_instance(self):
        self.arrange()
        self.reuse.return_value = None
        self.finish.side_effect = ValueError("missing structure")
        with self.assertRaisesRegex(ValueError, "missing structure"):
            self.install(self.client, self.versions, self.args)
        self.assertTrue(self.client.rows[0]["selected"])
        self.assertEqual(self.client.builds, 1)
        self.assertTrue((self.home / WORKSHOP["PENDING"]).exists())
        self.assertFalse((self.home / "Workshop").exists())
        self.engine_check.assert_called_once()
        self.reuse.return_value = self.engine
        self.finish.side_effect = None
        self.install(self.client, self.versions, self.args)
        self.assertEqual(self.client.builds, 1)
        self.assertEqual(len(self.client.rows), 2)

    def test_changed_pending_instance_refused(self):
        self.arrange()
        self.verifier.side_effect = ValueError("last verification failed")
        with self.assertRaisesRegex(ValueError, "last verification"):
            self.install(self.client, self.versions, self.args)
        (self.home / "saves").mkdir()
        with self.assertRaisesRegex(ValueError, "existing Workshop file"):
            self.install(self.client, self.versions, self.args)
        self.assertTrue((self.home / "saves").is_dir())

    def test_rejects_disabled_native_code_before_world_check(self):
        with self.assertRaisesRegex(ValueError, "Native permission"):
            WORKSHOP["check_home"]({}, self.versions)

    def test_skip_unrelated_broken_receipt_but_reject_damaged_match(self):
        bad = self.versions / "native-0342a42-000000000000"
        bad.mkdir()
        (bad / "native-mods.json").write_text("not JSON")
        self.engine.mkdir()
        ref = {"mods": [{"id": "a", "sha256": "123"}]}
        (self.engine / "native-mods.json").write_text(json.dumps(ref))
        verify = self.stub("verify_engine", side_effect=ValueError("bad DLL"))
        with self.assertRaisesRegex(ValueError, "bad DLL"):
            WORKSHOP["reuse_engine"](self.versions, {"a": {"sha256": "123"}})
        verify.assert_called_once()

    def test_refuse_changed_sdk(self):
        sdk = self.versions / "sdk"
        sdk.mkdir()
        (sdk / "sdk.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Unexpected Workshop SDK"):
            WORKSHOP["sdk_files"](self.versions, self.versions, sdk)

    def test_bad_structure_stops_before_instance_creation(self):
        self.arrange()
        WORKSHOP["PAIR"]["verified_structures"].side_effect = ValueError("changed archive")
        with self.assertRaisesRegex(ValueError, "changed archive"):
            self.install(self.client, self.versions, self.args)
        self.assertEqual(len(self.client.rows), 1)
        self.assertEqual(self.client.builds, 0)

    def test_server_settings_checked_before_mod_inventory(self):
        self.stub("consent", return_value=True)
        self.stub("verify_engine", return_value=self.engine)
        folder = self.home / "Workshop/server"
        folder.mkdir(parents=True)
        resources = WORKSHOP["prepared_resources"](self.versions)
        for resource, online, message in ((self.home, "true", "resources"), (resources, "false", "authentication")):
            (folder / "server.toml").write_text(
                f'[engine]\npath="{self.engine.as_posix()}/horizon-client.exe"\n'
                f'resources="{resource.as_posix()}"\n[server]\nonline_mode={online}\n', "utf8")
            with self.assertRaisesRegex(ValueError, message):
                WORKSHOP["check_home"]({"home": self.home, "version": BUILD}, self.versions)

    @unittest.skipUnless(os.getenv("INFINITY_WORKSHOP_INSTANCE"), "requires a launcher install")
    def test_installed_pair_after_play(self):
        home = Path(os.environ["INFINITY_WORKSHOP_INSTANCE"])
        versions = Path(os.environ["INFINITY_WORKSHOP_VERSIONS"])
        engine = WORKSHOP["reuse_engine"](versions, WORKSHOP["projects"]())
        self.assertIsNotNone(engine)
        WORKSHOP["check_home"]({"home": home, "version": engine.name}, versions)
