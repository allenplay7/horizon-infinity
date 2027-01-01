"""Exercise the small-screen path against every quest in the source catalog."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_atlas


@unittest.skipUnless(shutil.which("node"), "Requires Node to run the browser logic")
class AtlasNavigationTests(unittest.TestCase):
    def test_map_action_progress_and_empty_journal(self):
        source = (ROOT / "progression/atlas.js").read_text(encoding="utf8")
        functions = [
            source[source.index(start):source.index(end)] for start, end in (
                ("const imported=", "function save()"),
                ("function progress(", "function chapterRow("),
                ("function drawMap(", "const items="),
                ("function drawJournal(", "function render()"),
            )
        ]
        catalog = json.dumps(build_atlas.catalog(), ensure_ascii=True)
        script = "const chapters=" + catalog + "\n" + "\n".join(functions) + r"""
const assert=require('node:assert/strict')
const ids={}
const $=key=>ids[key]??={style:{},dataset:{}}
const icon=()=>'',pixel=()=>'',html=String,result=()=>assert.fail("Pinned list should be empty")
const state={imported:[],manual:[],pinned:[]}
const goals=chapters.flatMap((a,c)=>a.nodes.map(g=>Object.assign(g,{c})))
const live=goals.filter(g=>!g.gate)
let selected,filter='Pinned'
drawJournal()
assert.match($('journal').innerHTML,/data-filter="Open">Browse open quests/)
for(const c of chapters){
  const open=c.nodes.filter(g=>!g.gate)
  selected=c.nodes.at(-1)
  for(const [i,g] of open.entries()){
    drawMap()
    assert.equal($('chapterAction').hidden,false)
    assert.equal($('openQuest').dataset.quest,g.id)
    assert.equal($('chapterCount').textContent,i+' / '+open.length+' done')
    assert.ok($('openQuest').innerHTML.includes((g.id==='camp_kit'?'Start ':'Next · ')+g.title))
    state[g.advancement?'imported':'manual'].push(g.id)
  }
  drawMap()
  assert.equal($('chapterAction').hidden,true)
  assert.equal($('subtitle').textContent,c.subtitle)
}
drawJournal()
assert.match($('journal').innerHTML,/data-filter="Complete">Review completed quests/)
assert.ok(!state.manual.includes('closed_fuel_cycle'))
"""
        subprocess.run(["node", "-"], input=script.encode(), check=True)
