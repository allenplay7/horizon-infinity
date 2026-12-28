"""Exercise Outlands world preflight and both fresh-profile entry points."""
from contextlib import nullcontext, redirect_stderr
import hashlib
import io
import json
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
    def test_world_flags_require_outlands_and_bare_conflicts(self):
        bad_options = (
            ("--bare",),
            ("--world-packs",),
            ("--small-structures",),
            ("--outlands", "--bare", "--small-structures"),
            ("--outlands", "--world-packs", "--small-structures"),
            ("--atm-structures", "user.jar"),
            ("--outlands", "--bare", "--world-packs"),
            ("--outlands", "--bare", "--atm-structures", "user.jar"),
        )
        for module in (CLIENT, SERVER):
            for switches in bad_options:
                with self.subTest(module=module["__file__"], switches=switches):
                    with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        module["parse_args"](["destination", *switches])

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
                loader = Mock(return_value={"preflight": WORLD["preflight"]})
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

    def test_local_warship_input_and_failure_hint(self):
        with tempfile.TemporaryDirectory() as temporary:
            jar = Path(temporary) / "local.jar"
            jar.write_bytes(b"JAR")
            nether = {"SOURCE": {"size": 3}, "convert": Mock(return_value=b"nether")}
            warship = {"read_source": Mock(side_effect=OSError("missing")), "convert": Mock()}
            loader = Mock(side_effect=[nether, warship])
            with patch.dict(WORLD["preflight_structures"].__globals__, {"runpy": SimpleNamespace(run_path=loader)}):
                with self.assertRaisesRegex(ValueError, "Illager Warship.*--warship-jar"):
                    WORLD["preflight_structures"](jar, warship_jar=jar)
            warship["read_source"].assert_called_once_with(jar)
            warship["convert"].assert_not_called()

    def test_publisher_download_checks_endpoint_and_bounds_read(self):
        source = WORLD["read_nether_source"]
        endpoint = Mock()
        endpoint.geturl.return_value = "https://mediafilez.forgecdn.net/files/exact.jar"
        endpoint.read.return_value = b"JAR"
        download = Mock(return_value=nullcontext(endpoint))
        with patch.dict(source.__globals__, {"urlopen": download}):
            self.assertEqual(source(None, 3), b"JAR")
            download.assert_called_once_with(WORLD["NETHER_TRIALS_URL"], timeout=30)
            endpoint.read.assert_called_once_with(4)
            endpoint.geturl.return_value = "https://untrusted.example/exact.jar"
            with self.assertRaisesRegex(ValueError, "Unexpected Nether Trials download redirect"):
                source(None, 3)

    def test_default_failure_precedes_launcher_and_creation(self):
        cases = (("fetch", OSError("offline")), ("world", ValueError("World pack hash mismatch")))
        worker = WORLD["preflight"]
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            for mode, failure in cases:
                with self.subTest(entry=entry, mode=mode), tempfile.TemporaryDirectory() as temporary:
                    destination = Path(temporary) / "never-created"
                    args = module["parse_args"]([str(destination), "--outlands"])
                    loader = Mock(return_value={"preflight": worker})
                    cli = Mock()
                    download = Mock(side_effect=failure) if mode == "fetch" else Mock(return_value=(b"warship", b"nether"))
                    stage = Mock(side_effect=failure)
                    context = {"runpy": SimpleNamespace(run_path=loader), "instance_cli": cli}
                    with patch.dict(worker.__globals__, {"preflight_structures": download, "STAGE": {"stage": stage}}):
                        with patch.dict(module[entry].__globals__, context):
                            with self.assertRaisesRegex(ValueError, str(failure)):
                                module[entry](args)
                    download.assert_called_once_with(None)
                    if mode == "fetch":
                        stage.assert_not_called()
                    else:
                        self.assertEqual(stage.call_args.kwargs, {"apply": False, "verbose": False})
                    self.assertEqual([Path(call.args[0]).name for call in loader.call_args_list], ["outlands-world.py"])
                    cli.assert_not_called()
                    self.assertFalse(destination.exists())

    def test_full_outlands_defaults_and_opt_outs_reach_both_installers(self):
        scenarios = (
            ("default", (), True, True),
            ("bare", ("--bare",), False, False),
            ("six", ("--world-packs",), False, False),
            ("manual", ("--atm-structures", "user.jar"), True, True),
            ("manual-legacy", ("--world-packs", "--atm-structures", "user.jar"), True, True),
            ("no-small", ("--no-small-structures",), False, True),
            ("manual-no-small", ("--atm-structures", "user.jar", "--no-small-structures"), False, True),
            ("positive-small", ("--small-structures",), True, True),
            ("no-compression", ("--no-compression",), True, True),
            ("stock-jei", ("--stock-jei",), True, True),
            ("stock-storage", ("--stock-storage",), True, True),
            ("both-stock", ("--stock-jei", "--stock-storage"), True, True),
            ("stock-map", ("--stock-map",), True, True),
            ("stock-waila", ("--stock-waila",), True, True),
            ("no-expedition", ("--no-expedition",), True, True),
        )
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            for mode, switches, small, extras in scenarios:
                with self.subTest(entry=entry, mode=mode), tempfile.TemporaryDirectory() as temporary:
                    self.check_forwarding(Path(temporary), module, entry, switches, small, extras and module is CLIENT)

    def test_client_extras_opt_out_is_independent(self):
        scenarios = (
            (("--no-client-extras",), True, False),
            (("--no-small-structures", "--no-client-extras"), False, False),
            (("--small-structures", "--client-extras"), True, True),
            (("--no-small-structures", "--client-extras"), False, True),
            (("--world-packs", "--atm-structures", "user.jar", "--no-client-extras"), True, False),
        )
        for switches, small, extras in scenarios:
            with self.subTest(switches=switches), tempfile.TemporaryDirectory() as temporary:
                self.check_forwarding(Path(temporary), CLIENT, "install", switches, small, extras)

    def test_optional_flags_require_full_outlands_and_extras_are_client_only(self):
        for module in (CLIENT, SERVER):
            options = ["--small-structures", "--no-small-structures", "--compression", "--no-compression",
                       "--stock-jei", "--stock-storage", "--stock-map", "--stock-waila", "--no-expedition"]
            if module is CLIENT:
                options.extend(("--client-extras", "--no-client-extras"))
            for mode in ((), ("--expanded",), ("--frontier",), ("--outlands", "--bare"),
                         ("--outlands", "--world-packs")):
                with self.subTest(module=module["__file__"], mode=mode):
                    args = module["parse_args"](["destination", *mode])
                    self.assertFalse(args.small_structures)
                    self.assertFalse(args.compression)
                    self.assertFalse(args.expedition)
                    if module is CLIENT:
                        self.assertFalse(args.client_extras)
                    for flag in options:
                        with self.subTest(flag=flag), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                            module["parse_args"](["destination", *mode, flag])
        for option in ("--client-extras", "--no-client-extras"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                SERVER["parse_args"](["destination", "--outlands", option])

    def test_extras_pin_failure_prevents_launcher_access(self):
        world = Mock(return_value=(b"warship", b"nether"))
        pins = {"fps_overlay": {}}
        verify = Mock(side_effect=ValueError("client extra pin mismatch"))
        cli = Mock()
        modules = {
            "outlands-world.py": {"preflight": world},
            "outlands-compression.py": {"preflight": Mock()},
            "stage-client-extras.py": {"read_lock": lambda: pins, "verify_additions": verify},
        }
        with patch.dict(CLIENT["install"].__globals__, {
            "runpy": SimpleNamespace(run_path=lambda path: modules[Path(path).name]),
            "instance_cli": cli,
        }):
            with self.assertRaisesRegex(ValueError, "client extra pin mismatch"):
                CLIENT["install"](CLIENT["parse_args"](["launcher", "--outlands"]))
        cli.assert_not_called()

    def test_existing_outlands_instance_keeps_same_name_and_never_creates(self):
        instance = {
            "name": "Horizon Infinity Experimental 4", "selected": True,
            "id": "old", "home": "existing-profile",
        }
        cli = Mock(return_value=[instance])
        worker = Mock()
        modules = {
            "outlands-world.py": {"preflight": worker},
            "outlands-compression.py": {"preflight": Mock()},
            "stage-client-extras.py": {"read_lock": Mock(return_value={}), "verify_additions": Mock()},
        }
        with patch.dict(CLIENT["install"].__globals__, {
            "runpy": SimpleNamespace(run_path=lambda path: modules[Path(path).name]),
            "instance_cli": cli,
        }):
            with self.assertRaisesRegex(ValueError, "Instance already exists"):
                CLIENT["install"](CLIENT["parse_args"](["launcher", "--outlands"]))
        cli.assert_called_once_with("launcher", "list")

    def test_bad_compression_pin_stops_before_launcher_and_server_creation(self):
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as temporary:
                destination = Path(temporary) / "never-created"
                worker = Mock(side_effect=ValueError("compression pin mismatch"))
                cli = Mock()
                workers = {
                    "outlands-world.py": {"preflight": Mock()},
                    "outlands-compression.py": {"preflight": worker},
                }
                loader = Mock(side_effect=lambda path: workers[Path(path).name])
                with patch.dict(module[entry].__globals__, {
                    "runpy": SimpleNamespace(run_path=loader), "instance_cli": cli,
                }):
                    args = module["parse_args"]([str(destination), "--outlands", "--no-small-structures"])
                    with self.assertRaisesRegex(ValueError, "compression pin mismatch"):
                        module[entry](args)
                worker.assert_called_once()
                cli.assert_not_called()
                self.assertFalse(destination.exists())

    def test_storage_verification_failure_prevents_instance_creation(self):
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as temporary:
                self.check_forwarding(Path(temporary), module, entry, ("--stock-jei",), True, module is CLIENT,
                                      storage_error=ValueError("storage patch pin mismatch"))

    def test_terminal_patch_is_opt_in_for_both_sides_of_full_outlands(self):
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as temporary:
                self.check_forwarding(Path(temporary), module, entry, ("--ae2-terminal",), True, module is CLIENT)
                for flags in ([], ["--outlands", "--bare"], ["--outlands", "--world-packs"]):
                    with self.assertRaises(SystemExit):
                        module["parse_args"](["profile", "--ae2-terminal", *flags])
        with self.assertRaises(SystemExit):
            CLIENT["parse_args"](["--workshop", "--trust-native-code", "--ae2-terminal"])

    def check_forwarding(self, root, module, entry, switches, small_structures, client_extras, *, storage_error=None):
        cache = root / "cache"
        cache.mkdir()
        archive = cache / "jei_horizon-0.5.0.hmod"
        archive.write_bytes(b"stock viewer fixture")
        paged = cache / "jei_horizon-0.5.0+infinity.5.hmod"
        paged.write_bytes(b"paged viewer fixture")
        digest = lambda data: hashlib.sha256(data).hexdigest()
        hash_value = digest(archive.read_bytes())
        pins = {"jei_horizon": {"sha256": hash_value, "url": f"https://example.org/{archive.name}"}}
        storage = cache / "refined_storage_horizon-2.1.9.hmod"
        storage.write_bytes(b"stock storage fixture")
        powered = cache / "refined_storage_horizon-2.1.9+infinity.1.hmod"
        powered.write_bytes(b"patched storage fixture")
        storage_id = "refined_storage_horizon"
        pins[storage_id] = {"sha256": digest(storage.read_bytes()), "url": f"https://example.org/{storage.name}"}
        stock_map = cache / "chunkmap-0.3.0.hmod"
        stock_map.write_bytes(b"stock map fixture")
        patched_map = cache / "chunkmap-0.3.0+infinity.1.hmod"
        patched_map.write_bytes(b"patched map fixture")
        pins["chunkmap"] = {"sha256": digest(stock_map.read_bytes()), "url": f"https://example.org/{stock_map.name}"}
        stock_waila = cache / "gearbox_waila-0.1.2.hmod"
        stock_waila.write_bytes(b"stock WAILA fixture")
        patched_waila = cache / "gearbox_waila-0.1.2+infinity.1.hmod"
        patched_waila.write_bytes(b"patched WAILA fixture")
        pins["gearbox_waila"] = {"sha256": digest(stock_waila.read_bytes()), "url": f"https://example.org/{stock_waila.name}"}
        viewer_verify = Mock(return_value=(paged, digest(paged.read_bytes())))
        storage_verify = Mock(return_value=(powered, digest(powered.read_bytes())), side_effect=storage_error)
        map_verify = Mock(return_value=(patched_map, digest(patched_map.read_bytes())))
        waila_verify = Mock(return_value=(patched_waila, digest(patched_waila.read_bytes())))
        verifiers = {"jei-batches.py": viewer_verify, "miner-power.py": storage_verify, "map-scan.py": map_verify,
                     "waila-replies.py": waila_verify}
        stock_ae2 = cache / "ae2_horizon-test.hmod"
        stock_ae2.write_bytes(b"stock AE2")
        new_ae2 = cache / "patched" / stock_ae2.name
        new_ae2.parent.mkdir()
        new_ae2.write_bytes(b"patched AE2")
        pins["ae2_horizon"] = {"sha256": digest(stock_ae2.read_bytes()), "url": f"https://example.org/{stock_ae2.name}"}
        ae2_resolve = Mock(return_value=(new_ae2, digest(new_ae2.read_bytes())))
        patch_loader = Mock(side_effect=lambda path: {"resolve": ae2_resolve} if Path(path).name == "outlands-ae2.py"
                            else {"verify": verifiers[Path(path).name]})
        output = root / "instance"
        dist = root / "dist"
        dist.mkdir()
        with ZipFile(dist / "horizon-infinity-0.1.0-experimental.4.hpack", "w") as pack:
            manifest = "".join(f'[[mods]]\nid="{mod}"\nsha256="{pin["sha256"]}"\n' for mod, pin in pins.items())
            pack.writestr("horizon-modpack.toml", manifest)
        records = {
            "pack/pack.lock.json": pins, "database/dependencies.json": {key: {"side": "both"} for key in pins},
            "pack/expansion.lock.json": {"mods": {}}, "pack/frontier.json": {"packages": {}},
            "pack/outlands.json": {"packages": {}}, "configs/settings.json": {},
        }
        build = Mock(return_value=pins)
        prepare = Mock()
        payloads = (b"warship", b"nether")
        bare = "--bare" in switches
        jar = Path("user.jar") if "--atm-structures" in switches else None
        full = "--world-packs" not in switches or jar is not None
        verify = Mock(return_value=payloads if full else None)
        extras_pins = {"fps_overlay": {}, "smooth_swapping": {}, "particlerain": {}}
        extras_verify = Mock()
        extras_stage = Mock(return_value=list(extras_pins))
        compression_payload = object()
        compression_preflight = Mock(return_value=compression_payload)
        compression_stage = Mock()
        ordering = Mock()
        ordering.attach_mock(prepare, "prepare_world")
        ordering.attach_mock(compression_preflight, "preflight_compression")
        ordering.attach_mock(compression_stage, "stage_compression")
        workers = {
            "stage-client-extras.py": {"read_lock": lambda: extras_pins, "verify_additions": extras_verify,
                                       "stage": extras_stage},
            "outlands-world.py": {"preflight": verify, "prepare": prepare},
            "outlands-compression.py": {"preflight": compression_preflight, "stage": compression_stage},
            "build-pack.py": {"read": records.__getitem__, "digest": digest},
            "build-frontier.py": {"build": build},
            "generate-configs.py": {name: Mock() for name in ("apply", "seed_outlands", "seed_expansion")},
        }
        old = {"id": "old", "selected": True, "name": "Existing", "home": str(root / "old")}
        new = {"id": "new", "selected": False, "name": "Horizon Infinity Experimental 4", "home": str(output)}
        cli = Mock(side_effect=[[old], None, [old, new], None, [old, new]])
        env = {"INFINITY_CACHE": str(cache)}
        globals_patch = {"runpy": SimpleNamespace(run_path=lambda path: workers[Path(path).name])}
        command = ["launcher" if module is CLIENT else str(output), "--outlands", *switches]
        if module is CLIENT:
            globals_patch.update(root=root, instance_cli=cli)
        with patch.dict(module[entry].__globals__, globals_patch), patch.dict("os.environ", env), patch.dict(
            module["OPTIONS"]["stage_patches"].__globals__, {"runpy": SimpleNamespace(run_path=patch_loader)},
        ):
            if storage_error is not None:
                with self.assertRaisesRegex(ValueError, "storage patch pin mismatch"):
                    module[entry](module["parse_args"](command))
                storage_verify.assert_called_once_with(cache, pins[storage_id])
                viewer_verify.assert_not_called()
                if module is CLIENT:
                    cli.assert_called_once_with("launcher", "list")
                self.assertFalse(output.exists())
                return
            module[entry](module["parse_args"](command))
        if full and not bare and "--no-compression" not in switches:
            compression_preflight.assert_called_once_with(cache)
            lane = {"server": True} if module is SERVER else {}
            compression_stage.assert_called_once_with(output, compression_payload, **lane)
            self.assertEqual([call[0] for call in ordering.mock_calls],
                             ["preflight_compression", "prepare_world", "stage_compression"])
        else:
            compression_preflight.assert_not_called()
            compression_stage.assert_not_called()
        expedition = output / "horizon-mods/infinity_expedition-0.1.0.hmod"
        flags = (output / "horizon-mods.txt").read_text(encoding="utf-8").splitlines()
        used_patches = []
        if "--ae2-terminal" in switches:
            ae2_resolve.assert_called_once_with(cache, pins["ae2_horizon"])
            used_patches.append("outlands-ae2.py")
            expected_ae2 = new_ae2
        else:
            ae2_resolve.assert_not_called()
            expected_ae2 = stock_ae2
        self.assertEqual((output / "horizon-mods" / stock_ae2.name).read_bytes(), expected_ae2.read_bytes())
        self.assertEqual(stock_ae2.read_bytes(), b"stock AE2")
        self.assertEqual(flags.count("mod.ae2_horizon:true"), 1)
        for opt_out, key, script, verifier, original, patched in (
            ("--stock-jei", "jei_horizon", "jei-batches.py", viewer_verify, archive, paged),
            ("--stock-storage", storage_id, "miner-power.py", storage_verify, storage, powered),
            ("--stock-map", "chunkmap", "map-scan.py", map_verify, stock_map, patched_map),
            ("--stock-waila", "gearbox_waila", "waila-replies.py", waila_verify, stock_waila, patched_waila),
        ):
            if full and not bare and opt_out not in switches:
                verifier.assert_called_once_with(cache, pins[key])
                used_patches.append(script)
                selected, excluded = patched, original
            else:
                verifier.assert_not_called()
                selected, excluded = original, patched
            self.assertEqual((output / "horizon-mods" / selected.name).read_bytes(), selected.read_bytes())
            self.assertFalse((output / "horizon-mods" / excluded.name).exists())
            self.assertEqual(flags.count(f"mod.{key}:true"), 1)
        self.assertEqual([Path(event.args[0]).name for event in patch_loader.call_args_list], used_patches)
        use_quests = full and not bare and "--no-expedition" not in switches
        if use_quests:
            self.assertEqual(hashlib.sha256(expedition.read_bytes()).hexdigest(), module["OPTIONS"]["EXPEDITION_SHA256"])
            self.assertEqual(flags.count("mod.infinity_expedition:true"), 1)
        else:
            self.assertFalse(expedition.exists())
            self.assertNotIn("mod.infinity_expedition:true", flags)
        for key, pin in module["OPTIONS"]["core_pins"](ROOT).items():
            package = output / "horizon-mods" / pin["file"]
            if use_quests:
                harvest = module["OPTIONS"]["HARVEST"]
                expected = harvest["SHA256"] if key == harvest["KEY"] else pin["sha256"]
                self.assertEqual(hashlib.sha256(package.read_bytes()).hexdigest(), expected)
                self.assertEqual(flags.count(f"mod.{key}:true"), 1)
            else:
                self.assertFalse(package.exists())
                self.assertNotIn(f"mod.{key}:true", flags)
        options = {"server": True} if module is SERVER else {}
        if bare:
            verify.assert_not_called()
            prepare.assert_not_called()
        else:
            small = {"small_structures": True} if small_structures else {}
            verify.assert_called_once_with(cache, jar=jar, include_structures=full, **small)
            if full:
                options["atm_structures"] = payloads
            prepare.assert_called_once_with(output, cache, **options, **small)
        if client_extras:
            extras_verify.assert_called_once_with(cache, extras_pins)
            extras_stage.assert_called_once_with(output, cache=cache)
        else:
            extras_verify.assert_not_called()
            extras_stage.assert_not_called()
        build.assert_called_once_with(outlands=True)

    def test_expedition_pin_failure_precedes_client_and_server_staging(self):
        for module, entry in ((CLIENT, "install"), (SERVER, "stage")):
            with tempfile.TemporaryDirectory() as temporary:
                home = Path(temporary)
                local_pin = home / "progression/build/infinity_expedition-0.1.0.hmod"
                local_pin.parent.mkdir(parents=True)
                local_pin.write_bytes(b"wrong")
                real_read = module["OPTIONS"]["read_outlands_quests"]
                readonly = Mock(side_effect=lambda _: real_read(home))
                launcher = Mock()
                loader = Mock()
                destination = home / "not-created"
                with patch.dict(module["OPTIONS"], {"read_outlands_quests": readonly}), patch.dict(
                    module[entry].__globals__, {"runpy": SimpleNamespace(run_path=loader), "instance_cli": launcher},
                ):
                    with self.assertRaisesRegex(ValueError, "Expedition archive differs"):
                        module[entry](module["parse_args"]([str(destination), "--outlands"]))
                loader.assert_not_called()
                launcher.assert_not_called()
                self.assertFalse(destination.exists())

    def test_small_structures_refuses_six_zip_world_or_old_world(self):
        with tempfile.TemporaryDirectory() as temporary:
            profile = Path(temporary)
            with self.assertRaisesRegex(ValueError, "full eight-ZIP"):
                WORLD["prepare"](profile, profile, small_structures=True)
            world = profile / WORLD["WORLD"]
            world.mkdir()
            (world / "level.dat").write_bytes(b"save")
            with self.assertRaisesRegex(ValueError, "freshly staged"):
                WORLD["prepare"](profile, profile, server=True, atm_structures=(b"a", b"b"),
                                 small_structures=True)
            self.assertEqual((world / "level.dat").read_bytes(), b"save")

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
            def stage_small(profile_arg, staged, native_source, names, **options):
                self.assertEqual(profile_arg, profile)
                self.assertIsNone(native_source)
                self.assertEqual(names, ["small-structures"])
                self.assertEqual(options, {"apply": True, "cache": profile, "stock_outlands": True})
                folder = staged / "datapacks"
                self.assertEqual(len(list(folder.glob("*.zip"))), 8)
                (folder / "supplement-small-structures.zip").touch()

            modules = {"stage-supplements.py": {"stage": stage_small}, "stage-warship.py": {"stage": stage_warship},
                       "build-nether-trials-local.py": {"FILENAME": "nether-trials-local.zip", "write": write_nether}}
            verified_sources = {"ae2_horizon": profile / "ae2.hmod", "infinity_nexus_miner": profile / "miner.hmod"}
            drops = Mock()
            feature_pin = Mock()
            with patch.dict(globals_, {
                "STAGE": {"stage": base}, "REGISTRATIONS": reg, "FEATURES": features,
                "patch_certus": Mock(return_value=verified_sources),
                "patch_block_drops": drops, "verify_feature": feature_pin,
                "runpy": SimpleNamespace(run_path=lambda path: modules[Path(path).name]),
            }):
                WORLD["feature_entries"](profile / "horizon-mods", False)
                drops.assert_not_called()
                WORLD["prepare"](profile, profile, server=True, atm_structures=(b"warship", b"nether"),
                                 small_structures=True)
                drops.assert_called_once_with({"metadata": {}}, profile / "horizon-mods", verified_sources)
                self.assertEqual(feature_pin.call_args.args[0].name, "infinity_features.zip")
            packs = profile / WORLD["WORLD"] / "datapacks"
            self.assertEqual({p.name for p in packs.iterdir()}, {
                "explorify.zip", "nullscape.zip", "structory.zip", "structory-towers.zip", "towns-and-towers.zip",
                "infinity_features.zip", "illager-warship-local.zip", "nether-trials-local.zip",
                "supplement-small-structures.zip",
            })
            self.assertEqual((packs / "nether-trials-local.zip").read_bytes(), b"nether")

    def test_drop_overlay_verifies_installed_storage_and_reuses_certus_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            mods = Path(temporary)
            sources = {"ae2_horizon": mods / "ae2.hmod", "infinity_nexus_miner": mods / "miner.hmod"}
            read = lambda relative: json.loads((ROOT / relative).read_bytes())
            stock = read("pack/expansion.lock.json")["mods"]["refined_storage_horizon"]
            patched = read("pack/miner-power.json")
            repaired = {"data/example/loot_table/blocks/test.json": b'{"pools": []}'}
            for pin in (stock, patched):
                with self.subTest(file=pin["file"]):
                    archive = mods / pin["file"]
                    archive.touch()
                    verify = Mock()
                    convert = Mock(return_value=repaired)
                    with patch.dict(WORLD["patch_block_drops"].__globals__, {
                        "FEATURES": {"HELPER_CHECK": verify},
                        "runpy": SimpleNamespace(run_path=Mock(return_value={"repairs": convert})),
                    }):
                        entries = {}
                        WORLD["patch_block_drops"](entries, mods, sources)
                    verify.assert_called_once_with(archive, "refined_storage_horizon", pin)
                    convert.assert_called_once_with({**sources, "refined_storage_horizon": archive})
                    self.assertEqual(entries, {name: json.loads(data) for name, data in repaired.items()})
                    archive.unlink()


if __name__ == "__main__":
    unittest.main()
