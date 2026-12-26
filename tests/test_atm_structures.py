"""Exercise opt-in ATM structure preflight and both fresh-profile entry points."""
from contextlib import redirect_stderr
import hashlib
import io
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CLIENT = runpy.run_path(str(ROOT / "tools/install.py"))
SERVER = runpy.run_path(str(ROOT / "tools/stage-server.py"))
WORLD = runpy.run_path(str(ROOT / "tools/outlands-world.py"))


class ATMStructureTests(unittest.TestCase):
    def test_flags_require_both_outlands_and_world_packs(self):
        for module in (CLIENT, SERVER):
            for switches in ([], ["--outlands"], ["--world-packs"]):
                with self.subTest(module=module["__file__"], switches=switches):
                    with redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
                        module["parse_args"](["destination", *switches, "--atm-structures", "user.jar"])
                    self.assertIn("requires --outlands --world-packs", error.getvalue())

    def test_bad_user_jar_stops_before_fetch_or_launcher_or_server_stage(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wrong = root / "wrong.jar"
            wrong.write_bytes(b"wrong archive")
            real_worker = WORLD["preflight_structures"]
            world_loader = Mock(side_effect=lambda path: runpy.run_path(path))
            with patch.dict(real_worker.__globals__, {"runpy": SimpleNamespace(run_path=world_loader)}):
                with self.assertRaisesRegex(ValueError, "pinned hash"):
                    real_worker(wrong)
            self.assertEqual([Path(args.args[0]).name for args in world_loader.call_args_list],
                             ["build-nether-trials-local.py"])
            for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
                destination = root / "never-created"
                args = module["parse_args"]([str(destination), "--outlands", "--world-packs",
                                             "--atm-structures", str(wrong)])
                loader = Mock(return_value={"preflight_structures": real_worker})
                cli = Mock()
                context = {"runpy": SimpleNamespace(run_path=loader)}
                if module is CLIENT:
                    context["instance_cli"] = cli
                with patch.dict(module[entry].__globals__, context):
                    with self.assertRaisesRegex(ValueError, "pinned hash"):
                        module[entry](args)
                self.assertEqual([Path(call.args[0]).name for call in loader.call_args_list], ["outlands-world.py"])
                cli.assert_not_called()
                self.assertFalse(destination.exists())

    def test_preflight_converts_user_archive_before_fetching_and_passes_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            jar = Path(temporary) / "user.jar"
            jar.write_bytes(b"JAR")
            worker = Mock()
            worker.nether.return_value = b"nether"
            worker.read.return_value = b"warship jar"
            worker.warship.return_value = b"warship"
            loader = Mock(side_effect=[{"SOURCE": {"size": 3}, "convert": worker.nether},
                                       {"read_source": worker.read, "convert": worker.warship}])
            with patch.dict(WORLD["preflight_structures"].__globals__, {"runpy": SimpleNamespace(run_path=loader)}):
                self.assertEqual(WORLD["preflight_structures"](jar), (b"warship", b"nether"))
            self.assertEqual([(c[0], c[1]) for c in worker.mock_calls],
                             [("nether", (b"JAR",)), ("read", (None,)), ("warship", (b"warship jar",))])

    def test_client_and_server_forward_preflight_only_when_selected(self):
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            for enabled in (False, True):
                with self.subTest(entry=entry, enabled=enabled), tempfile.TemporaryDirectory() as temporary:
                    self.check_forwarding(Path(temporary), module, entry, enabled)

    def check_forwarding(self, root, module, entry, enabled):
        cache = root / "cache"
        cache.mkdir()
        archive = cache / "example.hmod"
        archive.write_bytes(b"pin")
        digest = lambda data: hashlib.sha256(data).hexdigest()
        hash_value = digest(archive.read_bytes())
        pins = {"example": {"sha256": hash_value, "url": "https://example.org/example.hmod"}}
        output = root / "instance"
        dist = root / "dist"
        dist.mkdir()
        with ZipFile(dist / "horizon-infinity-0.1.0-experimental.4.hpack", "w") as pack:
            pack.writestr("horizon-modpack.toml", f'[[mods]]\nid="example"\nsha256="{hash_value}"\n')
        records = {
            "pack/pack.lock.json": pins, "database/dependencies.json": {"example": {"side": "both"}},
            "pack/expansion.lock.json": {"mods": {}}, "pack/frontier.json": {"packages": {}},
            "pack/outlands.json": {"packages": {}}, "configs/settings.json": {},
        }
        build = Mock(return_value=pins)
        prepare = Mock()
        payloads = (b"warship", b"nether")
        verify = Mock(return_value=payloads)
        workers = {
            "outlands-world.py": {"preflight_structures": verify, "prepare": prepare},
            "build-pack.py": {"read": records.__getitem__, "digest": digest},
            "build-frontier.py": {"build": build},
            "generate-configs.py": {name: Mock() for name in ("apply", "seed_outlands", "seed_expansion")},
        }
        old = {"id": "old", "selected": True, "name": "Existing", "home": str(root / "old")}
        new = {"id": "new", "selected": False, "name": "Horizon Infinity Experimental 4", "home": str(output)}
        cli = Mock(side_effect=[[old], None, [old, new], None, [old, new]])
        env = {"INFINITY_CACHE": str(cache)}
        globals_patch = {"runpy": SimpleNamespace(run_path=lambda path: workers[Path(path).name])}
        command = ["launcher" if module is CLIENT else str(output), "--outlands", "--world-packs"]
        if enabled:
            command.extend(["--atm-structures", str(root / "user.jar")])
        if module is CLIENT:
            globals_patch.update(root=root, instance_cli=cli)
        with patch.dict(module[entry].__globals__, globals_patch), patch.dict("os.environ", env):
            module[entry](module["parse_args"](command))
        options = {"server": True} if module is SERVER else {}
        if enabled:
            verify.assert_called_once_with(root / "user.jar")
            options["atm_structures"] = payloads
        else:
            verify.assert_not_called()
        prepare.assert_called_once_with(output, cache, **options)
        build.assert_called_once_with(outlands=True)

    def test_outlands_worker_adds_only_two_zips_to_six_pack_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            (profile / "horizon-mods").mkdir()
            (profile / "horizon-mods.txt").write_bytes(b"")
            globals_ = WORLD["prepare"].__globals__

            def base(stage, _cache, **_options):
                packs = stage / "datapacks"
                packs.mkdir(parents=True)
                for name in ("explorify", "nullscape", "structory", "structory-towers", "towns-and-towers"):
                    (packs / f"{name}.zip").touch()

            def stage_warship(world, payload, *, apply):
                self.assertTrue(apply)
                (world / "datapacks/illager-warship-local.zip").write_bytes(payload)

            def write_nether(output, payload):
                output.write_bytes(payload)

            reg = {"MOD_ID": "test", "prepare_reviewed": Mock(return_value=(b"registry", {
                "mod_id": "test", "definitions": [],
            }))}
            features = {"prepare": Mock(return_value={"metadata": {}}),
                        "HELPERS": {"write": lambda dest, _: dest.touch()}}
            modules = {"stage-warship.py": {"stage": stage_warship},
                       "build-nether-trials-local.py": {"FILENAME": "nether-trials-local.zip", "write": write_nether}}
            with patch.dict(globals_, {
                "STAGE": {"stage": base}, "REGISTRATIONS": reg, "FEATURES": features,
                "runpy": SimpleNamespace(run_path=lambda path: modules[Path(path).name]),
            }):
                WORLD["prepare"](profile, profile, server=True, atm_structures=(b"warship", b"nether"))
            packs = profile / WORLD["WORLD"] / "datapacks"
            self.assertEqual({p.name for p in packs.iterdir()}, {
                "explorify.zip", "nullscape.zip", "structory.zip", "structory-towers.zip", "towns-and-towers.zip",
                "infinity_features.zip", "illager-warship-local.zip", "nether-trials-local.zip",
            })
            self.assertEqual((packs / "nether-trials-local.zip").read_bytes(), b"nether")


if __name__ == "__main__":
    unittest.main()
