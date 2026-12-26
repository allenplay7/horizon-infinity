import json,html,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def read(p):return json.loads((root/p).read_bytes())
rows=read('database/compatibility.json')
ports=read('database/horizon-ports.json')
original=read('database/atm10-original.json')
extra=read('pack/expansion.lock.json')['mods']
pins=read('pack/pack.lock.json') | extra
sides=read('database/dependencies.json') | extra
native=read('pack/native.lock.json')
native.update({k:v for k,v in read('pack/next-trials.json')['candidates'].items() if v['kind']=='native'})
evidence=read('tests/windows-expanded.json') if (root/'tests/windows-expanded.json').exists() else {}
tested=evidence.get('sha256')==hashlib.sha256((root/'dist/horizon-infinity-0.1.0-experimental.2.hpack').read_bytes()).hexdigest()
total=len(rows)
metrics={'Identified':sum(bool(r['ports']) for r in rows),'Included equivalents':sum(bool(set(r['ports'])&pins.keys()) for r in rows),'Gameplay evidence':sum(r['status'] in ('Partial','Verified') for r in rows),'Parity verified':sum(r['status']=='Verified' for r in rows),'Missing':sum(r['status']=='Missing' for r in rows)}
e=lambda s:html.escape(str(s),quote=True)
page="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Horizon Infinity · Compatibility</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1160px;padding:5vw 4vw;color:#e4eaf5;background:#101720;font:16px/1.55 system-ui}header,section,nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap}header{justify-content:space-between;color:#78e6cf;font:bold 12px monospace;letter-spacing:2px}h1{font-size:clamp(36px,6vw,70px);letter-spacing:-.05em;line-height:1;margin:44px 0 14px}a{color:#8adaca}p,small{color:#adc0d4}section{margin:32px 0}article{flex:1;min-width:144px;background:#1a2635;padding:16px;border-radius:10px}b{font-size:29px;display:block}small{display:block}nav{margin:32px 0 16px}input,select{background:#172432;color:white;border:1px solid #486075;border-radius:6px;padding:13px;font:inherit}input{flex:1;min-width:150px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:14px 8px;text-align:left;border-bottom:1px solid #2b3b4f;vertical-align:top}th{color:#95b1ca}td:first-child{width:36%}em{font-style:normal;color:#ffd078}strong{color:#71e1b2}div{overflow:auto}summary{cursor:pointer}li{padding:5px}
</style><header>INFINITY / FIELD GUIDE <a href="https://github.com/allenplay7/horizon-infinity">GITHUB ↗</a></header>
<h1>Horizon Infinity</h1>"""
page+=f'<p><a href="quests.html">Expedition log</a> · Unofficial · <a href="{e(original["source"])}">ATM10 {e(original["version"])}</a> · {total} projects · {len(ports)} registry mods · 26.4.1</p><section>'
for title,n in metrics.items():page+=f'<article><small>{title}</small><b>{n}</b>{100*n/total:.1f}%</article>'
page+='</section><strong>0.1.0 Experimental 2 · 20 mods</strong><p>'
page+=('Windows smoke tests passed 2/2 (100%). New survival world and restart.' if tested else 'Windows retest pending.')
page+=' Full gameplay compatibility is unmeasured. A candidate may cover only part of a Java mod. Highlighted ports are bundled.</p>'
page+='<details><summary>Pack contents and release blockers</summary><ul>'
for i,v in pins.items():page+=f'<li>{e(ports[i]["name"])} · {e(v["version"])} · {e(sides[i]["side"])}</li>'
page+='</ul>Cables failed three crafting checks. The separate native build adds Mekanism, Foundry and Lootr. Personal loot works. Nine Lootr achievements failed validation. Two local clients rejoined a Windows dedicated server. AE2 power and hopper smelting passed with console fixtures. Survival automation remains open.</details><nav><input id=q placeholder="Find a mod or port" aria-label="Find a mod or port"><select id=s aria-label="Filter"><option value="">All statuses</option><option>Included</option>'
for status in sorted({r['status'] for r in rows}):page+='<option>'+e(status)+'</option>'
page+=f'</select><span id=count>{total} results</span></nav><div><table><thead><tr><th>Original project</th><th>Assessment</th><th>Horizon candidates</th></tr></thead><tbody>'
urls={r['projectID']:r['url'] for r in original['files']}
for r in rows:
    included=bool(set(r['ports'])&pins.keys())
    page+=f'<tr data-status="{e(r["status"])}" data-included="{int(included)}"><td><a href="{e(urls[r["projectID"]])}">{e(r["name"])}</a><small>#{r["projectID"]}</small></td><td>{e(r["status"])}<small>{e(r["note"])}</small></td><td>'
    for i in r['ports']:
        v=pins.get(i,ports[i]['versions'][0])
        tag='strong' if i in pins else 'span'
        page+=f'<{tag}>{e(i)} · {e(v["version"])}</{tag}><small>{e(v["game"])} / {e((v["api"] or "")[:16])}</small>'
        if i in native:
            url=native[i]["release"]
            page+=f'<small><a href="{e(url)}">Native test - {e(native[i]["version"])}</a></small>'
    page+='</td></tr>'
page+="""</tbody></table></div><script>
const q=document.querySelector('#q'),s=document.querySelector('#s');
function filter(){let n=0;for(let row of document.querySelectorAll('tbody tr')){
row.hidden=!(row.textContent.toLowerCase().includes(q.value.toLowerCase())&&(!s.value||(s.value==='Included'?row.dataset.included==='1':row.dataset.status===s.value)));if(!row.hidden)n++}
document.querySelector('#count').textContent=n+' results'}q.oninput=s.onchange=filter;
</script></html>"""
(root/'docs/index.html').write_text(page,'utf8')
print(metrics)

