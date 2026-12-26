"""Install a fresh profile from the built manifest. Run twice on one disposable world."""
import json,os,tomllib,zipfile,subprocess,sys,tempfile,shutil,runpy
from pathlib import Path
build=runpy.run_path(str(Path(__file__).with_name('build-pack.py')))
root=build['ROOT']
game=Path(sys.argv[1]).resolve()
base=Path(tempfile.mkdtemp(prefix="infinity-",dir=os.environ.get("INFINITY_TEST_DIR")))
print(base,flush=True)
folder=base/'horizon-mods'
folder.mkdir()
outlands='--outlands' in sys.argv[2:]
expanded='--expanded' in sys.argv[2:] or outlands
if outlands:
    lock=runpy.run_path(str(root/'tools/build-frontier.py'))['build'](outlands=True)
else:
    lock=build['read']('pack/pack.lock.json')
    if expanded:
        lock.update(build['read']('pack/expansion.lock.json')['mods'])
version=4 if outlands else 2 if expanded else 1
archive=root/'dist'/f'horizon-infinity-0.1.0-experimental.{version}.hpack'
wasm=sum(item.get('kind','wasm')=='wasm' for item in lock.values())
with zipfile.ZipFile(archive) as z:
    pins=tomllib.loads(z.read('horizon-modpack.toml').decode())['mods']
    assert len(pins)==len(lock)
for v in pins:
    f=lock[v['id']]
    assert v['sha256']==f['sha256'] and v['version']==f['version']
    if not outlands:
        build['inspect']((v['id'],f))
    src=Path(os.getenv('INFINITY_CACHE',root/'.cache'))/f['url'].split('/')[-1]
    try:
        (folder/src.name).hardlink_to(src)
    except OSError:
        shutil.copy(src,folder)
(base/'horizon-mods.txt').write_text(''.join('mod.'+i+':true\n' for i in lock))
subprocess.run([sys.executable,str(root/'tools/generate-configs.py'),str(base)]+(['--outlands'] if outlands else ['--expanded'] if expanded else []),check=True)
evidence=[]
for stage in ['fresh','reopen']:
    with (base/(stage+'.log')).open('wb') as log:
        cmd=[str(game/'horizon-client.exe'),'--resources',str(game/'.local/horizon-client/26.4.1'),'--home','.', '--game-dir','.', '--world','InfinityLab','--seed','4242','--width','800','--height','600','--render-distance','3','--world-frames','120','--smoke-report',stage+'.json','--no-experimental-warning']
        subprocess.run(cmd,cwd=base,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600,creationflags=0x08000000)
    report=json.loads((base/(stage+'.json')).read_bytes())
    assert not report['error'] and report['chunks']>0 and report['meshed_sections']>0
    assert (base/'saves/InfinityLab/level.dat').is_file()
    log=(base/(stage+'.log')).read_text('utf8',errors='replace')
    assert f'wasm mods loaded ({wasm})' in log and 'map client joined' in log
    failures=[line for line in log.splitlines() if 'stopped its group' in line or 'wasm trap:' in line]
    if failures:raise RuntimeError(f'{stage} runtime failure: {failures[0]}')
    evidence.append(dict(stage=stage,mods=len(lock),report=report))
    print(evidence[-1],flush=True)
(base/'results.json').write_text(json.dumps(dict(sha256=build['digest'](archive.read_bytes()),build=game.name,runs=evidence),indent=2))
