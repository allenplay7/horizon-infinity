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
    def test_unpacking_resets_hidden_materials_in_one_journal(self):
        source = (ROOT / "progression/atlas.js").read_text(encoding="utf8")
        body = source[source.index("function packingList()"):source.index("function drawJournal()")]
        script = r"""
const assert = require('node:assert/strict')
const state={packed:['hidden:item'],steps:['camp/0']}
const live=[{id:'camp',title:'Camp',items:['visible:item'],counts:{'visible:item':{min:1}}}]
const pinned=()=>true,done=()=>false,icon=()=>'',html=String,pixel=()=>'',itemName=String,items={}
let snapshot
const save=()=>{snapshot=structuredClone(state)}
const field={checked:false,dataset:{material:'visible:item'}}
const ui={clearPacked:{},packedCount:{},journal:{querySelectorAll:()=>[field]}}
const $=id=>ui[id]
""" + body + r"""
assert.doesNotMatch(packingList(),/id="clearPacked" disabled/)
updatePacked()
assert.equal(ui.clearPacked.disabled,false)
ui.journal.onclick({target:{closest:s=>s==='#clearPacked'}})
assert.deepEqual(snapshot,{packed:[],steps:['camp/0']})
assert.equal(ui.clearPacked.disabled,true)
assert.equal(ui.packedCount.textContent,'0 of 1 packed')
assert.match(packingList(),/id="clearPacked" disabled/)
"""
        subprocess.run(["node", "-"], input=script.encode(), check=True)

    def test_search_ranks_titles_and_ritual_phrases_before_scattered_words(self):
        source = (ROOT / "progression/atlas.js").read_text(encoding="utf8")
        ritual = (ROOT / "progression/atlas-foliot.js").read_text(encoding="utf8")
        search = source[source.index("function search()"):source.index("function compareSaves(")]
        items = source[source.index("const items="):source.index("function item(")]
        catalog = json.dumps(build_atlas.catalog(), ensure_ascii=True)
        script = "const chapters=" + catalog + "\n" + ritual + items + search + r"""
const assert=require('node:assert/strict')
const ids={}
const $=key=>ids[key]??={value:'',focus(){}}
const dialog=()=>{},result=g=>g.id+' '
const goals=chapters.flatMap((a,c)=>a.nodes.map(g=>Object.assign(g,{c})))
search()
function find(terms){
  $('terms').value=terms
  $('terms').oninput()
  return $('results').innerHTML.trim().split(' ')
}
assert.deepEqual(find(''),goals.map(g=>g.id))
for(const g of goals)assert.equal(find(g.title)[0],g.id,g.title)
for(const term of ['Foliot Crusher','Foliot Janitor','raw copper doubling','silver ingot crusher','MEKANISM  gold Dust']){
  assert.equal(find(term)[0],'arcane_network',term)
}
assert.ok(find('Mekanism gold dust').length>1,'Preserve matches with scattered words')
"""
        subprocess.run(["node", "-"], input=script.encode(), check=True)

    def test_journal_link_keeps_the_document_path_and_query(self):
        source = (ROOT / "progression/atlas.js").read_text(encoding="utf8")
        update = source[source.index("function render()"):source.index("  save()", source.index("function render()"))]
        script = update + "}" + r"""
const assert=require('node:assert/strict')
const selected={id:'arcane_network'}
let current={id:'camp_kit'}
const linkedQuest=()=>current
const location={}
let url
const history={replaceState(_,title,target){ url=new URL(target, 'file:///C:/Infinity/docs/').href }}
for(const path of ['file:///C:/Journals/My%20World.html','https://example.com/party.html?world=A']){
  location.href=path+'#quest/camp_kit'
  render()
  assert.equal(url,path+'#quest/arcane_network')
}
for(current of [undefined,selected]){
  url=undefined
  render()
  assert.equal(url,undefined)
}
"""
        subprocess.run(["node", "-"], input=script.encode(), check=True)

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
