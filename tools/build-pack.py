"""Build an experimental profile from reviewed registry pins. No floating upgrades."""
import hashlib,json,os,re,zipfile,tomllib,subprocess,tempfile
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/name).read_bytes())
def save(name,data):
    (ROOT/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n','utf8')
def check(ok,message):
    if not ok:raise ValueError(message)
def digest(b):return hashlib.sha256(b).hexdigest()
def registry_file(i,v,cache):
    # Replacing the directory entry keeps existing hard-linked stages intact.
    url=v['url']
    check(re.fullmatch(r'https://github[.]com/horizon-rust/horizon-mods/releases/download/[A-Za-z0-9_+%.-]+/[A-Za-z0-9_+%.-]+[.]hmod',url),'untrusted URL')
    name=url.rsplit('/',1)[-1]
    cache.mkdir(exist_ok=True,parents=True)
    f=cache/name
    if f.is_file() and not f.is_symlink() and digest(f.read_bytes())==v['sha256']:
        return f
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        download=Path(directory)/name
        subprocess.run(['curl','-fsSL','--proto','=https','--proto-redir','=https','--retry','3',
                        '--max-filesize',str(min(int(v['size']),512*1024**2)),url,'-o',str(download)],check=True)
        check(download.stat().st_size==v['size'] and digest(download.read_bytes())==v['sha256'],i+' hash or size')
        download.replace(f)
    return f

def inspect(item,cache=None):
    i,v=item
    cache=cache or Path(os.getenv('INFINITY_CACHE',ROOT/'.cache'))
    f=registry_file(i,v,cache)
    with zipfile.ZipFile(f) as z:
        m=tomllib.loads(z.read('horizon-mod.toml').decode())
        check((m['id'],m['version'],m['api'])==(i,v['version'],'0.2'),i+' metadata')
        check(v['game']=='26.4.1',i+' game')
        entries=[]
        recipes={}
        for path in z.namelist():
            match=re.fullmatch(r'(data|assets)/([^/]+)/(recipe|items|blockstates)/(.+)\.json',path)
            if not match:continue
            _,ns,kind,key=match.groups()
            entries.append(kind+' '+ns+':'+key)
            if kind=='recipe':
                r=json.loads(z.read(path))
                result=r.get('result')
                if isinstance(result,dict):result=result.get('id')
                t=r.get('type','').split(':')[-1]
                if t=='crafting_shaped' and 'pattern' in r:
                    args=[[r['key'].get(c) for c in row] for row in r['pattern']]
                elif t=='crafting_shapeless':
                    args=sorted(map(lambda x:json.dumps(x,sort_keys=True),r['ingredients']))
                elif t in ('smelting','blasting','smoking'):args=r.get('ingredient')
                else:continue
                if args and result:recipes[ns+':'+key]=[json.dumps([t,args],sort_keys=True),result]
        return i,m,entries,recipes
def resolve(mods):
    for i,m in mods.items():
        for key,req in m.get('dependencies',{}).items():
            if isinstance(req,dict):
                if req.get('optional') and key not in mods:continue
                req=req['version']
            check(key in mods,i+' requires '+key)
            actual=mods[key]['version']
            check((req.startswith('^') and req[1:].isdigit() and req!='^0' and actual.split('.')[0]==req[1:]) or req=='='+actual,i+' unsupported or incompatible requirement '+req)
        for key,sha in m.get('wasm',{}).get('linked',{}).items():
            check(mods[key]['wasm']['sha512']==sha,i+' linked against different '+key)
        for key in m.get('conflicts',{}):check(key not in mods,i+' conflicts with '+key)
    from graphlib import TopologicalSorter
    list(TopologicalSorter({i:set(m.get('dependencies',{}))&mods.keys() for i,m in mods.items()}).static_order())
    for group in [['ironfurnaces','ironfurnaces_foundry'],['mekanism','mekanism_horizon'],['jei_hzn','jei_horizon']]:
        check(len(set(group)&mods.keys())<2,'duplicate implementations '+str(group))
def build(pins=None, *, candidate=None):
    if pins is None:pins=read('pack/pack.lock.json')
    registry=read('database/horizon-ports.json')
    for i,v in pins.items():
        check(v in registry[i]['versions'] and registry[i]['kind']=='mod',i+' unavailable')
    names=[v['url'].split('/')[-1].casefold() for v in pins.values()]
    check(len(names)==len(set(names)), 'duplicate archive filename')
    changed = set()
    if candidate:
        keys, scratch = candidate
        changed = {keys} if isinstance(keys, str) else set(keys)
        check(bool(changed) and changed <= pins.keys(), 'unknown candidate package')
    def inspect_pin(item):
        return inspect(item, scratch if item[0] in changed else None)
    with ThreadPoolExecutor(4) as pool:results=list(pool.map(inspect_pin,pins.items()))
    mods={i:m for i,m,_,_ in results}
    resolve(mods)
    ids=defaultdict(list)
    inputs=defaultdict(dict)
    for i,m,entries,recipes in results:
        for key in entries:ids[key].append(i)
        for key,(args,result) in recipes.items():inputs[args][key]=result
    conflicts={k:v for k,v in ids.items() if len(set(v))>1}
    recipes=[v for v in inputs.values() if len(set(v.values()))>1]
    if not candidate:save('database/conflicts.json',dict(duplicates=conflicts,recipe_review=recipes,scanned=len(ids),quarantine={
        'ironfurnaces_foundry':'26.3. Retains ironfurnaces IDs.',
        'lootr':'26.3 native build 11cd443',
        'mekanism_horizon':'Requires a separate native build test on 4d72ee1'}))
    check(not conflicts and not recipes,'review conflicts before packaging')
    if not candidate:save('database/dependencies.json',{i:{k:m.get(k,{}) for k in ['version','side','dependencies','namespaces','conflicts']} for i,m in mods.items()})
    lines=['format = 1','id = "horizon_infinity_experimental"','name = "Horizon Infinity | Experimental"','version = "0.1.0-experimental.1"','game = "26.4.1"','authors = ["allenplay7"]','description = "Unofficial technology preview. Start a new world."']
    for i,v in sorted(pins.items()):
        lines.extend(['','[[mods]]',f'id = "{i}"',f'version = "{v["version"]}"',f'sha256 = "{v["sha256"]}"'])
    manifest=('\n'.join(lines)+'\n').encode()
    if not candidate:(ROOT/'pack/horizon-modpack.toml').write_bytes(manifest)
    dist=candidate[1] if candidate else ROOT/'dist'
    dist.mkdir(exist_ok=True)
    out=dist/'horizon-infinity-0.1.0-experimental.1.hpack'
    with zipfile.ZipFile(out,'w') as z:
        info=zipfile.ZipInfo('horizon-modpack.toml')
        info.create_system=0
        z.writestr(info,manifest)
    with zipfile.ZipFile(out) as z:
        check(z.testzip()==None and len(tomllib.loads(z.read('horizon-modpack.toml').decode())['mods'])==len(pins),'invalid archive')
    (dist/(out.name+'.sha256')).write_text(digest(out.read_bytes())+'  '+out.name+'\n',newline='\n')
    print(len(pins),'verified packages,',len(ids),'resource IDs,',len(inputs),'recipe signatures',digest(out.read_bytes()))
if __name__=='__main__':build()
