"""Prepare the server-side subset in a new directory. Never write acceptance or credentials."""
import runpy,sys,shutil,os,json,tempfile
from pathlib import Path
tools=Path(__file__).resolve().parent
b=runpy.run_path(str(tools/'build-pack.py'))
outlands='--outlands' in sys.argv[2:]
frontier='--frontier' in sys.argv[2:] or outlands
if '--world-packs' in sys.argv[2:] and not outlands:raise ValueError('--world-packs requires --outlands')
expanded='--expanded' in sys.argv[2:] or frontier
if frontier:all_pins=runpy.run_path(str(tools/'build-frontier.py'))['build'](outlands=outlands)
elif expanded:runpy.run_path(str(tools/'build-expanded.py'))['build']()
else:b['build']()
out=Path(sys.argv[1])
out.mkdir(exist_ok=False,parents=True)
mods=out/'horizon-mods'
mods.mkdir()
pins=b['read']('pack/pack.lock.json')
server={i:pins[i] for i,v in b['read']('database/dependencies.json').items() if v['side']!='client'}
if expanded:
    server.update({i:p for i,p in b['read']('pack/expansion.lock.json')['mods'].items() if p['side']!='client'})
if frontier:
    sides=b['read']('database/dependencies.json') | b['read']('pack/expansion.lock.json')['mods'] | b['read']('pack/frontier.json')['packages']
    if outlands:sides.update(b['read']('pack/outlands.json')['packages'])
    server={i:p for i,p in all_pins.items() if sides[i]['side']!='client'}
cache=Path(os.getenv('INFINITY_CACHE',tools.parent/'.cache'))
for i,v in server.items():
    f=cache/v['url'].split('/')[-1]
    assert b['digest'](f.read_bytes())==v['sha256']
    if "--share" in sys.argv[2:]: (mods/f.name).hardlink_to(f)
    else: shutil.copy(f,mods)
(out/'horizon-mods.txt').write_text(''.join('mod.'+i+':true\n' for i in server))
with tempfile.TemporaryDirectory() as t:
    runpy.run_path(str(tools/'generate-configs.py'))['apply'](Path(t))
    for i,r in b['read']('configs/settings.json').items():
        if i in server and r['scope']=='common' and r['file']:
            dest=out/'config'/r['file']
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy(Path(t)/'config'/r['file'],dest)
if expanded:
    runpy.run_path(str(tools/'generate-configs.py'))['seed_expansion'](out)
if '--world-packs' in sys.argv[2:]:runpy.run_path(str(tools/'outlands-world.py'))['prepare'](out,cache,server=True)
print(len(server),'server packages staged')
