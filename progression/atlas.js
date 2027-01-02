const $=id=>document.getElementById(id)
const svgPaths={
  link:'M10 13a5 5 0 0 0 7 .1l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7-.1l-3 3a5 5 0 1 0 7 7l2-2',
  check:'M5 12l4 4L20 5',right:'M9 5l7 7-7 7',left:'M15 5l-7 7 7 7',down:'M6 9l6 6 6-6',
  close:'M6 6l12 12M6 18L18 6',search:'M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0M15 15l6 6',
  map:'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3ZM9 3v15M15 6v15',
  book:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5Q16 3 12 6v14',
  load:'M12 2v13m-5-5 5 5 5-5M4 15v5h16v-5',pin:'M6 3h12l-2 2v5l3 4v1H5v-1l3-4V5ZM12 15v7',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3',
  help:'M22 12a10 10 0 1 0-20 0 10 10 0 1 0 20 0M9 9a3 3 0 1 1 5 2.2Q12 12 12 14M12 17h.01',
  star:'M12 2l2.8 6.9 7.2 3.1-7.2 3.1L12 22l-2.8-6.9L2 12l7.2-3.1Z'
}
function icon(id){
  return '<i aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+svgPaths[id]+'"/></svg></i>'
}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon))
$('sigil').innerHTML=pixel('core')
const html=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c])
const chapters=JSON.parse($('catalog').textContent)
const goals=chapters.flatMap((chapter,c)=>chapter.nodes.map((g,i)=>Object.assign(g,{c,i})))
const live=goals.filter(g=>!g.gate)
const local=JSON.parse($('local-saves')?.textContent||'[]')
const prefix='infinity-atlas-v1/'
const known=Array.isArray
let ephemeral=false,alarm
function read(key,fallback){
  try{return JSON.parse(localStorage.getItem(key))??fallback}catch{return fallback}
}
function notice(text){
  clearTimeout(alarm)
  $('notice').textContent=text
  alarm=setTimeout(()=>$('notice').textContent='',3500)
}
function write(key,value){
  try{localStorage.setItem(key,JSON.stringify(value))}
  catch{if(!ephemeral)notice('Storage unavailable. Changes last until you close the page.');ephemeral=true}
}
function toggle(list,key){
  if(list.includes(key)) list.splice(list.indexOf(key),1)
  else list.push(key)
}
const snapshots=local.map(v=>({label:v.world+' · '+v.player,player:v.player,world:v.world,scope:'world/'+JSON.stringify([v.world,v.scope||v.player]),completed:v.completed,claims:v.claims}))
const profiles=[{label:'Personal journal',scope:'personal'},...snapshots]
const saved=read(prefix+'imports',[])
if(known(saved)) for(const file of saved){
  if(typeof file?.label==='string'&&typeof file.scope==='string'&&file.scope.startsWith('file/')&&known(file.completed)) profiles.push(file)
}
let profile,state,selected,journal=false,filter='Pinned'
const memory=new Map()
function activate(next,link){
  profile=next
  const old=read('infinity-expedition-2',{}),legacy=read('infinity-expedition-1',[])
  const current=memory.get(next.scope)||read(prefix+next.scope,{})
  if(next.scope==='personal'&&!known(current.manual)){
    current.manual=known(old.manual)?old.manual:live.filter(g=>Number.isInteger(g.legacy)&&legacy[g.legacy]===true).map(g=>g.id)
    if(known(old.imported))current.imported=old.imported
  }
  state={manual:[],pinned:[],steps:[],imported:[],packed:[]}
  for(const key of Object.keys(state)){
    if(known(current[key]))state[key]=current[key].filter(v=>typeof v==='string')
  }
  if(next.completed)state.imported=live.filter(g=>g.advancement&&next.completed.includes(g.advancement)).map(g=>g.id)
  state.imported=state.imported.filter(k=>live.some(g=>g.advancement&&g.id===k))
  selected=link||goals.find(g=>g.id===current.selected)||live.find(g=>!done(g))||goals[0]
  journal=false
  write(prefix+'scope',next.scope)
  render()
}
const imported=g=>state.imported.includes(g.id)
const done=g=>!g.gate&&(imported(g)||state.manual.includes(g.id))
const pinned=g=>state.pinned.includes(g.id)
function save(){
  state.selected=selected.id
  memory.set(profile.scope,state)
  write(prefix+profile.scope,state)
}
function progress(items){
  const possible=items.filter(g=>!g.gate).length,count=items.filter(done).length
  const percent=Math.round(count*100/possible)
  return {count,possible,percent,bar:'<span class="bar"><u style="width:'+percent+'%"></u></span>'}
}
function chapterRow(c){
  const a=chapters[c],p=progress(a.nodes)
  return '<button class="row" data-chapter="'+c+'" aria-current="'+(selected.c===c)+'">'+pixel(a.icon)+'<span class="name">'+html(a.name)+p.bar+'</span><em>'+p.count+'/'+p.possible+'</em></button>'
}
function linkedQuest(){
  return goals.find(g=>location.hash==='#quest/'+g.id)
}
function shareQuest(g){
  const url='https://allenplay7.github.io/horizon-infinity/atlas.html#quest/'+g.id
  dialog('Share quest','<p>Open <strong>'+html(g.title)+'</strong> in the public Atlas. This link contains only the quest ID. Your world, player and progress stay private.</p>'+
    '<label>Quest link<input readonly type="text" id="questLink"></label>'+
    '<button class="cta" id="copyLink">'+icon('link')+'Copy link</button><p id="copyState" role="status"></p>')
  const input=$('questLink'),status=$('copyState')
  input.value=url
  input.select()
  $('copyLink').onclick=async()=>{
    try{
      await navigator.clipboard.writeText(url)
      status.textContent='Copied quest link.'
    }catch{
      input.select()
      status.textContent='Copy the selected link using your device’s Copy command.'
    }
  }
}
function choose(g,detail=false){
  selected=g
  journal=false
  $('modal').close()
  render()
  if(matchMedia('(max-width:800px)').matches){
    if(detail)showDetails()
    else scrollTo(0,0)
  }else if(detail)focusSelection()
}
function focusSelection(){
  $('chart').querySelector('[aria-pressed="true"]').focus({preventScroll:true})
}
function showDetails(){
  $('details').focus({preventScroll:true})
  $('details').scrollIntoView({block:'start'})
}
function returnToMap(){
  if(journal)choose(selected)
  scrollTo(0,0)
  focusSelection()
}
function chapter(c){
  const route=chapters[(c+chapters.length)%chapters.length].nodes
  choose(route.find(g=>!done(g)&&!g.gate)||route[0])
}
function drawMap(){
  const c=selected.c,a=chapters[c]
  $('number').textContent='Chapter '+String(c+1).padStart(2,'0')
  $('title').textContent=a.name
  $('subtitle').textContent=a.subtitle
  const route=progress(a.nodes)
  const target=a.nodes.find(g=>!g.gate&&!done(g))
  const first=target?.id==='camp_kit'&&route.count===0
  $('chapterAction').hidden=!target
  if(target){
    $('openQuest').dataset.quest=target.id
    $('openQuest').innerHTML='<span>'+(first?'Start ':'Next · ')+html(target.title)+'</span>'+icon('right')
    $('chapterCount').textContent=route.count+' / '+route.possible+' done'
  }
  $('sky').style.filter='hue-rotate('+a.hue+'deg)'
  const coords=[[50,10],[24,34],[76,34],[24,60],[76,60],[50,84]]
  if(c===4)coords.splice(0,6,[50,10],[24,34],[76,34],[76,60],[24,60],[50,84])
  const paths=[],markers=[]
  a.nodes.forEach((g,i)=>{
    const [x,y]=coords[i]
    g.from.forEach(k=>{
      const [u,v]=coords[k],mid=(v+y)/2
      const path='M'+u+' '+v+'C'+u+' '+mid+' '+x+' '+mid+' '+x+' '+y
      paths.push('<path d="'+path+'"/><path d="'+path+'" class="thread '+(done(a.nodes[k])?'lit':'')+'"/>')
    })
    const badge=g.gate?'lock':done(g)?'check':pinned(g)?'pin':''
    const status=badge==='lock'?'Planned':badge==='check'?'Complete':badge==='pin'?'Pinned':'Open'
    markers.push('<button class="node '+(g.gate?'future':done(g)?'done':pinned(g)?'pinned':'')+'" style="left:'+x+'%;top:'+y+'%" data-quest="'+g.id+'" aria-pressed="'+(g===selected)+'" aria-label="'+html(g.title)+', '+status+'">'+
      '<strong></strong>'+pixel(g.icon)+(badge?'<span class="badge">'+icon(badge)+'</span>':'')+'<span class="label">'+html(g.title)+'</span></button>')
  })
  $('chart').innerHTML='<svg id="trails" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'+paths.join('')+'</svg>'+markers.join('')
}
const items={
  crafting_table:'crafting_table',stone_pickaxe:'stone_pickaxe',torch:'torch',iron_ingot:'iron_ingot',copper_ingot:'copper',redstone:'redstone',
  furnace:'furnace',hopper:'hopper',chest:'chest',craftingpad:'craftingpad',oak_drawer:'oak_drawer',wheat:'wheat',carrot:'carrot',potato:'potato',
  cutting_board:'cutting_board',cooking_pot:'cooking_pot',storage_controller:'storage_controller',simple_compacting_drawer:'simple_compacting_drawer',
  iron_furnace:'iron_furnace',cabbage_rolls:'cabbage_rolls',composter:'composter',
  vibration_chamber:'vibration_chamber',energy_cell:'energy_cell',heat_generator:'heat_generator',
  basic_universal_cable:'basic_universal_cable',basic_energy_cube:'basic_energy_cube',
  metallurgic_infuser:'metallurgic_infuser',alloy_infused:'alloy',enrichment_chamber:'enrichment_chamber',energized_smelter:'energized_smelter',
  drive:'drive',terminal:'terminal',item_storage_cell_1k:'item_storage_cell_1k',pattern_provider:'pattern_provider',
  molecular_assembler:'molecular_assembler',crafting_terminal:'crafting_terminal',pattern_encoding_terminal:'pattern_encoding_terminal',
  '1k_crafting_storage':'1k_crafting_storage','4k_crafting_storage':'4k_crafting_storage',
  item_storage_cell_16k:'item_storage_cell_16k',import_bus:'import_bus',engineering_processor:'engineering_processor',
  enchanting_table:'enchanting_table',lapis_lazuli:'crystal',
  quartz:'quartz',blaze_rod:'rod',dimensional_chest:'ender',dragon_breath:'potion',shulker_shell:'shard',
  electrolytic_separator:'gear',basic_chemical_tank:'water',computer_advanced:'computer_advanced',elevator_white:'elevator_white',
  netherite_ingot:'netherite_ingot',echo_shard:'echo_shard',nether_star:'nether_star',relay:'relay',
  infinity_core:'infinity_core',frontier_beacon_core:'frontier_beacon_core','ts.crafting_terminal':'ts.crafting_terminal'
}
const itemNames={drive:'ME Drive',terminal:'ME Terminal',oak_drawer:'Oak Drawer',oak_1:'Oak Drawer',quartz:'Nether Quartz',quartz_block:'Block of Quartz',craftingpad:'Crafting Pad', 'ts.crafting_terminal':'Crafting Terminal',computer_advanced:'Advanced Computer',ingot_uranium:'Uranium Ingot',alloy_infused:'Infused Alloy',ingot_osmium:'Osmium Ingot',ingot_steel:'Steel Ingot',elevator_white:'White Elevator',item_storage_cell_1k:'1k ME Item Storage Cell',item_storage_cell_16k:'16k ME Item Storage Cell',pattern_provider:'ME Pattern Provider',relay:'Resonance Relay',dragon_breath:"Dragon’s Breath",
  fluix_glass_cable:'Fluix ME Glass Cable',crafting_terminal:'ME Crafting Terminal',pattern_encoding_terminal:'ME Pattern Encoding Terminal',
  import_bus:'ME Import Bus','1k_crafting_storage':'1k Crafting Storage','4k_crafting_storage':'4k Crafting Storage',
  cell_component_1k:'1k ME Storage Component',cell_component_4k:'4k ME Storage Component',cell_component_16k:'16k ME Storage Component',
  semi_dark_monitor:'Illuminated Panel',controller:'XNet Controller',machine_frame:'RFTools Machine Frame',
  connector_blue:'Blue Connector',netcable_blue:'Blue Network Cable','ts.storage_terminal':'Storage Terminal',
  netherstar_shard:'Nether Star Shard',
  datura_seeds:'Demon’s Dream Seeds',golden_sacrificial_bowl:'Golden Ritual Bowl',
  chalk_white_impure:'Impure White Chalk',dictionary_of_spirits:'Dictionary of Spirits',brush:'Chalk Brush',
  book_of_binding_foliot:'Book of Binding: Foliot',book_of_binding_bound_foliot:'Book of Binding: Foliot (Bound)'}
// Older in-game labels remain searchable in the browser.
const aliases={oak_drawer:'Oak Kitchen Drawer'}
function itemName(key){
  return itemNames[key]||key.replaceAll('_',' ').replace(/\b[a-z]/g,c=>c.toUpperCase())
}
function item(key,g){
  const short=key.split(':')[1],min=g.counts[key].min
  return '<div class="item" title="'+html(key)+'">'+pixel(items[short]||g.icon)+html(itemName(short))+'<b>× '+min+'</b></div>'
}
const heading=t=>'<h3 class="eyebrow">'+t+'</h3>'
function craftPlan(recipe,runs){
  const counts=new Map()
  for(const key of recipe.grid)if(key)counts.set(key,(counts.get(key)||0)+runs)
  return {counts,made:recipe.yield*runs}
}
function craftsNeeded(recipe,needed){
  const runs=Math.ceil(needed/recipe.yield)
  return {runs,extra:runs*recipe.yield-needed}
}
function showRecipes(g,start=0,trail=[],guide=null,batches=new Map()){
  const group=g.recipes
  const sources={minecraft:'Minecraft',functionalstorage:'Functional Storage',storagedelight:'Storage Delight',
    craftingpad:'Crafting Pad',farmersdelight:'Farmer’s Delight',ironfurnaces:'Iron Furnaces',
    ae2:'Applied Energistics 2',mekanism:'Mekanism',mekanismgenerators:'Mekanism Generators',
    infinity_core:'Infinity Core',infinity_nexus_core:'Infinity Nexus Core',infinity_workshop_capstone:'Infinity Workshop Capstone',
    infinity_workshop:'Infinity Workshop',netherstarrecipe:'Nether Star Crafting',
    computercraft:'CC: Tweaked',toms_storage:'Tom’s Simple Storage',elevatorid:'Elevator Mod',mekanismtools:'Mekanism Tools',
    xnet:'XNet',rftoolsbase:'RFTools Base',occultism:'Occultism'}
  const art=id=>{
    const name=id.split(':')[1]
    return pixel(items[name]||name)
  }
  const label=id=>html(itemName(id.split(':')[1]))
  const parent=trail.at(-1)
  const backLabel=parent?parent.recipe.title:guide?.title||''
  const back=backLabel?'<button id="recipeBack">'+icon('left')+'Back to '+html(backLabel)+'</button>':''
  dialog('Crafting recipes',back+'<div id="recipeBar" role="group" aria-label="Choose a recipe">'+
    group.map((r,i)=>'<button type="button" data-recipe="'+i+'" aria-controls="recipeCard" aria-label="'+html(r.title)+'" title="'+html(r.title)+'">'+art(r.result)+'</button>').join('')+
    '<small id="recipeCount"></small></div><div id="recipeCard" aria-live="polite"></div>')
  if(parent)$('recipeBack').onclick=()=>showRecipes(parent.quest,parent.index,trail.slice(0,-1),guide,parent.batches)
  else if(guide)$('recipeBack').onclick=guide.open
  function draw(i){
    const r=group[i]
    const counts=craftPlan(r,1).counts
    const mod=r.provider||r.result.split(':')[0]
    $('recipeCount').textContent=(i+1)+' / '+group.length
    $('recipeBar').querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',j===i))
    const cells=r.grid.map((key,j)=>key?'<span data-cell="'+html(key)+'" title="'+label(key)+'" aria-label="Row '+(1+Math.floor(j/3))+', column '+(j%3+1)+', '+label(key)+'" role="img">'+art(key)+'</span>':'<span></span>')
    const ingredients=Array.from(counts,([key,count])=>'<button data-ingredient="'+html(key)+'" aria-pressed="false" title="Highlight '+label(key)+'">'+art(key)+'<span>'+label(key)+'</span><b>× '+count+'</b></button>')
    $('recipeCard').innerHTML='<h3>'+html(r.title)+'</h3><div class="recipeSource">'+html(sources[mod]||mod)+(r.shapeless?' · Any order':'')+'</div>'+
      '<div class="craftLine"><div class="craftGrid">'+cells.join('')+'</div>'+icon('right')+
      '<div class="craftResult" title="'+html(r.result)+'">'+art(r.result)+'<b>× '+r.yield+'</b></div></div>'+
      '<div class="craftBatch"><label for="craftRuns">Crafts</label><div><button id="fewer" aria-label="One fewer craft">−</button>'+
      '<input id="craftRuns" type="number" required min="1" inputmode="numeric" step="1" aria-describedby="craftTotal">'+
      '<button id="more" aria-label="One more craft">+</button></div><output id="craftTotal" for="craftRuns"></output></div>'+
      heading('Total ingredients · Tap to highlight')+'<div class="materials">'+ingredients.join('')+'</div><div id="ingredientRecipe"></div><p>'+html(r.note)+'</p>'
    const card=$('recipeCard'),field=$('craftRuns')
    const initial=batches.get(i)||1,limit=Math.max(9999,initial)
    field.max=limit
    const controls=Array.from(card.querySelectorAll('[data-ingredient]'))
    let active=null
    function updateLink(){
      const link=$('ingredientRecipe')
      link.replaceChildren()
      const target=active&&goals.find(q=>q.recipes?.some(recipe=>recipe.result===active))
      if(!target||active===r.result||trail.some(entry=>entry.recipe.result===active))return
      const index=target.recipes.findIndex(recipe=>recipe.result===active)
      const sub=target.recipes[index]
      const needed=counts.get(active)*batches.get(i)
      const {runs,extra}=craftsNeeded(sub,needed)
      link.innerHTML='<button>'+icon('book')+'<span>View '+html(sub.title)+' recipe<small>'+
        runs+' craft'+(runs===1?'':'s')+' for '+needed+(extra?' · '+extra+' spare':'')+'</small></span>'+icon('right')+'</button>'
      link.firstChild.onclick=()=>showRecipes(target,index,[...trail,{quest:g,index:i,recipe:r,batches}],guide,new Map([[index,runs]]))
    }
    function recalculate(runs,format=true){
      if(format)field.value=runs
      batches.set(i,runs)
      $('fewer').disabled=runs<=1
      $('more').disabled=runs>=limit
      const plan=craftPlan(r,runs)
      $('craftTotal').textContent='Makes '+plan.made
      for(const b of controls)b.querySelector('b').textContent='× '+plan.counts.get(b.dataset.ingredient)
      updateLink()
    }
    recalculate(initial)
    field.oninput=()=>{
      if(field.validity.valid&&Number.isInteger(field.valueAsNumber))recalculate(field.valueAsNumber,false)
    }
    field.onchange=field.onblur=()=>recalculate(batches.get(i))
    $('fewer').onclick=()=>recalculate(batches.get(i)-1)
    $('more').onclick=()=>recalculate(batches.get(i)+1)
    for(const b of controls)b.onclick=()=>{
      active=b.getAttribute('aria-pressed')==='false'?b.dataset.ingredient:null
      for(const button of controls)button.setAttribute('aria-pressed',button.dataset.ingredient===active)
      for(const cell of card.querySelectorAll('[data-cell]'))cell.classList.toggle('highlight',cell.dataset.cell===active)
      updateLink()
    }
    $('content').scrollTop=0
  }
  $('recipeBar').onclick=e=>{
    const b=e.target.closest('[data-recipe]')
    if(b)draw(Number(b.dataset.recipe))
  }
  draw(start)
  $('recipeBar').querySelector('[aria-pressed=true]').focus({preventScroll:true})
}
function claimCount(p){
  return Number.isInteger(p.claims)&&p.claims>=0&&p.claims<=2147483647?p.claims:null
}
function claimLabel(p){
  const n=claimCount(p)
  return n===null?'':n+' Lootr claim'+(n===1?'':'s')
}
function trailMeter(g){
  const tiers=chapters[g.c].nodes.filter(q=>q.claims)
  if(!tiers.length)return ''
  const n=claimCount(profile),earned=tiers.filter(imported)
  const next=tiers.find(t=>!imported(t))
  const target=next?.claims
  const mismatch=n!==null&&tiers.some(t=>imported(t)!==(n>=t.claims))
  const caption=mismatch?'Stats and awards differ. Refresh both files from the same save.':
    !next?'All five milestones earned.':n===null?'Load matching player stats for an exact count.':
    (target-n)+' more to reach '+target+' claim'+(target===1?'':'s')
  const total=n===null?earned.length+' / '+tiers.length+' awards':claimLabel(profile)
  const steps=tiers.map(t=>{
    const color=imported(t)?'earned':t===next?'next':''
    const label=t.title+(imported(t)?', earned':t===next?', next milestone':', unearned')
    return '<button class="'+color+'" data-quest="'+t.id+'" aria-current="'+(t===g)+'" aria-label="'+html(label)+'">'+
      pixel(t.icon)+'<b>'+t.claims+'</b></button>'
  })
  const last=earned.at(-1)?.claims||0
  const bar=n===null||mismatch||!next?'':'<span class="bar" aria-hidden="true"><u style="width:'+100*(n-last)/(target-last)+'%"></u></span>'
  return '<section id="trailMeter" aria-label="Treasure milestones"><div class="line"><small>Treasure trail</small><b>'+total+'</b></div>'+
    '<div class="tiers">'+steps.join('')+'</div>'+bar+'<div class="trailHint">'+caption+'</div></section>'
}
function detail(){
  const g=selected
  const status=g.gate?'Planned':imported(g)?'Complete in save':done(g)?'Marked complete':g.advancement?'In-game quest':'Field challenge'
  const requirement=g.items.length?heading('In your inventory')+g.items.map(k=>item(k,g)).join(''):
    heading(g.gate?'Availability':'Objective')+'<p>'+html(g.gate||g.manual||('Open '+g.claims+' personal Lootr '+(g.claims===1?'container.':'containers.')))+'</p>'
  const recipes=g.recipes?'<button id="recipes" aria-haspopup="dialog">'+pixel('crafting_table')+'Crafting recipes <b>'+g.recipes.length+'</b>'+icon('right')+'</button>':''
  const network=g.id==='routing_test'?'<button id="xnet" aria-haspopup="dialog">'+pixel('controller')+'XNet build guide'+icon('right')+'</button>':''
  const ritual=g.id==='arcane_network'?foliotCards():''
  const pinText=pinned(g)?'Unpin quest':'Pin quest'
  const steps=g.steps.map((s,i)=>'<label><input type="checkbox" data-step="'+i+'" '+(state.steps.includes(g.id+'/'+i)?'checked':'')+'><span>'+html(s)+'</span></label>').join('')
  const caution=g.caution?'<p class="caution">'+html(g.caution)+'</p>':''
  const extra=g.extra?'<details><summary>'+html(g.extra.title)+'</summary><ol>'+g.extra.steps.map(s=>'<li>'+html(s)+'</li>').join('')+'</ol></details>':''
  const reward=g.xp?'<span id="reward">'+pixel('core')+' +'+g.xp+' XP '+(imported(g)?'earned':'in game')+'</span>':''
  const forward=done(g)||g.gate
  const action=forward?(live.every(done)?'Review journal':'Next open quest'):'Mark complete'
  const caption=imported(g)?'Confirmed by your loaded save.':g.gate?'Excluded from completion.':done(g)?'Recorded in your journal.':'Journal only. Rewards come from play.'
  $('details').innerHTML='<div class="body"><button id="returnMap">'+icon('left')+html(chapters[g.c].name)+' · Map</button>'+
    '<div class="line"><small>'+icon(done(g)?'check':g.gate?'lock':'star')+status+'</small>'+
    '<button class="square" id="share" aria-label="Share quest" title="Share quest">'+icon('link')+'</button><button class="square" aria-label="'+pinText+'" title="'+pinText+'" id="pin" aria-pressed="'+pinned(g)+'">'+icon('pin')+'</button></div>'+
    '<h2>'+html(g.title)+'</h2><p>'+html(g.intro)+'</p>'+trailMeter(g)+reward+requirement+ritual+recipes+network+caution+heading(g.gate?'Preparation':'Walkthrough')+
    '<div class="steps">'+steps+'</div><details><summary>Field tip</summary><p>'+html(g.tip)+'</p></details>'+extra+
    '<button id="back">'+icon('map')+'Back to map</button></div><div class="foot"><button class="cta" id="complete">'+icon(forward?'right':'check')+action+'</button><p>'+caption+'</p>'+
    (state.manual.includes(g.id)&&!imported(g)?'<button id="undo" class="undo">Undo completion</button>':'')+'</div>'
  $('details').scrollTop=0
  $('share').onclick=()=>shareQuest(g)
  if(g.recipes)$('recipes').onclick=()=>showRecipes(g)
  if(network)$('xnet').onclick=()=>showNetwork()
  if(ritual)for(const id of Object.keys(foliotRituals)){
    $('foliot-'+id).onclick=()=>showFoliot(0,id)
  }
  $('returnMap').onclick=$('back').onclick=returnToMap
  $('pin').onclick=()=>{
    toggle(state.pinned,g.id)
    render()
    notice(pinned(g)?'Pinned to your journal':'Unpinned')
  }
  $('complete').onclick=()=>{
    if(forward){
      const index=goals.indexOf(g)
      const next=goals.slice(index+1).concat(goals.slice(0,index)).find(x=>!x.gate&&!done(x))
      if(next)choose(next,true)
      else openJournal('Complete')
    }else{
      state.manual.push(g.id)
      render()
      notice(g.title+' marked complete')
    }
  }
  if($('undo'))$('undo').onclick=()=>{toggle(state.manual,g.id);render()}
}
$('details').onchange=e=>{
  if(e.target.matches('[data-step]')){
    toggle(state.steps,selected.id+'/'+e.target.dataset.step)
    save()
  }
}
function result(g){
  return '<button data-quest="'+g.id+'" class="questRow">'+pixel(g.icon)+'<span>'+html(g.title)+'<em>'+html(chapters[g.c].name)+' · '+(g.gate?'Planned':imported(g)?'In save':done(g)?'Marked complete':g.xp?g.xp+' XP':g.advancement?'Lootr':'Challenge')+'</em></span>'+icon(done(g)?'check':pinned(g)?'pin':'right')+'</button>'
}
function openJournal(f=filter){
  filter=f
  journal=true
  render()
  if(matchMedia('(max-width:800px)').matches)scrollTo(0,0)
}
// Pinned milestones check what players carry, so one stack can cover several goals.
function packingList(){
  const needed=new Map()
  for(const g of live.filter(g=>pinned(g)&&!done(g))){
    for(const key of g.items){
      const row=needed.get(key)||{key,goals:[],count:0}
      row.count=Math.max(row.count,g.counts[key].min)
      row.goals.push(g)
      needed.set(key,row)
    }
  }
  if(!needed.size){
    const ideas=live.filter(g=>g.items.length&&!done(g)).slice(0,3)
    return ideas.length?'<p>Pin an unfinished item quest to start your packing list.</p>'+ideas.map(result).join(''):
      '<p>All your item quests are complete. Check the Open tab for other challenges.</p>'
  }
  const rows=Array.from(needed.values())
  const packed=rows.filter(x=>state.packed.includes(x.key)).length
  const cards=rows.map(({key,goals,count})=>{
    const short=key.split(':')[1],checked=state.packed.includes(key)
    const links=goals.map(g=>'<button data-quest="'+g.id+'">'+html(g.title)+icon('right')+'</button>').join('')
    return '<div class="supply"><label title="'+html(key)+'"><input type="checkbox" data-material="'+html(key)+'" '+(checked?'checked':'')+'>'+
      pixel(items[short]||goals[0].icon)+'<span>'+html(itemName(short))+'</span><b>× '+count+'</b></label><div>'+links+'</div></div>'
  })
  return '<div class="packTitle"><strong id="packedCount" role="status">'+packed+' of '+rows.length+' packed</strong>'+
    '<button class="undo" id="clearPacked" '+(state.packed.length?'':'disabled')+'>Uncheck all</button></div>'+
    '<p class="hint">Carry each quest’s items together. Shared items count once. These checks are personal notes.</p>'+
    '<div class="supplies">'+cards.join('')+'</div>'
}
function updatePacked(){
  const fields=[...$('journal').querySelectorAll('[data-material]')]
  const checked=fields.filter(el=>el.checked).length
  $('packedCount').textContent=checked+' of '+fields.length+' packed'
  $('clearPacked').disabled=state.packed.length===0
  save()
}
$('journal').onchange=e=>{
  if(!e.target.matches('[data-material]'))return
  toggle(state.packed,e.target.dataset.material)
  updatePacked()
}
$('journal').onclick=e=>{
  if(!e.target.closest('#clearPacked'))return
  for(const el of $('journal').querySelectorAll('[data-material]:checked'))el.checked=false
  state.packed=[]
  updatePacked()
}
function drawJournal(){
  const tabs={Pinned:pinned,Open:g=>!done(g)&&!g.gate,Complete:done,All:()=>true}
  const packing=filter==='Packing list'
  const visible=packing?[]:goals.filter(tabs[filter])
  const xp=live.reduce((n,g)=>n+(imported(g)?g.xp:0),0)
  const finished=live.every(done)
  const empty=filter==='Pinned'?'<div class="emptyPins">'+icon('pin')+'<h3>Keep a quest close</h3>'+
    '<p>Pin a quest to save it here and add its items to your packing list.</p>'+
    '<button data-filter="'+(finished?'Complete':'Open')+'">'+(finished?'Review completed quests':'Browse open quests')+icon('right')+'</button></div>':
    '<p>No quests in this view yet.</p>'
  $('journal').innerHTML='<small>'+live.filter(done).length+' / '+live.length+' complete · '+xp+' milestone XP</small><h2>Quest journal</h2><div class="filters">'+
    [...Object.keys(tabs),'Packing list'].map(t=>'<button aria-pressed="'+(filter===t)+'" data-filter="'+t+'">'+t+'</button>').join('')+'</div>'+
    (packing?packingList():visible.map(result).join('')||empty)
}
function render(){
  if(linkedQuest()&&linkedQuest()!==selected){
    // A saved journal's <base> points at the asset directory. Change only the document's hash.
    try{
      const target=new URL(location.href)
      target.hash='quest/'+selected.id
      history.replaceState(null,'',target.href)
    }catch{}
  }
  save()
  $('list').innerHTML=chapters.map((a,c)=>chapterRow(c)).join('')
  const p=progress(live)
  $('progress').innerHTML='<div class="line"><span>Overall progress</span><b>'+p.percent+'%</b></div>'+p.bar+'<p>'+p.count+' of '+p.possible+' quests complete</p>'
  $('profile').textContent=profile===profiles[0]?'Load progress':profile.label
  $('load').setAttribute('aria-label','Load progress')
  $('search').setAttribute('aria-label','Search quests')
  $('mapTab').setAttribute('aria-pressed',!journal)
  $('journalTab').setAttribute('aria-pressed',journal)
  $('map').hidden=journal
  $('journal').hidden=!journal
  if(journal)drawJournal()
  else drawMap()
  detail()
}
function dialog(title,body){
  $('modalTitle').textContent=title
  $('content').innerHTML=body
  $('modal').showModal()
  $('content').scrollTop=0
}
function search(){
  dialog('Find a quest','<input type="search" placeholder="Search quests, mods or items…" aria-label="Search terms" id="terms" autocomplete="off"><div id="results"></div>')
  $('terms').oninput=()=>{
    const query=$('terms').value.toLowerCase().trim()
    const text=query.split(/\s+/)
    const phrase=text.join(' ')
    const titles=[],phrases=[],words=[]
    for(const g of goals){
      const crafts=(g.recipes||[]).flatMap(r=>[r.title,r.result,r.note,...r.grid,...r.grid.filter(Boolean).map(k=>itemName(k.split(':')[1]))])
      if(g.id==='arcane_network')crafts.push(...foliotKeywords())
      const source=[...crafts,g.title,g.name,g.id,g.advancement,g.intro,g.tip,g.caution,g.manual,...g.items,...g.items.map(key=>itemName(key.split(':')[1])),...g.items.map(key=>aliases[key.split(':')[1]]),...g.steps,g.extra?.title,...(g.extra?.steps||[]),chapters[g.c].name].join(' ').toLowerCase()
      // An exact title wins, then a phrase like "gold dust", then words found separately.
      if(g.title.toLowerCase()===phrase)titles.push(g)
      else if(source.includes(phrase))phrases.push(g)
      else if(text.every(t=>source.includes(t)))words.push(g)
    }
    const found=titles.concat(phrases,words)
    $('results').innerHTML=found.map(result).join('')||'<p>No quests match that search.</p>'
  }
  $('terms').oninput()
  $('terms').onkeydown=e=>{
    if(e.key!=='Enter'||e.isComposing)return
    // Closing the search restores the last focused control. Never activate it with this same keystroke.
    e.preventDefault()
    $('results').querySelector('button')?.click()
  }
  $('terms').focus()
}
// Compare only awards actually present in two files. Checklists stay per journal.
function compareSaves(){
  const slots=profiles.filter(p=>known(p.completed))
  if(slots.length<2)return
  const goals=live.filter(g=>g.advancement)
  const options=slots.map((p,i)=>'<option value="'+i+'">'+html(p.player?p.player+' · '+p.world:p.label)+'</option>').join('')
  const player=(id,letter)=>'<div class="player"><label for="'+id+'"><b aria-hidden="true">'+letter+'</b> Player '+letter+'</label>'+
    '<div class="picker"><span aria-hidden="true" id="'+id+'Label"></span>'+icon('down')+
    '<select id="'+id+'">'+options+'</select></div><div id="'+id+'Score"></div></div>'
  let view='different'
  $('modal').close()
  dialog('Compare progress','<p>Only saved milestones and their XP count here. Select a quest to open it in <strong>'+html(profile.label)+'</strong>.</p>'+
    '<div class="players">'+player('leftPlayer','A')+player('rightPlayer','B')+'</div>'+
    '<div id="breakdown"></div><div class="visuallyHidden" id="summary" role="status"></div><div id="comparison"></div><button class="undo" id="returnLoad">Back to saved players</button>')
  const [a,b]=[$('leftPlayer'),$('rightPlayer')]
  a.selectedIndex=Math.max(slots.indexOf(profile),0)
  b.selectedIndex=a.selectedIndex===0?1:0
  function refresh(){
    const found=[a,b].map(el=>{
      const current=slots[el.selectedIndex]
      const credits=goals.filter(g=>current.completed.includes(g.advancement))
      const xp=credits.reduce((total,g)=>total+g.xp,0)
      $(el.id+'Label').innerHTML=current.player?html(current.player)+'<small>'+html(current.world)+'</small>':html(current.label)
      $(el.id+'Score').innerHTML='<strong>'+credits.length+' / '+goals.length+'</strong> · '+xp+' XP'+
        (claimLabel(current)?'<div class="playerClaims">'+claimLabel(current)+'</div>':'')
      return new Set(credits)
    })
    if(a.value===b.value){
      $('breakdown').innerHTML=''
      $('summary').textContent='Choose two different saves.'
      $('comparison').innerHTML='<p>Choose two different saves.</p>'
      return
    }
    const [first,second]=found
    const groups={
      different:goals.filter(g=>first.has(g)!==second.has(g)),
      shared:goals.filter(g=>first.has(g)&&second.has(g)),
      open:goals.filter(g=>!first.has(g)&&!second.has(g))
    }
    const names={different:'One player',shared:'Both',open:'Neither'}
    $('breakdown').innerHTML=Object.entries(groups).map(([key,group])=>
      '<button data-group="'+key+'" aria-pressed="'+(key===view)+'"><b>'+group.length+'</b>'+names[key]+'</button>').join('')
    $('summary').textContent=names[view]+' · '+groups[view].length+(groups[view].length===1?' milestone':' milestones')
    function badge(i,g){
      const earned=found[i].has(g),letter=i?'B':'A'
      return '<b aria-hidden="true" class="award '+(earned?'earned':'')+'">'+letter+(earned?icon('check'):' −')+
        '</b><span class="visuallyHidden">Player '+letter+(earned?' earned':' missing')+'</span>'
    }
    $('comparison').innerHTML=groups[view].map(g=>'<button class="questRow" data-quest="'+g.id+'">'+pixel(g.icon)+'<span>'+
      html(g.title)+'<em>'+html(chapters[g.c].name)+'</em></span>'+badge(0,g)+badge(1,g)+'</button>').join('')||
      '<p>'+(view==='different'?'Both saves have the same milestones.':view==='open'?'At least one player has each milestone.':'No shared milestones yet.')+'</p>'
  }
  a.onchange=b.onchange=refresh
  $('breakdown').onclick=e=>{
    const button=e.target.closest('[data-group]')
    if(!button)return
    view=button.dataset.group
    refresh()
    $('breakdown').querySelector('[aria-pressed=true]').focus({preventScroll:true})
  }
  $('returnLoad').onclick=()=>{$('modal').close();loadProgress()}
  refresh()
  a.focus({preventScroll:true})
}
async function readStats(file,stats){
  if(!stats)return null
  if(stats.name.toLowerCase()!==file.name.toLowerCase())throw Error('Choose matching filenames from advancements and stats.')
  if(stats.size>4194304)throw Error('Choose a stats file up to 4 MB.')
  const {stats:counters}=JSON.parse(await stats.text())||{}
  const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v)
  if(!object(counters))throw Error('Choose a player file from the stats folder.')
  const custom=counters['minecraft:custom']
  if(custom===undefined)return 0
  if(!object(custom))throw Error('Invalid custom statistics.')
  const n=custom['lootr:looted']
  if(n===undefined)return 0
  if(claimCount({claims:n})===null)throw Error('Invalid Lootr claim count.')
  return n
}
function loadProgress(){
  function savedCount(p){
    if(!known(p.completed))return 'Manual tracking'
    const n=live.filter(g=>g.advancement&&p.completed.includes(g.advancement)).length
    return n+' saved milestone'+(n===1?'':'s')+(claimLabel(p)?' · '+claimLabel(p):'')
  }
  dialog('Load progress','<p>Select a journal or load a player’s advancement file. Each journal keeps separate pins and checklists on this device.</p>'+
    (profiles.length>=3?'<button id="compare" class="cta">'+icon('book')+'Compare progress</button>':'')+
    profiles.map((p,i)=>'<button class="questRow" data-profile="'+i+'" aria-current="'+(p===profile)+'">'+icon(p===profile?'check':'book')+'<span>'+html(p.label)+'<em>'+savedCount(p)+'</em></span></button>').join('')+
    heading('Import a snapshot')+'<p>Choose a player JSON file in your world’s <code>players/advancements</code> folder. Give it the same journal name to refresh this player’s progress.</p>'+
    '<label>Journal name<input id="label" type="text" maxlength="64" placeholder="World and player"></label><label>Advancements file<input type="file" accept=".json,application/json" id="source"></label>'+
    '<label>Stats file (optional)<input type="file" accept=".json,application/json" id="statsFile"></label>'+
    '<p>For a Lootr count, add the same filename from <code>players/stats</code> in that world. Files stay on this device.</p><div role="alert" id="error"></div><button id="import" class="cta">Load file</button>'+
    (state.imported.length&&profile===profiles[0]?'<button id="clear" class="undo">Clear old log import</button>':''))
  if($('compare'))$('compare').onclick=compareSaves
  if($('clear'))$('clear').onclick=()=>{state.imported=[];render();$('modal').close()}
  $('import').onclick=async()=>{
    const loadButton=$('import')
    try{
      const file=$('source').files[0],stats=$('statsFile').files[0],label=$('label').value.trim()
      if(!label)throw Error('Name the journal first.')
      loadButton.disabled=true
      loadButton.textContent='Reading file…'
      if(!file||file.size>4194304)throw Error('Choose a player JSON file up to 4 MB.')
      const saved=JSON.parse(await file.text())
      if(!Number.isInteger(saved?.DataVersion)||saved.DataVersion<0||'stats' in saved)throw Error('Choose a player file from the advancements folder.')
      const claims=await readStats(file,stats)
      if(!$('modal').open||loadButton!==$('import'))return
      const completed=live.filter(g=>g.advancement&&saved[g.advancement]?.done===true).map(g=>g.advancement)
      const scope='file/'+label
      const prev=profiles.find(x=>x.scope===scope)
      const next=prev||{label,scope}
      next.completed=completed
      next.claims=claims
      if(!prev)profiles.push(next)
      write(prefix+'imports',profiles.filter(p=>p.scope.startsWith('file/')))
      $('modal').close()
      activate(next)
      notice('Loaded '+completed.length+' saved milestones')
    }catch(err){
      if(loadButton===$('import')&&$('error'))$('error').textContent=err instanceof SyntaxError?'Choose a valid JSON file.':err.message
    }finally{
      if(loadButton===$('import')){
        $('import').disabled=false
        $('import').textContent='Load file'
      }
    }
  }
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b)return
  const {quest,chapter:c,filter:f,profile:p}=b.dataset
  if(quest)choose(goals.find(g=>g.id===quest),true)
  if(c!==undefined)chapter(Number(c))
  if(f){
    openJournal(f)
    $('journal').scrollTop=0
    $('journal').querySelector('.filters [aria-pressed="true"]').focus({preventScroll:true})
  }
  if(p!==undefined){$('modal').close();activate(profiles[Number(p)])}
})
$('mapTab').onclick=()=>choose(selected)
$('journalTab').onclick=()=>openJournal()
$('prev').onclick=()=>chapter(selected.c-1)
$('next').onclick=()=>chapter(selected.c+1)
$('switch').onclick=()=>dialog('Chapters',chapters.map((a,c)=>chapterRow(c)).join('')+'<p>'+live.filter(done).length+' of '+live.length+' quests complete</p>')
$('dismiss').onclick=()=>$('modal').close()
$('search').onclick=search
$('load').onclick=loadProgress
$('info').onclick=()=>dialog('Using the atlas',
  '<p>Follow the dotted paths for a suggested order, or jump to any chapter. Pin item quests to build a packing list in your Journal. Check each item as you collect it.</p>'+
  '<p>Max has 36 automatic milestones worth up to 439 XP. For item goals, keep the whole list in your inventory at once. Lootr goals count personal claims and grant no XP.</p>'+
  '<p>There are 11 additional challenges you can mark yourself. The planned fission plant is outside the 47 playable goals.</p>'+
  '<p>Marking complete here only changes the journal. Load a player file to confirm actual milestones after playing. Compare progress with a second file to see which goals you share. XP totals show milestone rewards only.</p>'+
  '<p>In Crafting recipes, set Crafts to the number of times you want to make the recipe. The grid shows one craft. The ingredient totals cover the whole batch. Select an ingredient to see its recipe and any spares.</p>'+
  '<p>Press / to search. Use the arrows beside the title to browse chapters.</p><a href="quests.html">Open the classic Expedition log</a>')
document.addEventListener('keydown',e=>{
  if(e.key==='/'&&!$('modal').open){e.preventDefault();search()}
})
const initialLink=linkedQuest()
activate(profiles.find(p=>p.scope===read(prefix+'scope',null))||snapshots[0]||profiles[0],initialLink)
if(initialLink&&matchMedia('(max-width:800px)').matches)showDetails()
window.addEventListener('hashchange',()=>{
  const target=linkedQuest()
  if(target)choose(target,true)
})
