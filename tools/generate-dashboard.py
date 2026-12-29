import argparse
import json,html
from pathlib import Path
from max_dashboard import render as render_max
from public_release import (
    ALTERNATIVES, LATER_PROFILE_EVIDENCE, harvest_packages, select, tested_profiles, verified_windows,
    world_candidates,
)

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description='Render the Horizon Infinity compatibility dashboard')
parser.add_argument('--edition', help='Select a registry edition for preview')
parser.add_argument('--output', type=Path, default=root/'docs/index.html')
args=parser.parse_args()
release=select(args.edition)
if release['preview'] and args.output.resolve()==(root/'docs/index.html').resolve():
    parser.error('An inactive edition requires a separate --output')
def read(p):return json.loads((root/p).read_bytes())
rows=read('database/compatibility.json')
ports=read('database/horizon-ports.json') | world_candidates()
original=read('database/atm10-original.json')
pins=release['pins']
sides=release['sides']
native=read('pack/native.lock.json')
native.update({k:v for k,v in read('pack/next-trials.json')['candidates'].items() if v['kind']=='native'})
tested=verified_windows(release)
total=len(rows)
metrics={'Identified':sum(bool(r['ports'] or r.get('local_adapter')) for r in rows),'ATM10 matches in this archive':sum(bool(set(r['ports'])&pins.keys()) for r in rows),'Tracker records with gameplay evidence':sum(r['status'] in ('Partial','Verified') for r in rows),'Parity verified':sum(r['status']=='Verified' for r in rows),'Missing':sum(r['status']=='Missing' for r in rows)}
e=lambda s:html.escape(str(s),quote=True)
repository = "https://github.com/allenplay7/horizon-infinity/blob/main/"
page="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Horizon Infinity · Compatibility</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1160px;padding:5vw 4vw;color:#e4eaf5;background:#101720;font:16px/1.55 system-ui}header,section,nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap}header{justify-content:space-between;color:#78e6cf;font:bold 12px monospace;letter-spacing:2px}h1{font-size:clamp(36px,6vw,70px);letter-spacing:-.05em;line-height:1;margin:44px 0 14px}a{color:#8adaca}p,small{color:#adc0d4}section{margin:32px 0}article{flex:1;min-width:144px;background:#1a2635;padding:16px;border-radius:10px}b{font-size:29px;display:block}small{display:block}nav{margin:32px 0 16px}input,select{background:#172432;color:white;border:1px solid #486075;border-radius:6px;padding:13px;font:inherit}input{flex:1;min-width:150px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:14px 8px;text-align:left;border-bottom:1px solid #2b3b4f;vertical-align:top}th{color:#95b1ca}td:first-child{width:36%}em{font-style:normal;color:#ffd078}strong{color:#71e1b2}div{overflow:auto}summary{cursor:pointer}li{padding:5px}
</style><header>INFINITY / FIELD GUIDE <a href="https://github.com/allenplay7/horizon-infinity">GITHUB ↗</a></header>
<h1>Horizon Infinity</h1>"""
if not release["preview"]:
    page += '<h2>Install a tested profile</h2><ul>'
    for name, client, server, setup, guide, receipt in tested_profiles():
        page += (f'<li><a href="{e(repository + guide)}">{e(name)}</a> · '
                 f'{client} client / {server} server archives · {e(setup)} · '
                 f'<a href="{e(repository + receipt)}">Test record</a></li>')
    page += '</ul>'
    if args.output.resolve() == (root / "docs/index.html").resolve():
        report = read("database/max-registry.json")["current"]
        (root / "docs/max.html").write_text(render_max(report), "utf8", newline="\n")
        page += ('<p><a href="max.html">Check Max 119 in Horizon Modpacks</a> · '
                 f'{report["matched"]} of {report["expected"]} exact packages in the public catalog.</p>')
    page += '<h2>ATM10 port tracker</h2>'
page+=f'<p><a href="atlas.html">Quest Atlas</a> · <a href="quests.html">Expedition log</a> · Unofficial · <a href="{e(original["source"])}">ATM10 {e(original["version"])}</a> · {total} projects · {len(ports)-len(world_candidates())} registry mods · {len(world_candidates())} world packs · Minecraft {e(release["game"])}</p><nav><a href="https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip">Download Outlands</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/setup.md">Install</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/outlands-multiplayer.md">Two-player results</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/ports/included.md">Included</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/ports/available.md">Available ports</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/ports/missing.md">Missing ports</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/limitations.md">Limitations</a> · <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/content.md">Data packs</a></nav><section>'
for title,n in metrics.items():page+=f'<article><small>{title}</small><b>{n}</b>{100*n/total:.1f}%</article>'
profile_label = 'Preview archive' if release['preview'] else 'Experimental archive'
page+=f'</section><strong>{profile_label} · {e(release["name"])} · {len(pins)} mods</strong><p>'
page+=('Windows smoke-test evidence matches this archive.' if tested else 'Windows smoke-test evidence for this archive is pending.')
if release['version']=='0.1.0-experimental.4':page+=' JEI timed out on one launch. Recipe lookup worked in a second fresh world and on a server.'
page += ' Highlighted ports are pinned in this archive. A candidate may cover only part of a Java mod. Functional alternatives provide similar features and can use different items or controls.'
if not release["preview"]:
    page += ' The install profiles above use their own pins.'
page += '</p>'
page+='<details><summary>Experimental archive contents</summary><ul>'
for i,v in pins.items():page+=f'<li>{e(ports[i]["name"])} · {e(v["version"])} · {e(sides[i]["side"])}</li>'
page+='</ul></details><details><summary>Optional Harvest trial packages</summary><p>These experimental packages are listed separately from this edition. <a href="https://github.com/allenplay7/horizon-infinity/blob/main/docs/harvest.md">Harvest setup and trial status</a></p><ul>'
for i,v in sorted(harvest_packages().items()):
    name=ports.get(i,{}).get('name') or i
    page+=f'<li><a href="{e(v["source"])}">{e(name)}</a> · {e(v["version"])} · {e(v["kind"])} · {e(v["side"])}</li>'
page+='</ul></details><nav><input id=q placeholder="Find a mod or port" aria-label="Find a mod or port"><select id=s aria-label="Filter"><option value="">All statuses</option><option>Included in archive</option><option>Functional alternatives</option>'
for status in sorted({r['status'] for r in rows}):page+='<option>'+e(status)+'</option>'
page+=f'</select><span id=count>{total} results</span></nav><div><table><thead><tr><th>Original project</th><th>Assessment</th><th>Horizon candidates</th></tr></thead><tbody>'
urls={r['projectID']:r['url'] for r in original['files']}
for r in rows:
    included=bool(set(r['ports'])&pins.keys())
    alternatives = ALTERNATIVES.get(r['slug'], set()).intersection(r['ports'])
    later = LATER_PROFILE_EVIDENCE.get(r["slug"])
    note = f'Earlier build check. {r["note"]}' if later and r["note"] else r["note"]
    page+=f'<tr data-status="{e(r["status"])}" data-included="{int(included)}" data-alternative="{int(bool(alternatives))}"><td><a href="{e(urls[r["projectID"]])}">{e(r["name"])}</a><small>#{r["projectID"]}</small></td><td>{e(r["status"])}<small>{e(note)}</small>'
    if later:
        result, guide = later
        page += f'<small>{e(result)} <a href="{e(repository + guide)}">Later test</a></small>'
    page += '</td><td>'
    for i in r['ports']:
        v=pins[i] if i in pins else ports[i]['versions'][0]
        tag='strong' if i in pins else 'span'
        page+=f'<{tag}>{e(i)} · {e(v["version"])}</{tag}><small>{e(v["game"])} / {e((v["api"] or "")[:16])}</small>'
        if i in alternatives:
            page += '<small><em>Functional alternative</em></small>'
        if i.startswith("datapack:"):
            page+=f'<small><a href="{e(v["source"])}">World pack release</a></small>'
        if i in native:
            url=native[i]["release"]
            page+=f'<small><a href="{e(url)}">Native test - {e(native[i]["version"])}</a></small>'
    if adapter := r.get("local_adapter"):
        guide = "https://github.com/allenplay7/horizon-infinity/blob/main/" + adapter["guide"]
        page+=f'<a href="{e(guide)}">{e(adapter["name"])}</a><small>{e(adapter["version"])} · {e(adapter["game"])} · Local only</small>'
    page+='</td></tr>'
page+="""</tbody></table></div><script>
const q=document.querySelector('#q'),s=document.querySelector('#s');
function filter(){
  let n=0;
  const query=q.value.toLowerCase().trim();
  for(const row of document.querySelectorAll('tbody tr')){
    const selected=s.value==='Included in archive' ? row.dataset.included==='1'
      : s.value==='Functional alternatives' ? row.dataset.alternative==='1'
      : !s.value || row.dataset.status===s.value;
    row.hidden=!selected || !row.textContent.toLowerCase().includes(query);
    if(!row.hidden)n++;
  }
  document.querySelector('#count').textContent=n+(n===1?' result':' results');
}
q.oninput=s.onchange=filter;
</script></html>"""
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(page,'utf8',newline='\n')
print(metrics)
