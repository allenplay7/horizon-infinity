"""Install the preview in a new launcher instance, leaving the previous instance selected."""
from pathlib import Path
import os,subprocess,json,runpy,tomllib,zipfile,shutil
import argparse
root=Path(__file__).resolve().parents[1]
tools=root/'tools'


def parse_args(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('launcher',nargs='?')
    edition=parser.add_mutually_exclusive_group()
    edition.add_argument('--outlands',action='store_true',help='Install Experimental 4 with the reviewed defaults')
    edition.add_argument('--frontier',action='store_true',help='Install the 43-mod Experimental 3 profile')
    edition.add_argument('--expanded',action='store_true',help='Install the 20-mod Experimental 2 profile')
    world = parser.add_mutually_exclusive_group()
    world.add_argument("--bare", action="store_true", help="Install Outlands without world packs")
    world.add_argument("--world-packs", action="store_true", help="Install six world ZIPs without ATM structures")
    parser.add_argument("--atm-structures", type=Path, metavar="HELLISHTRIALS_JAR",
                        help="Use the exact local Nether Trials JAR for the eight-ZIP Outlands world")
    parser.add_argument("--small-structures", action="store_true", help="Add Small Structures to a fresh eight-ZIP Outlands world")
    parser.add_argument("--client-extras", action="store_true", help="Install the three optional Outlands client extras")
    args = parser.parse_args(argv)
    if (args.bare or args.world_packs or args.atm_structures or args.small_structures) and not args.outlands:
        parser.error("--bare, --world-packs, --atm-structures and --small-structures require --outlands")
    if args.bare and args.atm_structures:
        parser.error("--bare cannot be combined with --atm-structures")
    if args.small_structures and (args.bare or (args.world_packs and args.atm_structures is None)):
        parser.error("--small-structures requires the full eight-ZIP Outlands setup")
    if args.client_extras and (not args.outlands or args.bare or (args.world_packs and args.atm_structures is None)):
        parser.error("--client-extras requires the full eight- or nine-ZIP Outlands setup")
    return args


def instance_cli(launcher,*args):
    return json.loads(subprocess.check_output([launcher,'instance',*args,'--json']))


def install(args):
    cache = Path(os.getenv("INFINITY_CACHE", root / ".cache"))
    world_worker = None
    structures = None
    if args.outlands and not args.bare:
        world_worker = runpy.run_path(str(tools / "outlands-world.py"))
        structures = world_worker["preflight"](
            cache, jar=args.atm_structures, include_structures=not args.world_packs or args.atm_structures is not None,
            **({"small_structures": True} if args.small_structures else {}),
        )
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
            src=cache/v['url'].split('/')[-1]
            dst=mods/src.name
            try:
                dst.hardlink_to(src)
            except OSError:
                shutil.copy(src,dst)
            if b['digest'](Path(dst).read_bytes())!=v['sha256']:raise ValueError(i)
        (home/'horizon-mods.txt').write_text(''.join('mod.'+i+':true\n' for i in pins))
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
            print(f"Installed optional client extras: {', '.join(installed)}")
        print(name,'installed:',len(pins),'checked files')
        if world_worker is not None:
            print('Start the prepared world with this PowerShell command')
            print(f'& "{launcher}" play --instance "{name}" --world InfinityOutlandsPlus')
        if args.outlands:
            print("If JEI disappears, check the latest session after entering a world")
            print(f'python tools/check-session.py "{home / "logs" / "latest.log"}" --kind trap --kind mod-load')
    finally:
        if not any(i['id']==previous and i['selected'] for i in cli('list')):cli('select',previous)
if __name__ == "__main__":
    try:
        install(parse_args())
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        raise SystemExit(str(error)) from None
