"""Install the preview in a new launcher instance, leaving the previous instance selected."""
from pathlib import Path
import os,subprocess,sys,json,runpy,tomllib,zipfile,shutil
root=Path(__file__).resolve().parents[1]
tools=root/'tools'
launcher=sys.argv[1] if len(sys.argv)>1 else str(Path(os.environ['LOCALAPPDATA'])/'Programs/Horizon Launcher/horizon-launcher.exe')
def cli(*args):
    return json.loads(subprocess.check_output([launcher,'instance',*args,'--json']))
def install():
    before=cli('list')
    name='Horizon Infinity Experimental 1'
    if any(i['name']==name for i in before):raise ValueError('Instance already exists. Keep its saves and settings.')
    previous=next(i['id'] for i in before if i['selected'])
    b=runpy.run_path(str(tools/'build-pack.py'))
    b['build']()
    archive=next((root/'dist').glob('*.hpack'))
    with zipfile.ZipFile(archive) as z:m=tomllib.loads(z.read('horizon-modpack.toml').decode())
    pins=b['read']('pack/pack.lock.json')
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
            dst=shutil.copy(src,mods)
            if b['digest'](Path(dst).read_bytes())!=v['sha256']:raise ValueError(i)
        (home/'horizon-mods.txt').write_text(''.join('mod.'+i+':true\n' for i in pins))
        runpy.run_path(str(tools/'generate-configs.py'))['apply'](home)
        print(name,'installed:',len(pins),'checked files')
    finally:
        if not any(i['id']==previous and i['selected'] for i in cli('list')):cli('select',previous)
if __name__=='__main__':install()
