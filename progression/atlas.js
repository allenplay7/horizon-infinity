const $=id=>document.getElementById(id)
const svgPaths={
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
const snapshots=local.map(v=>({label:v.world+' · '+v.player,scope:'world/'+JSON.stringify([v.world,v.player]),completed:v.completed}))
const profiles=[{label:'Personal journal',scope:'personal'},...snapshots]
const saved=read(prefix+'imports',[])
if(known(saved)) for(const file of saved){
  if(typeof file?.label==='string'&&typeof file.scope==='string'&&file.scope.startsWith('file/')&&known(file.completed)) profiles.push(file)
}
let profile,state,selected,journal=false,filter='Pinned'
const memory=new Map()
function activate(next){
  profile=next
  const old=read('infinity-expedition-2',{}),legacy=read('infinity-expedition-1',[])
  const current=memory.get(next.scope)||read(prefix+next.scope,{})
  if(next.scope==='personal'&&!known(current.manual)){
    current.manual=known(old.manual)?old.manual:live.filter(g=>Number.isInteger(g.legacy)&&legacy[g.legacy]===true).map(g=>g.id)
    if(known(old.imported))current.imported=old.imported
  }
  state={manual:[],pinned:[],steps:[],imported:[]}
  for(const key of Object.keys(state)){
    if(known(current[key]))state[key]=current[key].filter(v=>typeof v==='string')
  }
  if(next.completed)state.imported=live.filter(g=>g.advancement&&next.completed.includes(g.advancement)).map(g=>g.id)
  state.imported=state.imported.filter(k=>live.some(g=>g.advancement&&g.id===k))
  selected=goals.find(g=>g.id===current.selected)||live.find(g=>!done(g))||goals[0]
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
function choose(g,detail=false){
  selected=g
  journal=false
  $('modal').close()
  render()
  if(matchMedia('(max-width:800px)').matches){
    if(detail)$('details').scrollIntoView({block:'start'})
    else scrollTo(0,0)
  }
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
  crafting_table:'bench',stone_pickaxe:'pick',torch:'torch',iron_ingot:'ingot',copper_ingot:'copper',redstone:'redstone',
  furnace:'furnace',hopper:'hopper',chest:'chest',craftingpad:'bench',oak_drawer:'crate',wheat:'wheat',carrot:'leaf',potato:'bread',
  cutting_board:'bench',cooking_pot:'pot',storage_controller:'terminal',simple_compacting_drawer:'crate',
  vibration_chamber:'gear',energy_cell:'bolt',heat_generator:'fire',basic_universal_cable:'circuit',basic_energy_cube:'bolt',
  metallurgic_infuser:'furnace',alloy_infused:'alloy',enrichment_chamber:'gear',energized_smelter:'furnace',
  drive:'drive',terminal:'terminal',item_storage_cell_1k:'chip',pattern_provider:'terminal',molecular_assembler:'gear',
  '1k_crafting_storage':'drive',item_storage_cell_16k:'chip',enchanting_table:'book',lapis_lazuli:'crystal',
  quartz:'crystal',blaze_rod:'rod',dimensional_chest:'ender',dragon_breath:'potion',shulker_shell:'shard',
  electrolytic_separator:'gear',basic_chemical_tank:'water',computer_advanced:'terminal',elevator_white:'gear',
  netherite_ingot:'ingot',engineering_processor:'chip',echo_shard:'shard',nether_star:'core'
}
const itemNames={drive:'ME Drive',terminal:'ME Terminal',oak_drawer:'Oak Kitchen Drawer',craftingpad:'Crafting Pad', 'ts.crafting_terminal':'Crafting Terminal',computer_advanced:'Advanced Computer',ingot_uranium:'Uranium Ingot',alloy_infused:'Infused Alloy',elevator_white:'White Elevator',item_storage_cell_1k:'1k Item Storage Cell',item_storage_cell_16k:'16k Item Storage Cell',relay:'Resonance Relay',dragon_breath:"Dragon’s Breath"}
function itemName(key){
  return itemNames[key]||key.replaceAll('_',' ').replace(/\b[a-z]/g,c=>c.toUpperCase())
}
function item(key,g){
  const short=key.split(':')[1],min=g.counts[key].min
  return '<div class="item" title="'+html(key)+'">'+pixel(items[short]||g.icon)+html(itemName(short))+'<b>× '+min+'</b></div>'
}
const heading=t=>'<h3 class="eyebrow">'+t+'</h3>'
function detail(){
  const g=selected
  const status=g.gate?'Planned':imported(g)?'Complete in save':done(g)?'Marked complete':g.advancement?'In-game quest':'Field challenge'
  const requirement=g.items.length?heading('In your inventory')+g.items.map(k=>item(k,g)).join(''):
    heading(g.gate?'Availability':'Objective')+'<p>'+html(g.gate||g.manual||('Open '+g.claims+' personal Lootr '+(g.claims===1?'container.':'containers.')))+'</p>'
  const pinText=pinned(g)?'Unpin quest':'Pin quest'
  const steps=g.steps.map((s,i)=>'<label><input type="checkbox" data-step="'+i+'" '+(state.steps.includes(g.id+'/'+i)?'checked':'')+'><span>'+html(s)+'</span></label>').join('')
  const extra=g.extra?'<details><summary>'+html(g.extra.title)+'</summary><ol>'+g.extra.steps.map(s=>'<li>'+html(s)+'</li>').join('')+'</ol></details>':''
  const reward=g.xp?'<span id="reward">'+pixel('core')+' +'+g.xp+' XP '+(imported(g)?'earned':'in game')+'</span>':''
  const forward=done(g)||g.gate
  const action=forward?(live.every(done)?'Review journal':'Next open quest'):'Mark complete'
  const caption=imported(g)?'Confirmed by your loaded save.':g.gate?'Excluded from completion.':done(g)?'Recorded in your journal.':'Journal only. Rewards come from play.'
  $('details').innerHTML='<div class="body"><div class="line"><small>'+icon(done(g)?'check':g.gate?'lock':'star')+status+'</small><button class="square" aria-label="'+pinText+'" title="'+pinText+'" id="pin" aria-pressed="'+pinned(g)+'">'+icon('pin')+'</button></div>'+
    '<h2>'+html(g.title)+'</h2><p>'+html(g.intro)+'</p>'+reward+requirement+heading(g.gate?'Preparation':'Walkthrough')+
    '<div class="steps">'+steps+'</div><details><summary>Field tip</summary><p>'+html(g.tip)+'</p></details>'+extra+
    '<button id="back">'+icon('map')+'Back to map</button></div><div class="foot"><button class="cta" id="complete">'+icon(forward?'right':'check')+action+'</button><p>'+caption+'</p>'+
    (state.manual.includes(g.id)&&!imported(g)?'<button id="undo" class="undo">Undo completion</button>':'')+'</div>'
  $('details').scrollTop=0
  $('back').onclick=()=>scrollTo(0,0)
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
function drawJournal(){
  const tabs={Pinned:pinned,Open:g=>!done(g)&&!g.gate,Complete:done,All:()=>true}
  const visible=goals.filter(tabs[filter])
  const xp=live.reduce((n,g)=>n+(imported(g)?g.xp:0),0)
  $('journal').innerHTML='<small>'+live.filter(done).length+' / '+live.length+' complete · '+xp+' XP in save</small><h2>Quest journal</h2><div class="filters">'+
    Object.keys(tabs).map(t=>'<button aria-pressed="'+(filter===t)+'" data-filter="'+t+'">'+t+'</button>').join('')+'</div>'+
    (visible.map(result).join('')||'<p>'+(filter==='Pinned'?'Use the pin on a quest to keep it here.':'No quests in this view yet.')+'</p>')
}
function render(){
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
    const text=$('terms').value.toLowerCase().trim().split(/\s+/)
    const found=goals.filter(g=>{
      const source=[g.title,g.name,g.id,g.advancement,g.intro,g.tip,g.manual,...g.items,...g.steps,chapters[g.c].name].join(' ').toLowerCase()
      return text.every(t=>source.includes(t))
    })
    $('results').innerHTML=found.map(result).join('')||'<p>No quests match that search.</p>'
  }
  $('terms').oninput()
  $('terms').onkeydown=e=>{if(e.key==='Enter')$('results').querySelector('button')?.click()}
  $('terms').focus()
}
function loadProgress(){
  dialog('Load progress','<p>Select a journal or load a player’s advancement file. Each journal keeps separate pins and checklists on this device.</p>'+
    profiles.map((p,i)=>'<button class="questRow" data-profile="'+i+'">'+icon(p===profile?'check':'book')+'<span>'+html(p.label)+'<em>'+(i?(p.completed.filter(k=>live.some(g=>g.advancement===k)).length+' saved milestones'):'Manual tracking')+'</em></span></button>').join('')+
    heading('Import a snapshot')+'<p>Choose a player JSON file in your world’s <code>players/advancements</code> folder. Give it the same journal name to refresh this player’s progress.</p>'+
    '<label>Journal name<input id="label" type="text" maxlength="64" placeholder="World and player"></label><label>Advancements file<input type="file" accept=".json,application/json" id="source"></label>'+
    '<p>Files stay on this device. This page never changes the game or awards XP.</p><div role="alert" id="error"></div><button id="import" class="cta">Load file</button>'+
    (state.imported.length&&profile===profiles[0]?'<button id="clear" class="undo">Clear old log import</button>':''))
  if($('clear'))$('clear').onclick=()=>{state.imported=[];render();$('modal').close()}
  $('import').onclick=async()=>{
    try{
      const file=$('source').files[0],label=$('label').value.trim()
      if(!label)throw Error('Name the journal first.')
      const loadButton=$('import')
      loadButton.disabled=true
      loadButton.textContent='Reading file…'
      if(!file||file.size>4194304)throw Error('Choose a player JSON file up to 4 MB.')
      const saved=JSON.parse(await file.text())
      if(!$('modal').open||loadButton!==$('import'))return
      if(!Number.isInteger(saved?.DataVersion)||saved.DataVersion<0)throw Error('This is not a player advancements file.')
      const completed=live.filter(g=>g.advancement&&saved[g.advancement]?.done===true).map(g=>g.advancement)
      const scope='file/'+label
      const prev=profiles.find(x=>x.scope===scope)
      const next=prev||{label,scope}
      next.completed=completed
      if(!prev)profiles.push(next)
      write(prefix+'imports',profiles.filter(p=>p.scope.startsWith('file/')))
      $('modal').close()
      activate(next)
      notice('Loaded '+completed.length+' saved milestones')
    }catch(err){
      if($('error'))$('error').textContent=err instanceof SyntaxError?'Choose a valid JSON file.':err.message
    }finally{
      if($('import')){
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
  if(f)openJournal(f)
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
  '<p>Follow the dotted paths for a suggested order, or jump to any chapter. A pin keeps a quest in the Journal. Check each step as you go.</p>'+
  '<p>Max has 36 automatic milestones worth up to 439 XP. For item goals, keep the whole list in your inventory at once. Lootr goals count personal claims and grant no XP.</p>'+
  '<p>There are 11 additional challenges you can mark yourself. The planned fission plant is outside the 47 playable goals.</p>'+
  '<p>Marking complete here only changes the journal. Load a player file to confirm actual milestones after playing. A loaded file is a snapshot.</p>'+
  '<p>Press / to search. Use the arrows beside the title to browse chapters.</p><a href="quests.html">Open the classic Expedition log</a>')
document.addEventListener('keydown',e=>{
  if(e.key==='/'&&!$('modal').open){e.preventDefault();search()}
})
activate(profiles.find(p=>p.scope===read(prefix+'scope',null))||snapshots[0]||profiles[0])
