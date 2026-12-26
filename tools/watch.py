"""Check hosting services for development leads and release changes. Treat all as unreviewed."""
import json,os,re,urllib.request,urllib.parse,concurrent.futures
from pathlib import Path
base=Path(__file__).resolve().parents[1]
def get(url):
    headers={'User-Agent':'horizon-infinity'}
    token=os.environ.get('GITHUB_TOKEN')
    if token and url.startswith('https://api.github.com/'):headers['Authorization']='Bearer '+token
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=20) as r:return json.load(r)
    except OSError as e:return {'unavailable':getattr(e,'code',True)}
ports=json.loads((base/'database/horizon-ports.json').read_bytes())
pins=json.loads((base/'pack/pack.lock.json').read_bytes())
watch={}
def scan(i):
    url=ports[i]['source'] or ''
    m=re.match(r'https://github.com/([\w.-]+/[\w.-]+)',url)
    if not m:return [url]
    data=get('https://api.github.com/repos/'+m[1]+'/releases?per_page=5')
    return [dict(tag=r['tag_name'],prerelease=r['prerelease'],source=r['html_url']) for r in data] if isinstance(data,list) else data
ids=sorted(set(pins)|{'lootr','mekanism_horizon','ironfurnaces_foundry'})
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    watch['releases']=dict(zip(ids,pool.map(scan,ids)))
gh=get('https://api.github.com/search/repositories?q=horizon+mod+minecraft+language:Rust&per_page=100')
gl=get('https://gitlab.com/api/v4/projects?search=horizon&topic=minecraft&simple=true&per_page=100')
watch['github']=[x['html_url'] for x in gh['items']] if 'items' in gh else gh
watch['gitlab']=[x['web_url'] for x in gl] if isinstance(gl,list) else gl
for host in ['github','gitlab']:
    if isinstance(watch[host],list):watch[host].sort()
watch['updates']={i:ports[i]['versions'][0] for i,v in pins.items() if i in ports and v!=ports[i]['versions'][0]}
(base/'database/watch.json').write_text(json.dumps(watch,indent=2,sort_keys=True)+'\n')
print('Hosting checks:',len(watch['releases']),'sources,',len(watch['updates']),'pin changes available')
