"""Refresh inventory without extracting any original overrides."""
import argparse
import concurrent.futures as cf, csv, io, json, re, os, time, zipfile
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import quote
from public_release import world_candidates, matches_evidence, optional_packages, select
from tracker_local import reviewed_local_adapter

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--edition', help='Select a registry edition for preview')
parser.add_argument('--output-dir', type=Path, default=root/'database')
args=parser.parse_args()
release_profile=select(args.edition)
db=args.output_dir
if release_profile['preview'] and db.resolve()==(root/'database').resolve():
    parser.error('An inactive edition requires a separate --output-dir')
public_pins=release_profile['pins']
trial_pins=optional_packages()
db.mkdir(exist_ok=True)
cache=Path(os.getenv('INFINITY_CACHE',root/'.cache'))
cache.mkdir(exist_ok=True)
def fetch(url):
    for i in range(4):
        try:
            with urlopen(Request(url,headers={'User-Agent':'HorizonInfinity/0.1 (github.com/allenplay7/horizon-infinity)'}),timeout=90) as r:return r.read()
        except OSError:
            if i==3:raise
            time.sleep(2**i)
def save(name,data):
    (db/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
def norm(s):return re.sub('[^a-z0-9]','',s.lower())
def project(f):
    i=f['projectID']
    path=cache/f'{i}.json'
    if not path.exists():
        data=json.loads(fetch(f'https://api.cfwidget.com/{i}'))
        if int(data['id'])!=i:raise ValueError(i)
        path.write_text(json.dumps([data['title'],data['urls']['curseforge']]))
    name,url=json.loads(path.read_bytes())
    return dict(f,name=name,url=url,slug=url.rstrip('/').split('/')[-1])
release=next(f for f in json.loads(fetch('https://api.cfwidget.com/925200'))['files'] if f['type']=='release' and f['name'].endswith('.zip') and 'server' not in f['name'].lower())
i=str(release['id'])
path=cache/(i+'.zip')
if not path.exists():path.write_bytes(fetch(f"https://edge.forgecdn.net/files/{i[:-3]}/{int(i[-3:])}/"+quote(release['name'])))
with zipfile.ZipFile(path) as z:m=json.loads(z.read("manifest.json"))
with cf.ThreadPoolExecutor(5) as pool:rows=sorted(pool.map(project,m['files']),key=lambda r:r['name'].lower())
assert len(set(r['projectID'] for r in rows))==len(rows)>400
save('atm10-original',dict(version=m['version'],source=release['url'],files=rows))
baseline=list(csv.DictReader(io.StringIO(fetch('https://raw.githubusercontent.com/horizon-rust/horizon/HEAD/docs/modpacks/atm10-mods.csv').decode())))
index=json.loads(fetch('https://horizon-rust.github.io/horizon-mods/index.json'))
revoked={r.get('sha256') for r in index['revoked']}
ports={}
for p in index['projects']:
    if any(r['id']==p['id'] and not r.get('sha256') for r in index['revoked']):continue
    if p['kind'] not in ('mod','native-mod'):continue
    versions=[]
    for v in p['versions']:
        if v['file']['sha256'] in revoked:continue
        versions.append({k:v.get(k) for k in ('version','api','game','published')} | {k:v['file'][k] for k in ('url','sha256','size')})
    if versions:ports[p['id']]={k:p.get(k) for k in ('kind','source','license','name')}|dict(versions=versions)
save('horizon-ports',ports)
rules=json.loads((root/'configs/mapping.json').read_bytes())
for slug,extra in json.loads((root/'configs/additional-matches.json').read_bytes()).items():
    prior=rules.setdefault(slug,{})
    prior['ports']=sorted(set(prior.get('ports',[]))|set(extra['ports']))
    if 'tested' not in prior:prior['note']=extra['note']
def keys(s):
    return {norm(s),norm(re.split(r'[\[(]',s)[0])}-{''}
lookup={}
for pid,p in ports.items():
    for k in keys(re.sub('(_horizon|_port|_hzn)$','',pid))|keys(p['name']):
        lookup.setdefault(k,set()).add(pid)
worlds=world_candidates()
out=[]
for r in rows:
    names=keys(r['name'])|keys(r['slug'])
    java=sorted({b['mod_id'] for b in baseline if names & (keys(b['name'])|keys(b['mod_id']))})
    matches=set().union(*(lookup.get(k,set()) for k in names|set(map(norm,java))))
    rule=rules.get(r['slug'],{})
    adapter=reviewed_local_adapter(r,rule)
    if rule.get('local_adapter') and not adapter:rule={}
    matches.update(set(rule.get('ports',[]))&ports.keys())
    world_id="datapack:"+r["slug"]
    if world_id in worlds:
        matches.add(world_id)
        rule=dict(rule, note="Optional world data pack. Check terrain generation in a fresh world.")
    blocked=[r['id'] for r in index['revoked'] if not r.get('sha256') and norm(r['id']) in names|set(map(norm,java))]
    if blocked and not matches:rule=dict(status='Incompatible',note='Withdrawn from Horizon registry: '+', '.join(blocked))
    if rule.get('status')=='Partial' and not matches_evidence(rule,matches,ports,public_pins,trial_pins):
        rule={}
    row=dict(projectID=r['projectID'],name=r['name'],slug=r['slug'],java=java,ports=sorted(matches),
        status=rule.get('status','Experimental' if matches else 'Missing'),note=rule.get('note',''))
    if adapter:
        row.update(status='Partial',local_adapter=adapter,note=rules[r['slug']]['note'])
    out.append(row)
save('compatibility',out)
save('missing-mods',[r for r in out if r['status']=='Missing'])
print(m['version'],len(rows),len(ports),sum(bool(r['ports'] or r.get('local_adapter')) for r in out))

