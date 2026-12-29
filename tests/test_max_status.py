import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


STATUS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/max_status.py"))
status = STATUS["status"]


class TestMaxStatus(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "pack/home"
        self.home.mkdir(parents=True)
        self.launcher = self.root / "launcher"
        self.launcher.mkdir()
        self.settings = self.launcher / "settings.json"
        self.settings.write_text(json.dumps({"instance": "pack:" + STATUS["PACK"],
                                             "native_mods_allowed_at": 1}), encoding="utf-8")
        self.record = self.home.parent / "pack.json"
        self.write_record(STATUS["VERSION"])
        self.activation = dict(enabled=119, native_enabled=33, native_disabled=[], content_disabled=[],
                               withheld_at_last_install=33)
        self.audit = dict(mismatches={}, defaults=dict(resource_packs_match=True),
                          verified=119, expected=119, activation=self.activation)
        self.check = Mock(return_value=dict(projects=33, libraries=35, left_out=[]))
        self.mock = Mock(return_value=self.audit)
        for context in [
            patch.dict(STATUS["UPGRADE"], audit=self.mock),
            patch.dict(status.__globals__, verify_inputs=Mock(return_value=dict(originals=4, definitions=98)),
                       verify_build=self.check),
        ]:
            context.start()
            self.addCleanup(context.stop)

    def write_record(self, version):
        self.record.write_text(json.dumps(dict(id=STATUS["PACK"], version=version)), encoding="utf-8")

    def step(self, want):
        result = status(self.home, self.launcher)
        self.assertEqual(result["stage"], want)
        self.assertEqual(result["ready"], want == "ready")
        text = STATUS["format_status"](result)
        self.assertIn(want.upper(), text)
        self.assertNotIn(str(self.root), text)
        return text

    def test_player_before_import_or_with_public_edition(self):
        self.write_record("0.1.0-rc.1")
        self.step("edition")
        self.record.unlink()
        self.step("import")
        self.assertFalse(self.record.exists())
        self.mock.assert_not_called()

    def test_held_history_does_not_imply_off(self):
        self.step("ready")
        self.mock.assert_called_once_with(self.home, "panels")
        self.check.assert_called_once()
        self.activation.update(enabled=86, native_enabled=0, native_disabled=["jei_hzn"])
        self.assertIn("jei_hzn", self.step("review"))
        self.check.assert_called_once()

    def test_review_explains_saved_version_without_guessing_or_showing_local_text(self):
        self.activation.update(enabled=86, native_enabled=0, native_disabled=["jei_hzn"])
        path = self.launcher / "instances.json"
        for tag, kind, phrase in (
            (None, "latest", "follows Latest"),
            (STATUS["NIGHTLY"], "nightly", STATUS["NIGHTLY"]),
            ("native-a397cae-123456789abc", "native", "an a397cae native tag"),
            ("private-tag\nwith controls", "other", "Instance settings > Installation"),
        ):
            with self.subTest(kind=kind):
                saved = json.dumps({"instances": {"pack:" + STATUS["PACK"]: {"version": tag}}})
                path.write_text(saved, encoding="utf-8")
                result = status(self.home, self.launcher)
                self.assertEqual((result["stage"], result["ready"]), ("review", False))
                self.assertEqual(result["version_pin"]["kind"], kind)
                text = STATUS["format_status"](result)
                self.assertIn(phrase, text)
                self.assertNotIn("private-tag", json.dumps(result) + text)
                self.assertNotIn("123456789abc", json.dumps(result) + text)
                self.assertEqual(path.read_text(encoding="utf-8"), saved)
        path.write_text("broken-private-data", encoding="utf-8")
        result = status(self.home, self.launcher)
        self.assertEqual((result["stage"], result["version_pin"]["kind"]), ("review", "unavailable"))
        self.assertNotIn("broken-private-data", json.dumps(result))
        self.check.assert_not_called()

    def test_zoom_fresh_import_shows_the_exact_nightly_before_the_native_list(self):
        self.write_record(STATUS["TAB"]["metadata"]("zoom")["version"])
        self.activation.update(enabled=86, native_enabled=0, native_disabled=["jei_hzn"])
        result = status(self.home, self.launcher, "zoom")
        text = STATUS["format_status"](result)
        self.assertEqual(result["version_pin"]["kind"], "latest")
        self.assertLess(text.index(STATUS["NIGHTLY"]), text.index("Native projects off"))
        self.assertIn("Instance settings > Installation", text)
        self.assertFalse((self.launcher / "instances.json").exists())

    def test_build_failure_distinguishes_unpinned_and_already_selected_native(self):
        self.write_record(STATUS["TAB"]["metadata"]("zoom")["version"])
        self.check.side_effect = ValueError("private-path")
        path = self.launcher / "instances.json"
        for tag, kind in ((None, "latest"), ("private-tag", "other"), (STATUS["NIGHTLY"], "nightly"),
                          ("native-a397cae-123456789abc", "native")):
            with self.subTest(kind=kind):
                original = json.dumps({"instances": {"pack:" + STATUS["PACK"]: {"version": tag}}})
                path.write_text(original, encoding="utf-8")
                result = status(self.home, self.launcher, "zoom")
                self.assertEqual((result["stage"], result["version_pin"]["kind"]), ("build", kind))
                self.assertFalse(result["ready"])
                text = STATUS["format_status"](result)
                self.assertIn("33 compiled", text)
                self.assertEqual("Instance settings > Installation" in text, kind in ("latest", "other"))
                self.assertNotIn("private-", text)
                self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_switches_are_not_compilation(self):
        self.check.side_effect = ValueError("private-path")
        self.assertNotIn("private-path", self.step("build"))
        self.activation["content_disabled"] = ["jade_horizon"]
        self.assertIn("jade_horizon", self.step("content"))
        self.check.assert_called_once()

    def test_xnet_reimport_warns_even_with_current_pack_record(self):
        self.write_record(STATUS["TAB"]["metadata"]("xnet-items")["version"])
        for kind in ("missing", "changed"):
            self.audit["defaults"] = {"resource_packs_match": False, kind: ["resourcepacks/infinity-xnet.zip"]}
            result = status(self.home, self.launcher, "xnet-items")
            self.assertEqual(result["stage"], "resources")
            self.assertIn("fresh profile", result["action"])
            self.assertIn("infinity-xnet.zip", result["action"])
            self.assertFalse(result["ready"])
        self.check.assert_not_called()

    def test_drawers_reimport_diagnoses_preserved_old_layer(self):
        self.write_record(STATUS["TAB"]["metadata"]("drawers")["version"])
        for kind in ("missing", "changed"):
            self.audit["defaults"] = {"resource_packs_match": False, kind: ["resourcepacks/infinity-layers.zip"]}
            result = status(self.home, self.launcher, "drawers")
            self.assertEqual(result["stage"], "resources")
            self.assertIn("fresh profile", result["action"])
            self.assertIn("infinity-layers.zip", result["action"])
            self.assertFalse(result["ready"])
        self.check.assert_not_called()

    def test_bad_content_or_resources(self):
        self.audit["mismatches"] = {"jei_hzn": {"version_matches": False}}
        self.assertIn("jei_hzn", self.step("files"))
        self.audit["mismatches"] = {}
        self.audit["defaults"]["resource_packs_match"] = False
        self.step("resources")
        self.audit["defaults"]["resource_packs_match"] = True
        status.__globals__["verify_inputs"].side_effect = ValueError("wrong originals")
        self.step("inputs")
        self.check.assert_not_called()

    def test_real_pin_must_be_a_native_engine(self):
        self.assertIsNone(STATUS["selected_tag"](self.launcher))
        for tag in ("../elsewhere", None, STATUS["NIGHTLY"], "native-0ee5716-123456789abc"):
            path = self.launcher / "instances.json"
            path.write_text(json.dumps({"instances": {"pack:" + STATUS["PACK"]: {"version": tag}}}))
            self.assertEqual(STATUS["selected_tag"](self.launcher), tag)
            with self.assertRaisesRegex(ValueError, "native build"):
                STATUS["verify_build"](self.home, self.launcher, tag)
        self.assertFalse((self.launcher / "versions").exists())

    def test_native_build_requires_publication_and_an_executable(self):
        tag = "native-a397cae-123456789abc"
        folder = self.launcher / "versions" / tag
        folder.mkdir(parents=True)
        nightly = folder.parent / STATUS["NIGHTLY"]
        nightly.mkdir()
        with self.assertRaisesRegex(ValueError, r"\.installed"):
            STATUS["verify_build"](self.home, self.launcher, tag)
        (folder / ".installed").touch()
        client = folder / "horizon-client.exe"
        with self.assertRaisesRegex(ValueError, "horizon-client.exe"):
            STATUS["verify_build"](self.home, self.launcher, tag)
        client.touch()
        with self.assertRaisesRegex(ValueError, "empty"):
            STATUS["verify_build"](self.home, self.launcher, tag)
        client.write_bytes(b"client")
        with self.assertRaisesRegex(ValueError, STATUS["NIGHTLY"]):
            STATUS["verify_build"](self.home, self.launcher, tag)

    def test_verified_build_alone_does_not_select_or_allow_native_mods(self):
        self.settings.write_text(json.dumps({"instance": "pack:" + STATUS["PACK"]}), encoding="utf-8")
        self.assertIn("does not record native permission", self.step("review"))
        self.settings.write_text(json.dumps({"instance": "horizon", "native_mods_allowed_at": 1}), encoding="utf-8")
        self.assertIn("launcher sidebar", self.step("select"))
        self.settings.unlink()
        self.step("launcher")
        self.assertFalse(self.settings.exists())

    def test_malformed_record_does_not_expose_local_content(self):
        self.record.write_text("not-json-sensitive-string")
        self.assertNotIn("sensitive", self.step("files"))
        self.check.assert_not_called()

    def test_different_releases_cannot_be_audited_as_each_other(self):
        panels = STATUS["VERSION"]
        inscriber = STATUS["TAB"]["metadata"]("inscriber")["version"]
        zoom = STATUS["TAB"]["metadata"]("zoom")["version"]
        for target, installed, expected in (("panels", inscriber, panels), ("inscriber", panels, inscriber),
                                            ("inscriber", zoom, inscriber), ("zoom", inscriber, zoom)):
            with self.subTest(target=target):
                self.write_record(installed)
                result = status(self.home, self.launcher, target)
                self.assertEqual((result["stage"], result["version"], result["ready"]), ("edition", expected, False))
                self.assertIn(expected.removeprefix("0.1.0-experimental."), result["action"])
        self.mock.assert_not_called()
        self.check.assert_not_called()

    def test_status_uses_the_requested_release_for_each_check(self):
        for target, label, short_version in (("inscriber", "Inscriber", "119.8.23"),
                                             ("zoom", "Zoom", "119.8.24"), ("jade", "Jade", "119.8.25")):
            with self.subTest(target=target):
                self.record.unlink()
                result = status(self.home, self.launcher, target)
                self.assertEqual(result["stage"], "import")
                self.assertIn(f"private {label} test catalog", result["action"])
                self.assertIn(short_version, result["action"])
                self.assertNotIn("119.8.22", result["action"])
                self.write_record(result["version"])
                ready = status(self.home, self.launcher, target)
                self.assertTrue(ready["ready"])
                self.mock.assert_called_once_with(self.home, target)
                status.__globals__["verify_inputs"].assert_called_once_with(self.home, target)
                self.check.assert_called_once_with(self.home, self.launcher, None, target)
                self.mock.reset_mock()
                status.__globals__["verify_inputs"].reset_mock()
                self.check.reset_mock()

    def test_exact_jei_build_digests_cannot_be_exchanged(self):
        trial = STATUS["TRIAL"]["TRIAL"]
        tab = STATUS["TAB"]
        previous = tab["native_sources"]("apiary") | trial["changed_native_sources"]
        sources = {"panels": previous, "inscriber": tab["native_sources"]("inscriber"),
                   "zoom": tab["native_sources"]("zoom")}
        self.assertEqual(sources["zoom"], sources["inscriber"])
        self.assertEqual(previous.keys(), sources["inscriber"].keys())
        self.assertEqual({k for k, v in previous.items() if v != sources["inscriber"][k]}, {"jei_hzn"})
        tag = "native-a397cae-123456789abc"
        folder = self.launcher / "versions" / tag
        folder.mkdir(parents=True)
        base = folder.parent / STATUS["NIGHTLY"]
        base.mkdir()
        (base / ".installed").touch()
        (folder / ".installed").touch()
        (folder / "horizon-client.exe").write_bytes(b"client")
        for same, other in (("panels", "inscriber"), ("inscriber", "panels"), ("zoom", "panels")):
            with self.subTest(receipt=same):
                pins, meta = STATUS["UPGRADE"]["target_lock"](same)
                receipt = dict(external_source=False, target="client", base=meta["base"], horizon=meta["sdk"],
                               horizon_mixins=meta["mixins"], profile="optimized", route="prebuilt",
                               left_out=[], libraries=[], mods=[dict(id=k, version=pins[k]["version"], sha256=v)
                                                             for k, v in sources[same].items()])
                (folder / "native-mods.json").write_text(json.dumps(receipt), encoding="utf-8")
                with patch.dict(STATUS["REGISTERED"], check_build=Mock()) as registered:
                    self.assertEqual(STATUS["verify_build"](self.home, self.launcher, tag, same)["projects"], 33)
                    with self.assertRaisesRegex(ValueError, "Incomplete or changed native build"):
                        STATUS["verify_build"](self.home, self.launcher, tag, other)
                    registered["check_build"].assert_called_once()
                    if same == "zoom":
                        self.assertEqual(STATUS["verify_build"](self.home, self.launcher, tag, "inscriber")["projects"], 33)
