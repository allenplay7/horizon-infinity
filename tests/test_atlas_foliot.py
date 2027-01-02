"""Offline checks for the Foliot rituals, crafting recipes, and journal controls."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / "progression"


def run_foliot_script(checks):
    files = ["icons", "farm-icons", "machines", "arcane-icons", "foliot"]
    script = "\n".join((SRC / f"atlas-{key}.js").read_text(encoding="utf8") for key in files)
    subprocess.run(["node", "-"], input=(script + "\n" + checks).encode(), check=True)


class FoliotGuideTests(unittest.TestCase):
    def test_layout_matches_summon_foliot_with_four_nearby_offerings(self):
        script = (SRC / "atlas-foliot.js").read_text(encoding="utf8")
        rows = re.findall(r"^  '([.WCGTHDB]{9})'", script, re.MULTILINE)
        self.assertEqual(len(rows), 9)
        pieces = {(x - 4, z - 4): c for z, row in enumerate(rows)
                  for x, c in enumerate(row) if c != "."}
        self.assertEqual(len(pieces), 33)
        self.assertEqual(pieces.pop((0, 0)), "G")
        for x in (-1, 1):
            for z in (-1, 1):
                self.assertEqual(pieces.pop((x, z)), "C")
        for point, offering in {(0, -4): "B", (-4, 0): "T", (4, 0): "D", (0, 4): "H"}.items():
            self.assertEqual(pieces.pop(point), offering)
        marks = {(x, z) for x in range(-3, 4) for z in range(-3, 4)
                 if (x or z) and (x * z == 0 or abs(x) + abs(z) == 4)}
        self.assertEqual(pieces, {pt: "W" for pt in marks})

    def test_exact_ingredients_and_yields(self):
        entries = json.loads((SRC / "atlas-recipes.json").read_bytes())["arcane_network"]
        self.assertEqual(len(entries), 7)
        self.assertEqual([r["yield"] for r in entries], [1] * 7)
        def item(key):
            return "occultism:" + key
        def shaped(name, pattern, **keys):
            r, = [r for r in entries if r["result"] == item(name)]
            self.assertFalse(r.get("shapeless"))
            self.assertEqual(r["grid"], [keys.get(c) for c in pattern])
        def shapeless(name, *ingredients):
            r, = [r for r in entries if r["result"] == item(name)]
            self.assertTrue(r["shapeless"])
            self.assertCountEqual(filter(None, r["grid"]), ingredients)

        shapeless("dictionary_of_spirits", item("datura_seeds"), "minecraft:book")
        shaped("sacrificial_bowl", "o oooo   ", o=item("otherstone"))
        shaped("golden_sacrificial_bowl", "ggggbgggg", g="minecraft:gold_ingot", b=item("sacrificial_bowl"))
        shaped("chalk_white_impure", "ba ba ba ", b=item("burnt_otherstone"), a=item("otherworld_ashes"))
        shaped("brush", "pppwws   ", p="minecraft:oak_planks", w="minecraft:white_wool", s="minecraft:string")
        shaped("book_of_binding_foliot", "idfdtd d ", i=item("purified_ink"), d="minecraft:blue_dye",
               f=item("awakened_feather"), t=item("taboo_book"))
        shapeless("book_of_binding_bound_foliot", item("book_of_binding_foliot"), item("dictionary_of_spirits"))

    @unittest.skipUnless(shutil.which("node"), "Node.js required for offline JS checks")
    def test_all_layout_and_crafting_sprites_render(self):
        entries = json.loads((SRC / "atlas-recipes.json").read_bytes())["arcane_network"]
        ids = sorted({v.split(":")[1] for entry in entries for v in [entry["result"], *entry["grid"]] if v})
        run_foliot_script("const ids=" + json.dumps(ids) + """
const assert = require('node:assert/strict')
const ritualIcons = Object.values(foliotRituals).flatMap(ritual => [
  ritual.icon, ...Object.values(ritual.offerings).map(([sprite]) => sprite),
])
const layoutIcons = Object.values(foliotTiles).map(([sprite]) => sprite)
for (const name of [...ids, ...layoutIcons, ...ritualIcons]) {
  const svg=pixel(name)
  if(!svg.includes('<path')||svg.includes('undefined'))throw Error(name)
}
assert.equal(foliotRituals.crusher.offerings.H[0], 'silver_ingot')
assert.equal(sprites.silver_ingot.length, 16)
assert.ok(sprites.silver_ingot.every(row => row.length === 16))
assert.notEqual(pixel('silver_ingot'), pixel('iron_ingot'))
assert.notEqual(pixel('silver_ingot'), pixel('ingot'))
""")


@unittest.skipUnless(shutil.which("node"), "Node.js required for offline JS checks")
class FoliotBrowserContractTests(unittest.TestCase):
    @staticmethod
    def run_guide(checks):
        recipes = json.loads((SRC / "atlas-recipes.json").read_bytes())
        fixture = r"""
const assert = require('node:assert/strict')
const content = {scrollTop: 0}
let elements, dialogTitle, focused, saved, recipeView
let state = {steps: [], manual: []}
const $ = id => elements.get(id)
const save = () => { saved = structuredClone(state) }
const icon = () => ''
const itemName = name => name
function toggle(values, key) {
  const index = values.indexOf(key)
  if (index === -1) values.push(key)
  else values.splice(index, 1)
}

// Mount just the markup and element methods the ritual controller uses.
function parseButtons(markup) {
  return Array.from(markup.matchAll(/<button\b([^>]*)>([\s\S]*?)<\/button>/g), ([, attributes, body]) => {
    const attrs = Object.fromEntries(Array.from(attributes.matchAll(/([\w-]+)="([^"]*)"/g),
      ([, name, value]) => [name, value]))
    const dataset = Object.fromEntries(Object.entries(attrs)
      .filter(([name]) => name.startsWith('data-')).map(([name, value]) => [name.slice(5), value]))
    const marker = {textContent: ''}
    const classes = new Set()
    return {
      attrs, dataset, body, disabled: false, classes,
      setAttribute(name, value) { attrs[name] = String(value) },
      classList: {toggle(name, on) { if (on) classes.add(name); else classes.delete(name) }},
      querySelector(selector) { assert.equal(selector, 'b'); return marker },
      focus(options) { focused = {button: this, options}; this.onfocus?.() },
      click() { if (!this.disabled) this.onclick() },
    }
  })
}
function findButtons(buttons, selector) {
  if (selector === 'button') return buttons
  const match = /^\[data-(\w+)(?:="([^"]+)")?\]$/.exec(selector)
  assert.ok(match, selector)
  const [, name, value] = match
  return buttons.filter(button => name in button.dataset && (value === undefined || button.dataset[name] === value))
}
function dialog(title, markup) {
  dialogTitle = title
  content.scrollTop = 0
  focused = null
  const controls = parseButtons(markup)
  const meter = {style: {}}
  let textButtons = []
  const riteText = {
    get innerHTML() { return this.markup },
    set innerHTML(value) {
      this.markup = value
      textButtons = parseButtons(value)
      const amount = value.match(/<input id="oreCount"[^>]+value="(\d+)"/)
      if (amount) {
        elements.set('oreCount', {value: amount[1], setAttribute(k, v) { this[k] = String(v) }})
        elements.set('oreYield', {})
      }
      elements.set('riteNext', textButtons.find(button => button.attrs.id === 'riteNext'))
    },
    querySelectorAll(selector) { return findButtons(textButtons, selector) },
  }
  const ritual = {
    querySelectorAll(selector) { return findButtons([...controls, ...textButtons], selector) },
    querySelector(selector) {
      if(selector === '[id="riteShare"]')return $('riteShare')
      return selector === '.riteMeter span' ? meter : this.querySelectorAll(selector)[0]
    },
  }
  elements = new Map(controls.filter(button => button.attrs.id).map(button => [button.attrs.id, button]))
  elements.set('content', content)
  elements.set('ritual', ritual)
  elements.set('riteText', riteText)
  elements.set('circle', {querySelectorAll: selector => findButtons(controls.filter(b => b.dataset.position), selector)})
  elements.set('riteTeam', {})
  elements.set('riteTask', {})
  elements.set('riteReadout', {})
  elements.set('riteCount', {})
  for (const key of ['riteCenter','riteHint','riteSite','riteCoords','riteX','riteY','riteZ'])elements.set(key,{})
}
function showRecipes(quest, index, trail, guide) {
  recipeView = {recipe: quest.recipes[index], trail, guide}
  dialog('Crafting recipes', '')
}
const button = (name, value) => $('ritual').querySelector(`[data-${name}="${value}"]`)
const pressed = control => control.attrs['aria-pressed'] === 'true'
const count = () => $('riteCount').textContent
const positions = () => $('circle').querySelectorAll('button')
const legacyMarks = () => positions().map(tile => 'foliot/v1/' + tile.dataset.position)
"""
        goals = json.dumps([{"id": quest, "recipes": entries} for quest, entries in recipes.items()])
        run_foliot_script(fixture + "\nconst goals = " + goals + "\n" + checks)

    def test_existing_janitor_journal_and_layout_controls(self):
        self.run_guide("""
state.steps = ['arcane_network/0', 'foliot/v1/4', 'foliot/v1/40']
showFoliot()
assert.equal(dialogTitle, 'Foliot Janitor')
assert.ok(pressed(button('summon', 'janitor')))
assert.ok(pressed(button('phase', 1)))
assert.equal(positions().length, 33)
assert.equal(count(), '2 / 33 marked')
assert.ok(pressed(button('position', 4)))
assert.ok(pressed(button('position', 40)))
assert.ok(button('position', 4).classes.has('muted'))
assert.match(button('position', 4).attrs['aria-label'], /Chalk Brush · 4 north/)
button('phase', 0).click()
assert.match($('riteText').innerHTML, /Kindle Spirit Fire/)
$('riteNext').click()
assert.equal(focused.button, button('phase', 1))
button('batch', 'W').click()
button('batch', 'C').click()
assert.equal(count(), '30 / 33 marked')
assert.equal(button('batch', 'W').querySelector('b').textContent, '24 / 24')
button('position', 12).click()
assert.equal(button('batch', 'W').querySelector('b').textContent, '23 / 24')
assert.match($('riteReadout').textContent, /Cleared · Chalk mark/)
button('position', 12).click()
$('riteNext').click()
assert.equal(focused.button, button('phase', 2))
assert.deepEqual(positions().filter(tile => 'BTDH'.includes(tile.dataset.piece))
  .map(tile => tile.attrs['aria-label']), [
  'Bowl with Chalk Brush · 4 north', 'Bowl with Chest · 4 west',
  'Bowl with Dispenser · 4 east', 'Bowl with Hopper · 4 south',
])
for (const offering of ['T', 'D', 'H']) button('batch', offering).click()
assert.equal(count(), '33 / 33 marked · Layout checked')
assert.ok(positions().every(pressed))
assert.equal($('ritual').querySelector('.riteMeter span').style.width, '100%')
assert.deepEqual(saved.steps, state.steps)
button('book', 'hopper').click()
assert.equal(recipeView.recipe.result, 'minecraft:hopper')
recipeView.guide.open()
assert.ok(pressed(button('phase', 2)))
$('riteNext').click()
assert.match($('riteText').innerHTML, /Set Base Location/)
assert.match($('riteText').innerHTML, /Set Deposit/)
""")

    def test_builder_and_summoner_follow_the_step_without_changing_progress(self):
        self.run_guide("""
const before = structuredClone(state)
showFoliot(0, 'crusher')
assert.equal($('riteTeam').open, false)
assert.ok(pressed(button('duty', 'summoner')))
assert.match($('riteTask').textContent, /Book of Binding/)
$('riteTeam').open = true
button('duty', 'builder').click()
assert.match($('riteTask').textContent, /25 Otherstone/)
button('phase', 1).click()
assert.match($('riteTask').textContent, /empty for the summoner/)
button('phase', 2).click()
assert.match($('riteTask').textContent, /Iron Ingot, Gold Ingot, Copper Ingot and Silver Ingot/)
button('book', 'sacrificial_bowl').click()
elements.clear()
recipeView.guide.open()
assert.equal($('riteTeam').open, true)
assert.ok(pressed(button('duty', 'builder')))
button('summon', 'janitor').click()
assert.match($('riteTask').textContent, /Chalk Brush, Chest, Dispenser and Hopper/)
button('duty', 'summoner').click()
assert.match($('riteTask').textContent, /all four offerings in yourself/)
assert.match($('riteTask').textContent, /empty hand.*then put it back/)
assert.match(foliotKeywords().join(' '), /Co-op summoner/)
button('phase', 3).click()
assert.match($('riteTask').textContent, /Book of Calling/)
button('summon', 'crusher').click()
assert.match($('riteTask').textContent, /without a calling book/)
button('duty', 'builder').click()
assert.match($('riteTask').textContent, /two iron dust/)
assert.deepEqual(state, before)
""")

    def test_shared_layout_and_separate_offerings_survive_journal_switches(self):
        self.run_guide("""
showFoliot(2)
state = {steps: ['arcane_network/0', ...legacyMarks()], manual: ['arcane_network']}
showFoliot(2)
assert.equal(count(), '33 / 33 marked · Layout checked')
button('summon', 'crusher').click()
assert.equal(dialogTitle, 'Foliot Crusher')
assert.equal(count(), '29 / 33 marked')
assert.deepEqual(positions().filter(tile => !pressed(tile)).map(tile => tile.attrs['aria-label']), [
  'Bowl with Iron Ingot · 4 north', 'Bowl with Gold Ingot · 4 west',
  'Bowl with Copper Ingot · 4 east', 'Bowl with Silver Ingot · 4 south',
])
assert.ok(button('position', 76).body.includes(pixel('silver_ingot')))
button('position', 76).click()
assert.equal(count(), '30 / 33 marked')
button('summon', 'janitor').click()
assert.equal(count(), '33 / 33 marked · Layout checked')
button('summon', 'crusher').click()
assert.ok(pressed(button('position', 76)))
for (const offering of ['B', 'T', 'D']) button('batch', offering).click()
assert.equal(count(), '33 / 33 marked · Layout checked')

const firstJournal = saved
state = {steps: [], manual: []}
showFoliot(2, 'crusher')
assert.equal(count(), '0 / 33 marked')
assert.ok($('riteReset').disabled)
state = structuredClone(firstJournal)
showFoliot(2, 'crusher')
assert.equal(count(), '33 / 33 marked · Layout checked')
$('riteReset').click()
assert.equal($('riteReset').textContent, 'Confirm reset')
assert.equal(count(), '33 / 33 marked · Layout checked')
$('riteReset').click()
assert.equal(count(), '0 / 33 marked')
assert.ok($('riteReset').disabled)
button('summon', 'janitor').click()
assert.equal(count(), '4 / 33 marked')
assert.deepEqual(state.steps, ['arcane_network/0', 'foliot/v1/4', 'foliot/v1/36', 'foliot/v1/44', 'foliot/v1/76', 'foliot/v2/shared'])
assert.deepEqual(state.manual, ['arcane_network'])
""")

    def test_two_sites_keep_marks_offerings_and_centers_across_reuse_and_reset(self):
        self.run_guide("""
function setCenter(...values){
  ;['X','Y','Z'].forEach((axis,i)=>$('rite'+axis).value=values[i])
  $('riteCoords').onsubmit({preventDefault(){}})
}
showFoliot()
setCenter('-23','110','-52')
button('batch','W').click()
button('position',40).click()
assert.match(button('position',4).attrs['aria-label'],/4 north · -23 110 -56/)
assert.match(button('position',36).attrs.title,/4 west · -27 110 -52/)
assert.match(button('position',44).attrs.title,/4 east · -19 110 -52/)
assert.match(button('position',76).attrs.title,/4 south · -23 110 -48/)
button('summon','crusher').click()
assert.equal(count(),'0 / 33 marked')
assert.ok(!pressed($('riteShare')))
assert.equal($('riteX').value,'')
setCenter('0','-12','0')
button('batch','C').click()
button('position',4).click()
assert.equal(count(),'5 / 33 marked')
assert.match($('riteReadout').textContent,/0 -12 -4/)
$('riteShare').click()
assert.ok(pressed($('riteShare')))
assert.equal(count(),'26 / 33 marked')
assert.equal($('riteX').value,'-23')
setCenter('100','65','42')
$('riteShare').click()
assert.equal(count(),'5 / 33 marked')
assert.equal($('riteX').value,'0')
state=structuredClone(saved)
showFoliot(1,'crusher')
assert.equal(count(),'5 / 33 marked')
assert.equal($('riteY').value,'-12')
$('riteReset').click()
$('riteReset').click()
assert.equal(count(),'0 / 33 marked')
assert.equal($('riteY').value,'-12')
$('riteClear').click()
assert.equal($('riteY').value,'')
button('summon','janitor').click()
assert.equal(count(),'25 / 33 marked')
assert.equal($('riteX').value,'100')
assert.equal(button('position',40).attrs.title,'Golden bowl · Center · 100 65 42')
assert.deepEqual(state.manual,[])
""")

    def test_bad_coordinates_never_replace_a_saved_center_or_turn_into_markup(self):
        self.run_guide("""
state.steps=['foliot/v2/center/janitor/<b>x</b> 100 20']
showFoliot()
assert.equal($('riteX').value,'')
assert.equal(button('position',40).attrs.title,'Golden bowl · Center')
assert.deepEqual(foliotCenter(['-29999995','0','29999995']),[-29999995,0,29999995])
for(const value of ['','-29999996','29999996','-1.5','1e2','0x01','<img>']){
  $('riteX').value=value
  $('riteY').value='100'
  $('riteZ').value='3'
  $('riteCoords').onsubmit({preventDefault(){}})
  assert.equal(saved,undefined)
  assert.match($('riteHint').textContent,/integers/)
  assert.equal(button('position',40).attrs.title,'Golden bowl · Center')
}
""")

    def test_switch_and_recipe_return_restore_step_scroll_and_focus(self):
        self.run_guide(r"""
showFoliot(2)
content.scrollTop = 120
button('summon', 'crusher').click()
const choice = button('summon', 'crusher')
assert.equal(choice.attrs.type, 'button')
assert.equal(choice.attrs['aria-controls'], 'circle riteText')
assert.ok(pressed(choice))
assert.ok(!pressed(button('summon', 'janitor')))
assert.deepEqual(focused, {button: choice, options: {preventScroll: true}})
assert.ok(pressed(button('phase', 2)))
assert.equal(content.scrollTop, 120)
$('riteNext').click()
assert.match($('riteText').innerHTML, /Call the Crusher/)
assert.match($('riteText').innerHTML, /fresh Foliot book/)
assert.match($('riteText').innerHTML, /one raw piece at a time/)
assert.match($('riteText').innerHTML, /Mekanism dust/)
button('metal', 'copper').click()
button('adjust', 1).click()

const recipe = 'book_of_binding_bound_foliot'
content.scrollTop = 220
button('book', recipe).click()
assert.equal(dialogTitle, 'Crafting recipes')
assert.equal(recipeView.recipe.result, 'occultism:' + recipe)
assert.deepEqual(recipeView.trail, [])
assert.equal(recipeView.guide.title, 'Foliot Crusher')
recipeView.guide.open()
assert.equal(dialogTitle, 'Foliot Crusher')
assert.ok(pressed(button('summon', 'crusher')))
assert.ok(pressed(button('phase', 3)))
assert.equal(content.scrollTop, 220)
assert.equal(Number($('oreCount').value), 2)
assert.ok(pressed(button('metal', 'copper')))
assert.deepEqual(focused, {button: button('book', recipe), options: {preventScroll: true}})
""")

    def test_crusher_calculates_only_the_played_metals_and_rejects_invalid_counts(self):
        played = json.loads((SRC.parent / "tests/max-foliot-crusher.json").read_bytes())
        cases = [dict(metal=b["input"].split("raw_")[1], amount=b["ingots"]) for b in played["batches"][:3]]
        self.run_guide("const cases = " + json.dumps(cases) + r"""
showFoliot(3, 'crusher')
assert.deepEqual(Object.keys(crusherMetals), cases.map(row => row.metal))
const amount = $('oreCount')
assert.ok(button('adjust', -1).disabled)
for (const row of cases) {
  button('metal', row.metal).click()
  for (const n of [1, 8, 64]) {
    amount.value = String(n)
    amount.oninput()
    const expected = n * row.amount
    const html = $('oreYield').innerHTML
    assert.ok(html.includes(pixel('raw_' + row.metal) + '<b>' + n + '</b>Raw'))
    assert.ok(html.includes(pixel('dust_' + row.metal) + '<b>' + expected + '</b>Dust'))
    assert.ok(html.includes(pixel(crusherMetals[row.metal]) + '<b>' + expected + '</b>Ingots'))
    assert.equal(button('adjust', 1).disabled, n === 64)
    assert.equal(button('adjust', -1).disabled, n === 1)
  }
}
for (const value of ['', '0', '-2', '65', '1.5', 'NaN']) {
  amount.value = value
  amount.oninput()
  assert.equal(amount['aria-invalid'], 'true')
  assert.match($('oreYield').textContent, /whole number/)
  assert.ok(button('adjust', 1).disabled && button('adjust', -1).disabled)
}
amount.value = '9'
amount.oninput()
button('adjust', -1).click()
assert.equal(Number(amount.value), 8)
assert.equal(amount['aria-invalid'], 'false')
assert.deepEqual(state, {steps: [], manual: []})
assert.equal(saved, undefined)
""")
