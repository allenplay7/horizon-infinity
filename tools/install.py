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
    parser.add_argument('--world-packs', action='store_true', help='Add five reviewed world packs to a new Outlands profile')
    parser.add_argument('--atm-structures', type=Path, metavar='HELLISHTRIALS_JAR',
                        help='Also stage local Nether Trials and Illager Warship')
    args=parser.parse_args(argv)
    if args.atm_structures and not (args.outlands and args.world_packs):
        parser.error('--atm-structures requires --outlands --world-packs')
    if args.world_packs and not args.outlands:
        parser.error('--world-packs requires --outlands')
    return args


def instance_cli(launcher,*args):
    return json.loads(subprocess.check_output([launcher,'instance',*args,'--json']))


def install(args):
    world_worker = runpy.run_path(str(tools/'outlands-world.py')) if args.world_packs else None
    structures = world_worker['preflight_structures'](args.atm_structures) if args.atm_structures else None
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
    cache=Path(os.getenv('INFINITY_CACHE',root/'.cache'))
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
            if structures is None:
                world_worker['prepare'](home,cache)
            else:
                world_worker['prepare'](home,cache,atm_structures=structures)
        print(name,'installed:',len(pins),'checked files')
    finally:
        if not any(i['id']==previous and i['selected'] for i in cli('list')):cli('select',previous)
if __name__=='__main__':install(parse_args())
