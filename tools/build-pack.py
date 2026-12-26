"""Build an experimental profile from reviewed registry pins. No floating upgrades."""
import hashlib,json,os,re,zipfile,tomllib,subprocess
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
def inspect(item):
    i,v=item
    cache=Path(os.getenv('INFINITY_CACHE',ROOT/'.cache'))
    cache.mkdir(exist_ok=True)
    url=v['url']
    check(url.startswith('https://github.com/horizon-rust/horizon-mods/releases/download/'),'untrusted URL')
    f=cache/url.split('/')[-1]
    if not f.exists() or digest(f.read_bytes())!=v['sha256']:
        subprocess.run(['curl','-fsSL','--retry','3',url,'-o',str(f)],check=True)
    check(digest(f.read_bytes())==v['sha256'],i+' hash')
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
def build():
    pins=read('pack/pack.lock.json')
    registry=read('database/horizon-ports.json')
    for i,v in pins.items():
        check(v in registry[i]['versions'] and registry[i]['kind']=='mod',i+' unavailable')
    with ThreadPoolExecutor(4) as pool:results=list(pool.map(inspect,pins.items()))
    mods={i:m for i,m,_,_ in results}
    resolve(mods)
    ids=defaultdict(list)
    inputs=defaultdict(dict)
    for i,m,entries,recipes in results:
        for key in entries:ids[key].append(i)
        for key,(args,result) in recipes.items():inputs[args][key]=result
    conflicts={k:v for k,v in ids.items() if len(set(v))>1}
    recipes=[v for v in inputs.values() if len(set(v.values()))>1]
    save('database/conflicts.json',dict(duplicates=conflicts,recipe_review=recipes,scanned=len(ids),quarantine={
        'ironfurnaces_foundry':'26.3. Retains ironfurnaces IDs.',
        'lootr':'26.3 native build 11cd443',
        'mekanism_horizon':'Requires a separate native build test on 4d72ee1'}))
    check(not conflicts and not recipes,'review conflicts before packaging')
    save('database/dependencies.json',{i:{k:m.get(k,{}) for k in ['version','side','dependencies','namespaces','conflicts']} for i,m in mods.items()})
    lines=['format = 1','id = "horizon_infinity_experimental"','name = "Horizon Infinity | Experimental"','version = "0.1.0-experimental.1"','game = "26.4.1"','authors = ["allenplay7"]','description = "Unofficial technology preview. Start a new world."']
    for i,v in sorted(pins.items()):
        lines.extend(['','[[mods]]',f'id = "{i}"',f'version = "{v["version"]}"',f'sha256 = "{v["sha256"]}"'])
    manifest=('\n'.join(lines)+'\n').encode()
    (ROOT/'pack/horizon-modpack.toml').write_bytes(manifest)
    dist=ROOT/'dist'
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
