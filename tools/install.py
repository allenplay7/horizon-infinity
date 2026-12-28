"""Install the preview in a new launcher instance, leaving the previous instance selected."""
from pathlib import Path
import hashlib,os,subprocess,json,runpy,tomllib,zipfile,shutil
import argparse
root=Path(__file__).resolve().parents[1]
tools=root/'tools'


ICONS = runpy.run_path(str(tools / "infinity-icons.py"))
OPTIONS = runpy.run_path(str(Path(__file__).with_name("outlands-options.py")))


def parse_args(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('launcher',nargs='?')
    edition=parser.add_mutually_exclusive_group()
    edition.add_argument('--outlands',action='store_true',help='Install Experimental 4 with the reviewed defaults')
    edition.add_argument('--frontier',action='store_true',help='Install the 43-mod Experimental 3 profile')
    edition.add_argument('--expanded',action='store_true',help='Install the 20-mod Experimental 2 profile')
    OPTIONS["add_options"](parser, client=True)
    parser.add_argument("--native-jei", action="store_true", help="Build the reviewed native JEI in this new Outlands instance")
    parser.add_argument("--trust-native-code", action="store_true",
                        help="Acknowledge that native code runs with your account permissions. The launcher remembers trust.")
    parser.add_argument("--max", action="store_true",
                        help="Build the 119-mod Max launcher instance with the safe quarry and ATM seed fixes")
    parser.add_argument("--check-max", action="store_true",
                        help="Check Max 119, its native build and both sets of 14 world packs")
    parser.add_argument("--workshop", action="store_true",
                        help="Install Outlands with Workshop, Harvest and Automation, including the local server")
    parser.add_argument("--atm-seeds", action="store_true",
                        help="Use ATM10's Mystical Agriculture seed drops in a fresh Workshop install")
    parser.add_argument("--safe-quarry", action="store_true",
                        help="Use the verified RFTools Builder quarry fix in a fresh Workshop install")
    parser.add_argument("--mek-upgrades", type=Path, metavar="HMOD",
                        help="Use the reviewed local Mekanism port and seed multiplier 16 on a fresh Workshop pair")
    parser.add_argument("--sdk", type=Path, help="Workshop SDK folder if stored separately")
    parser.add_argument("--warship-jar", type=Path, help="Original Illager Warship jar for a fresh Max or Workshop setup")
    parser.add_argument("--reuse-structures", type=Path, help="Folder with both converted Workshop structure ZIPs")
    parser.add_argument("--check-workshop", action="store_true", help="Check the installed Workshop pair without changes")
    args = parser.parse_args(argv)
    if args.max or args.check_max:
        if args.workshop or args.check_workshop or (args.max and args.check_max):
            parser.error("choose one install or check for either Max or Workshop")
        if args.mek_upgrades:
            parser.error("Max uses the reviewed standard Mekanism build. Omit --mek-upgrades")
        if args.max and not args.trust_native_code:
            parser.error("installing Max requires --trust-native-code after reviewing the native mods")
        args.workshop = args.max
        args.check_workshop = args.check_max
        if args.max:
            args.safe_quarry = args.atm_seeds = True
    if args.warship_jar and (not args.workshop or args.check_workshop or args.reuse_structures):
        parser.error("--warship-jar is for a fresh --max or --workshop install without --reuse-structures")
    if args.atm_seeds and (not args.workshop or args.check_workshop):
        parser.error("--atm-seeds requires a fresh --workshop installation")
    if args.mek_upgrades is not None and (not args.workshop or args.check_workshop):
        parser.error("--mek-upgrades requires a fresh --workshop installation")
    if args.safe_quarry and (not args.workshop or args.check_workshop):
        parser.error("--safe-quarry requires a fresh --workshop installation")
    if args.workshop or args.check_workshop:
        if args.workshop and args.check_workshop:
            parser.error("choose --workshop or --check-workshop")
        if args.workshop != args.trust_native_code:
            parser.error("installing Workshop requires --trust-native-code. Omit trust for --check-workshop")
        if args.check_workshop and (args.sdk or args.reuse_structures or args.atm_structures):
            parser.error("--check-workshop checks an existing installation")
        if args.reuse_structures and args.atm_structures:
            parser.error("supply either the two converted ZIPs or a Nether Trials jar")
        if any((args.expanded, args.frontier, args.bare, args.world_packs, args.native_jei,
                args.ae2_terminal, args.stock_jei, args.stock_storage, args.stock_waila, args.stock_map)) or any(
                getattr(args, key) is not None for key in
                ("small_structures", "compression", "expedition", "client_extras")):
            parser.error("Workshop uses the full tested combination. Omit individual Outlands switches")
        args.outlands = True
    elif args.sdk or args.reuse_structures:
        parser.error("--sdk and --reuse-structures require --workshop")
    args = OPTIONS["resolve"](parser, args)
    if args.workshop or args.check_workshop:
        return args
    if args.native_jei != args.trust_native_code:
        parser.error("--native-jei and --trust-native-code must be used together")
    if args.native_jei and not OPTIONS["full_outlands"](args):
        parser.error("--native-jei requires the full --outlands setup")
    return args


def instance_cli(launcher,*args):
    return json.loads(subprocess.check_output([launcher,'instance',*args,'--json']))


NATIVE_ERRORS = (OSError, ValueError, KeyError, StopIteration, zipfile.BadZipFile, subprocess.CalledProcessError)


def install_native_viewer(launcher, ident):
    viewer = runpy.run_path(str(tools / "outlands-viewer.py"))
    worker = viewer["INSTALL"]
    adapter = worker["Launcher"](Path(launcher))
    versions = worker["launcher_data_folder"]() / "versions"
    try:
        build = viewer["change"](adapter, versions, ident, None, True, True)
        if build is None:
            raise ValueError("The native viewer returned no verified build")
        return build
    except NATIVE_ERRORS as error:
        try:
            row = viewer["instance"](adapter, ident)
            if row["version"] != viewer["STOCK"]:
                raise ValueError("Instance is not on the pinned stock nightly")
            viewer["validate"]([Path(row["home"])], False)
        except NATIVE_ERRORS as rollback_error:
            raise ValueError(
                f"Native JEI installation failed ({error}). Could not verify WASM recovery "
                f"for the new instance ({rollback_error}). Check it before playing."
            ) from error
        raise ValueError(
            f"Native JEI installation failed ({error}). The new Outlands instance retains its verified WASM viewer."
        ) from error


def client_tool_wear(args, cache, pins):
    key = OPTIONS["TOOL_WEAR"]
    if not OPTIONS["full_outlands"](args) or key not in pins:
        return None
    pin = OPTIONS["tool_wear_pin"](root, pins[key])
    worker = runpy.run_path(str(tools / "tool-wear.py"))
    original = (cache / pin["source"]["file"]).read_bytes()
    payload = worker["payload"](original)
    if hashlib.sha256(payload).hexdigest() != pin["sha256"]:
        raise ValueError("Durability Viewer patch differs from its reviewed pin")
    return payload, pin["sha256"]


def install(args):
    if getattr(args, "workshop", False) or getattr(args, "check_workshop", False):
        return runpy.run_path(str(tools / "install-workshop.py"))["main"](args)
    quests = OPTIONS["read_outlands_quests"](Path(__file__).resolve().parents[1]) if args.expedition else ()
    icons = ICONS if args.outlands and quests else None
    icons_payload = icons["load"]() if icons else None
    cache = Path(os.getenv("INFINITY_CACHE", root / ".cache"))
    world_worker = None
    structures = None
    if args.outlands and not args.bare:
        world_worker = runpy.run_path(str(tools / "outlands-world.py"))
        structures = world_worker["preflight"](
            cache, jar=args.atm_structures, include_structures=not args.world_packs or args.atm_structures is not None,
            **({"small_structures": True} if args.small_structures else {}),
        )
    compression = None
    if args.compression:
        compression = runpy.run_path(str(tools / "outlands-compression.py"))
        compression_payload = compression["preflight"](cache)
    extras = None
    if args.client_extras:
        extras = runpy.run_path(str(tools / "stage-client-extras.py"))
        extras["verify_additions"](cache, extras["read_lock"]())
    launcher=args.launcher or str(Path(os.environ['LOCALAPPDATA'])/'Programs/Horizon Launcher/horizon-launcher.exe')

    def cli(*command):
        return instance_cli(launcher, *command)

    before=cli('list')
    edition_number=4 if args.outlands else 3 if args.frontier else 2 if args.expanded else 1
    name=f'Horizon Infinity Experimental {edition_number}'
    if any(i['name']==name for i in before):raise ValueError('Instance already exists. Keep its saves and settings.')
    previous=next(i['id'] for i in before if i['selected'])
    b=runpy.run_path(str(tools/'build-pack.py'))
    if args.frontier or args.outlands:
        frontier=runpy.run_path(str(tools/'build-frontier.py'))
        pins=frontier['build'](outlands=args.outlands)
        archive=root/f'dist/horizon-infinity-0.1.0-experimental.{edition_number}.hpack'
    elif args.expanded:
        expanded=runpy.run_path(str(tools/'build-expanded.py'))
        pins=expanded['build']()
        archive=expanded['archive']
    else:
        b['build']()
        pins=b['read']('pack/pack.lock.json')
        archive=root/'dist/horizon-infinity-0.1.0-experimental.1.hpack'
    with zipfile.ZipFile(archive) as z:m=tomllib.loads(z.read('horizon-modpack.toml').decode())
    if {i['id']:i['sha256'] for i in m['mods']}!={k:v['sha256'] for k,v in pins.items()}:raise ValueError('Lock mismatch')
    patches = OPTIONS["stage_patches"](args, cache, pins)
    wear = client_tool_wear(args, cache, pins)
    try:
        cli('create',name)
        instance=next(i for i in cli('list') if i['name']==name)
        if instance['home'] in [i['home'] for i in before]:raise ValueError('Expected a fresh profile')
        cli('version',instance['id'],'nightly-2026-12-25-0342a42')
        home=Path(instance['home'])
        mods=home/'horizon-mods'
        mods.mkdir(parents=True,exist_ok=True)
        if any(mods.glob('*.hmod')):raise ValueError('Expected no installed mods')
        for i,v in pins.items():
            src, expected = OPTIONS["select_archive"](cache, i, v, patches)
            dst=mods/src.name
            if wear is not None and i == OPTIONS["TOOL_WEAR"]:
                payload, expected = wear
                with dst.open("xb") as stream:
                    stream.write(payload)
            else:
                try:
                    dst.hardlink_to(src)
                except OSError:
                    shutil.copy(src,dst)
            if b['digest'](Path(dst).read_bytes())!=expected:raise ValueError(i)
        enabled = list(pins)
        enabled.extend(OPTIONS["stage_outlands_quests"](mods, quests))
        (home/'horizon-mods.txt').write_text(''.join('mod.'+i+':true\n' for i in enabled))
        configs=runpy.run_path(str(tools/'generate-configs.py'))
        if args.outlands:configs['seed_outlands'](home)
        configs['apply'](home, expanded=edition_number >= 2)
        if world_worker is not None:
            world_options = {"atm_structures": structures} if structures is not None else {}
            if args.small_structures:
                world_options["small_structures"] = True
            world_worker["prepare"](home, cache, **world_options)
        if extras is not None:
            installed = extras["stage"](home, cache=cache)
            print(f"Installed client extras: {', '.join(installed)}")
        if compression is not None:
            compression["stage"](home, compression_payload)
        if icons is not None:
            icons["stage"](home, icons_payload)
        if args.native_jei:
            build = install_native_viewer(launcher, instance["id"])
            print(f"Verified native JEI for the new Outlands instance at {build}.")
        print(name,'installed:',len(list(mods.glob('*.hmod'))),'archives')
        if world_worker is not None:
            print('Start the prepared world with this PowerShell command')
            print(f'& "{launcher}" play --instance "{name}" --world InfinityOutlandsPlus')
        if args.outlands and not args.native_jei:
            print("If JEI disappears, check the latest session after entering a world")
            print(f'python tools/check-session.py "{home / "logs" / "latest.log"}" --kind trap --kind mod-load')
    finally:
        if not any(i['id']==previous and i['selected'] for i in cli('list')):cli('select',previous)
if __name__ == "__main__":
    try:
        install(parse_args())
    except NATIVE_ERRORS as error:
        raise SystemExit(str(error)) from None
