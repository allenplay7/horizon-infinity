"""Try changed registry pins in isolated copies, never in the published profile."""
from pathlib import Path
import json,shutil,subprocess,sys,tempfile,os
root=Path(__file__).resolve().parents[1]
load=lambda f:json.loads((root/f).read_bytes())
pins=load('pack/pack.lock.json') | load('pack/expansion.lock.json')['mods']
ports=load('database/horizon-ports.json')
results={}
for i,old in pins.items():
    if i not in ports:
        results[i]={'status':'Unavailable'}
        continue
    new=ports[i]['versions'][0]
    if old['sha256']==new['sha256']:continue
    with tempfile.TemporaryDirectory() as d:
        trial=Path(d)
        for name in ('pack','database','tools'):shutil.copytree(root/name,trial/name)
        # Resolve the unchanged hashes to their complete registry entries.
        # Preserve unavailable pins so the build rejects an incomplete profile.
        proposed={k:next((v for v in ports.get(k,{}).get('versions',[])
                          if v['sha256']==p['sha256']),p) for k,p in pins.items()}
        proposed[i]=new
        (trial/'pack/pack.lock.json').write_text(json.dumps(proposed,sort_keys=True,indent=2))
        proc=subprocess.run([sys.executable,'tools/build-pack.py'],cwd=trial,capture_output=True,text=True)
        results[i]=dict(version=new['version'],status='Static checks failed' if proc.returncode else 'Requires gameplay review',
                        result=(proc.stderr if proc.returncode else proc.stdout).strip().splitlines()[-1][:350])
(root/'database/candidates.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print(len(results),'changed packages inspected')
