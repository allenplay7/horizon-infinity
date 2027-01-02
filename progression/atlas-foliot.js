// Each space is one block. The four outer bowls are suggested positions within reach.
const foliotPlan=[
  '....B....',
  '...WWW...',
  '..W.W.W..',
  '.W.CWC.W.',
  'TWWWGWWWD',
  '.W.CWC.W.',
  '..W.W.W..',
  '...WWW...',
  '....H....'
]
const foliotTiles={
  G:['golden_sacrificial_bowl','Golden bowl'],
  C:['candle','Candle'],
  W:['chalk_glyph_white','Chalk mark']
}
const foliotRituals={
  janitor:{
    name:'Janitor', icon:'brush', purpose:'Deliver items to a chest',
    offerings:{B:['brush','Chalk Brush'],T:['chest','Chest'],D:['dispenser','Dispenser'],H:['hopper','Hopper']},
    offerNote:'Keep a second chest for the delivery test.',
    recipes:['sacrificial_bowl','brush','hopper'],
    result:'<h3>Check the delivery</h3><p>A new Book of Calling starts in <b>Set Base Location</b>. Sneak-use it on the ground where the Janitor should work. Stand and use it in the air to switch to <b>Set Deposit</b>, then sneak-use it on the delivery chest.</p>'+
      '<p>Drop a single item near the base. Mark this quest complete in your journal once the item reaches the chest.</p>'
  },
  crusher:{
    name:'Crusher', icon:'iron_ingot', purpose:'Double raw ore · Optional',
    offerings:{B:['iron_ingot','Iron Ingot'],T:['gold_ingot','Gold Ingot'],D:['copper','Copper Ingot'],H:['silver_ingot','Silver Ingot']},
    offerNote:'Save one Raw Iron for the processing test. Choose a spot outside the Janitor’s work area or move its base before testing.',
    recipes:['sacrificial_bowl'],
    result:'<h3>Double your metal</h3><p>Drop one raw piece at a time near the Crusher and step back. Give it about 20 seconds after pickup.</p>'+
      '<p>Collect the two units of Mekanism dust and smelt them in a furnace. Plan your total below.</p>'
  }
}
// Keep the entry points and search terms tied to the actual ritual choices.
function foliotCards(){
  const choices=Object.entries(foliotRituals).map(([id,ritual])=>
    '<button class="riteCard" id="foliot-'+id+'" aria-haspopup="dialog">'+pixel(ritual.icon)+
    '<span><b>Foliot '+ritual.name+'</b><span>'+ritual.purpose+'</span></span>'+icon('right')+'</button>'
  )
  return heading('Foliot ritual guide')+'<div class="riteCards">'+choices.join('')+'</div>'
}
function foliotKeywords(){
  return Object.values(foliotRituals).flatMap(ritual=>[
    'Foliot '+ritual.name,ritual.purpose,...Object.values(ritual.offerings).map(([,label])=>label)
  ]).concat('Foliot ritual guide','Golden bowl coordinates','Playing together','Co-op builder','Co-op summoner','Ore doubling',...Object.keys(crusherMetals).flatMap(metal=>['Raw '+metal,'Mekanism '+metal+' dust']))
}
// The three raw metals verified in a furnace after Foliot processing.
// One drop at a time. The planner totals several runs, not a single stack pickup.
const crusherMetals={iron:'iron_ingot',copper:'copper',gold:'gold_ingot'}
function crusherPlan(plan){
  const choices=Object.entries(crusherMetals).map(([metal,key])=>
    '<button type="button" data-metal="'+metal+'" aria-pressed="'+(plan.metal===metal)+'">'+
    pixel(key)+metal[0].toUpperCase()+metal.slice(1)+'</button>').join('')
  return '<section class="orePlan" aria-label="Ore processing calculator">'+
    '<div role="group" class="oreMetals" aria-label="Raw metal">'+choices+'</div>'+
    '<div class="oreRuns"><label for="oreCount">Raw pieces</label>'+
    '<button type="button" data-adjust="-1" aria-label="One fewer piece">−</button>'+
    '<input id="oreCount" type="number" value="'+plan.count+'" inputmode="numeric" min="1" max="64" step="1" required aria-describedby="oreYield">'+
    '<button type="button" data-adjust="1" aria-label="One more piece">+</button></div>'+
    '<div role="status" id="oreYield"></div></section>'
}
function bindCrusher(plan){
  const input=$('oreCount'),output=$('oreYield')
  const metals=$('riteText').querySelectorAll('[data-metal]')
  const amounts=$('riteText').querySelectorAll('[data-adjust]')
  function update(){
    const n=Number(input.value)
    const valid=Number.isInteger(n)&&n>=1&&n<=64
    input.setAttribute('aria-invalid',!valid)
    for(const button of metals)button.setAttribute('aria-pressed',button.dataset.metal===plan.metal)
    for(const button of amounts)button.disabled=!valid||n+Number(button.dataset.adjust)<1||n+Number(button.dataset.adjust)>64
    if(!valid){
      output.textContent='Enter a whole number from 1 to 64.'
      return
    }
    plan.count=n
    const metal=plan.metal
    const step=(key,amount,label)=>'<span>'+pixel(key)+'<b>'+amount+'</b>'+label+'</span>'
    output.innerHTML=step('raw_'+metal,n,'Raw')+icon('right')+step('dust_'+metal,2*n,'Dust')+icon('right')+
      step(crusherMetals[metal],2*n,'Ingots')
  }
  for(const button of metals)button.onclick=()=>{plan.metal=button.dataset.metal;update()}
  for(const button of amounts)button.onclick=()=>{
    input.value=plan.count+Number(button.dataset.adjust)
    update()
  }
  input.oninput=update
  update()
}
function teamGuide(){
  const role=(key,art,label)=>'<button type="button" data-duty="'+key+'" aria-controls="riteTask">'+pixel(art)+label+'</button>'
  return '<details id="riteTeam"><summary>Playing together</summary>'+
    '<div role="group" aria-label="Your ritual role">'+role('builder','sacrificial_bowl','Builder')+
    role('summoner','book_of_binding_bound_foliot','Summoner')+'</div>'+
    '<p id="riteTask" role="status"></p></details>'
}
function teamTask(summon,phase,role){
  const gifts=Object.values(foliotRituals[summon].offerings).map(([,name])=>name)
  const crusher=summon==='crusher'
  const builder=[
    'Make four Sacrificial Bowls, one Golden Ritual Bowl and four candles. Save 25 Otherstone for the bowls.',
    'Draw the chalk marks and place all five bowls. Leave the four outer bowls empty for the summoner.',
    'Hand over the '+gifts.slice(0,3).join(', ')+' and '+gifts[3]+'. Let the summoner fill all four bowls.',
    crusher?'Once the Crusher appears, drop one raw iron nearby and step back. Collect two iron dust.':
      'Wait for the summoner to link the chest, then drop a test item near the base and check the delivery.'
  ]
  const caster=[
    'Make a fresh Book of Binding for a Foliot. Combine it with the Dictionary of Spirits and keep the bound book.',
    'Check the layout against the map while your partner builds. You can use bowls your partner placed.',
    'Put all four offerings in yourself. If a partner filled a bowl, use an empty hand to take the item out, then put it back. Keep the bound book for the center.',
    'Use the bound book on the golden bowl and stay nearby. Give the ritual about 40 seconds.'+
      (crusher?' The Crusher appears without a calling book.':' Keep a slot free for the Book of Calling.')
  ]
  return (role==='builder'?builder:caster)[phase]
}
// Old journals recorded one circle, with separate offerings for each spirit.
// Keep those keys intact. A new journal starts with two independent sites.
function sharesFoliotSite(steps){
  if(steps.includes('foliot/v2/separate'))return false
  return steps.includes('foliot/v2/shared')||steps.some(s=>/^foliot\/v1\/(crusher\/)?\d+$/.test(s))
}
function foliotCenter(raw){
  if(raw.length!==3||!raw.every(v=>/^-?\d{1,8}$/.test(v.trim())))return null
  const [x,y,z]=raw.map(Number)
  if(Math.max(Math.abs(x)+4,Math.abs(y),Math.abs(z)+4)>=30000000)return null
  return [x,y,z]
}
function foliotSite(summon,shared){
  const fields=['X','Y','Z'].map(axis=>'<label>'+axis+
    '<input id="rite'+axis+'" type="text" inputmode="text" autocomplete="off" spellcheck="false" maxlength="9" placeholder="—" aria-label="Golden bowl '+axis+'"></label>').join('')
  return '<details id="riteSite"><summary>'+icon('pin')+'<span id="riteCenter"></span></summary>'+
    (summon==='crusher'?'<button id="riteShare" type="button" aria-pressed="'+shared+'">'+icon('link')+'Use Janitor circle</button>':'')+
    '<p>'+(shared?'Both spirits use these coordinates and circle marks. Each keeps its own offerings.':
      'This site has its own marks. Enter the block coordinates of the golden bowl.')+'</p>'+
    '<form id="riteCoords">'+fields+'<button id="riteSet" type="submit">Set</button></form>'+
    '<div class="riteSiteFoot"><span id="riteHint" role="status"></span><button id="riteClear" type="button">Clear center</button></div></details>'
}
function showFoliot(stage=1,summon='janitor',plan={metal:'iron',count:1}){
  const ritual=foliotRituals[summon]
  const title='Foliot '+ritual.name
  const tiles={...foliotTiles,...ritual.offerings}
  const shared=sharesFoliotSite(state.steps)
  const site=shared?'janitor':summon
  const circleKey=site==='janitor'?'foliot/v1/':'foliot/v2/crusher/'
  const offeringKey=summon==='janitor'?'foliot/v1/':'foliot/v1/crusher/'
  const centerKey='foliot/v2/center/'+site+'/'
  const stored=state.steps.find(s=>s.startsWith(centerKey))
  let center=stored?foliotCenter(stored.slice(centerKey.length).split(' ')):null
  function remember(linked=shared){
    state.steps=state.steps.filter(s=>s!=='foliot/v2/shared'&&s!=='foliot/v2/separate')
    state.steps.push(linked?'foliot/v2/shared':'foliot/v2/separate')
    save()
  }
  const phases=['Prepare','Draw','Offer','Summon']
  const groups=['GCW','BTDH']
  const positions=Array.from(foliotPlan.join(''),(type,index)=>({type,index})).filter(p=>p.type!=='.')
  // Keep the original slots for shared pieces and Janitor offerings in existing journals.
  const markKey=p=>(groups[1].includes(p.type)?offeringKey:circleKey)+p.index
  const marked=p=>state.steps.includes(markKey(p))
  const where=i=>{
    const x=i%9-4,z=Math.floor(i/9)-4
    const offset=[x?Math.abs(x)+(x<0?' west':' east'):'',z?Math.abs(z)+(z<0?' north':' south'):''].filter(Boolean).join(', ')||'Center'
    return center?offset+' · '+[center[0]+x,center[1],center[2]+z].join(' '):offset
  }
  const tileName=type=>(groups[1].includes(type)?'Bowl with ':'')+tiles[type][1]
  const tileArt=type=>pixel(tiles[type][0])
  const board=positions.map(({index:i,type})=>{
    const label=tileName(type)+' · '+where(i)
    return '<button data-position="'+i+'" data-piece="'+type+'" style="grid-area:'+(1+Math.floor(i/9))+' / '+(1+i%9)+'" title="'+label+'" aria-label="'+label+'">'+tileArt(type)+'</button>'
  }).join('')
  const choices=Object.entries(foliotRituals).map(([id,choice])=>
    '<button type="button" data-summon="'+id+'" aria-controls="circle riteText" aria-pressed="'+(id===summon)+'">'+pixel(choice.icon)+'Foliot '+choice.name+'</button>'
  ).join('')
  dialog(title,'<section id="ritual"><div class="riteChoice" role="group" aria-label="Choose a Foliot ritual">'+choices+'</div>'+
    '<div class="riteMain">'+foliotSite(summon,shared)+'<div class="netCaption"><span>9 × 9 · Top view</span><span>↑ North</span><span>East →</span></div>'+
    '<div id="circle" role="group" aria-label="Ritual layout, one square per block">'+board+'</div>'+
    '<div id="riteReadout" role="status"></div><div class="riteMeter"><span></span></div>'+
    '<div class="riteProgress"><b id="riteCount"></b><button id="riteReset">Reset layout</button></div></div>'+
    '<div class="riteGuide"><div class="netTabs" aria-label="Ritual steps" role="group">'+phases.map((title,i)=>'<button data-phase="'+i+'">'+title+'</button>').join('')+'</div>'+
    teamGuide()+'<div id="riteText"></div></div></section>')
  const roles=$('ritual').querySelectorAll('[data-duty]')
  const team=$('riteTeam')
  team.open=Boolean(plan.teamOpen)
  function describeDuty(){
    const role=plan.role||'summoner'
    for(const button of roles)button.setAttribute('aria-pressed',button.dataset.duty===role)
    $('riteTask').textContent=teamTask(summon,stage,role)
  }
  for(const button of roles)button.onclick=()=>{
    plan.role=button.dataset.duty
    describeDuty()
  }
  const filters=Array.from($('ritual').querySelectorAll('[data-phase]'))
  const buttons=Array.from($('circle').querySelectorAll('button'))
  const readout=$('riteReadout')
  const fields=['riteX','riteY','riteZ'].map($)
  const siteLabel=shared?'Shared circle':ritual.name+' circle'
  function locate(){
    fields.forEach((field,i)=>field.value=center?String(center[i]):'')
    $('riteCenter').textContent=siteLabel+' · '+(center?center.join(' '):'Set coordinates')
    $('riteClear').disabled=!center
    $('riteHint').textContent=center?'Hover or focus a tile.':'Use whole block numbers.'
    buttons.forEach((b,i)=>{
      const p=positions[i]
      const label=tileName(p.type)+' · '+where(p.index)
      b.setAttribute('aria-label',label)
      b.setAttribute('title',label)
    })
  }
  function move(next){
    center=next
    state.steps=state.steps.filter(s=>!s.startsWith(centerKey))
    if(center)state.steps.push(centerKey+center.join(' '))
    remember()
    locate()
    readout.textContent=center?'Golden bowl · '+where(40):'Showing offsets from the golden bowl.'
    if(center)$('riteSite').open=false
  }
  $('riteCoords').onsubmit=e=>{
    e.preventDefault()
    const next=foliotCenter(fields.map(f=>f.value))
    if(next)move(next)
    else $('riteHint').textContent='Use three integers. Leave four blocks inside the border.'
  }
  $('riteClear').onclick=()=>move(null)
  const sitePanel=$('riteSite')
  sitePanel.open=Boolean(plan.siteOpen)
  locate()
  function reopen(next,focus,top){
    plan.teamOpen=team.open
    plan.siteOpen=sitePanel.open
    showFoliot(stage,next,plan)
    $('content').scrollTop=top
    $('ritual').querySelector(focus).focus({preventScroll:true})
  }
  if($('riteShare'))$('riteShare').onclick=()=>{
    remember(!shared)
    reopen(summon,'[id="riteShare"]',$('content').scrollTop)
  }
  for(const button of $('ritual').querySelectorAll('[data-summon]')){
    const next=button.dataset.summon
    button.onclick=()=>{
      if(next!==summon)reopen(next,'[data-summon="'+next+'"]',$('content').scrollTop)
    }
  }
  let resetPending=false
  function refresh(){
    const placed=positions.filter(marked).length
    const total=positions.length
    const complete=' · Layout checked'
    $('riteCount').textContent=placed+' / '+total+' marked'+(placed===total?complete:'')
    $('ritual').querySelector('.riteMeter span').style.width=100*placed/total+'%'
    $('riteReset').disabled=!placed
    $('riteReset').textContent='Reset layout'
    resetPending=false
    buttons.forEach((b,i)=>{
      const p=positions[i]
      b.setAttribute('aria-pressed',marked(p))
      b.classList.toggle('muted',stage===1?groups[1].includes(p.type):stage===2?groups[0].includes(p.type):false)
    })
    for(const b of $('riteText').querySelectorAll('[data-batch]')){
      const parts=positions.filter(p=>b.dataset.batch===p.type)
      const count=parts.filter(marked).length
      b.setAttribute('aria-pressed',count===parts.length)
      b.querySelector('b').textContent=count+' / '+parts.length
    }
  }
  function place(parts){
    const all=parts.every(marked)
    for(const p of parts){
      if(marked(p)===all)toggle(state.steps,markKey(p))
    }
    remember()
    refresh()
    const p=parts[0]
    readout.textContent=(all?'Cleared · ':'Marked · ')+tileName(p.type)+(parts.length===1?' · '+where(p.index):' × '+parts.length)
  }
  const checklist=types=>'<div class="riteTiles">'+Array.from(types,t=>'<button data-batch="'+t+'">'+tileArt(t)+tiles[t][1]+'<b></b></button>').join('')+'</div>'
  const links=(...names)=>'<div class="riteBooks">'+names.map(name=>'<button data-book="'+name+'">'+pixel(name)+itemName(name)+icon('right')+'</button>').join('')+'</div>'
  function display(next){
    stage=next
    describeDuty()
    filters.forEach((b,i)=>b.setAttribute('aria-pressed',i===stage))
    const sections=[
      '<h3>Kindle Spirit Fire</h3><p>Break grass or ferns without shears for Demon’s Dream Seeds. Plant on farmland, use bone meal on the crop and harvest the ripe fruit. Keep a seed for the Dictionary.</p>'+
      '<p>Drop one fruit onto stone and <b>step back</b> so you don’t pick it up. Light the stone under the fruit with flint and steel. Toss each ingredient into the Spirit Fire.</p>'+
      '<dl><dt>28 Andesite</dt><dd>28 Otherstone</dd><dt>Oak sapling</dt><dd>Otherworld sapling</dd><dt>3 Otherworld logs</dt><dd>3 Otherworld Ashes</dd><dt>Impure White Chalk</dt><dd>White Chalk</dd><dt>Book</dt><dd>Taboo Book</dd><dt>Black dye</dt><dd>Purified Ink</dd><dt>Feather</dt><dd>Awakened Feather</dd></dl><p>Grow the new sapling for logs. Reserve 25 Otherstone for five bowls. Smelt the other three twice for the chalk.</p>'+
      links('dictionary_of_spirits','chalk_white_impure'),
      '<h3>Draw the circle</h3><p>Choose a flat 9 × 9 space. Put the Golden Ritual Bowl at the center and a candle on each diagonal next to it.</p>'+
      checklist(groups[0])+'<p>Use purified White Chalk on the top of a solid block for each diamond shown. One fresh stick of chalk covers all 24 marks. Tap each square as you go, or mark a whole group above.</p>'+
      links('golden_sacrificial_bowl','chalk_white_impure'),
      '<h3>Set four offerings</h3><p>Place a Sacrificial Bowl at each outer icon. The player who will summon the '+ritual.name+' must put one item in each bowl. '+ritual.offerNote+'</p>'+
      checklist(groups[1])+'<p>These four positions are suggestions. Keep them level with the golden bowl and clear of the chalk. Stay within eight blocks of the center on each horizontal axis.</p>'+
      links(...ritual.recipes),
      '<h3>Call the '+ritual.name+'</h3><p>Combine '+(summon==='crusher'?'a fresh Foliot book':'the Foliot book')+' with the Dictionary. Use the bound book on the golden bowl. Wait about 40 seconds while the offerings disappear.</p>'+
      links('book_of_binding_foliot','book_of_binding_bound_foliot')+
      ritual.result+(summon==='crusher'?crusherPlan(plan):'')
    ]
    $('riteText').innerHTML=sections[stage]+(stage<3?'<button id="riteNext">Next · '+phases[stage+1]+icon('right')+'</button>':'')
    if(stage===3&&summon==='crusher')bindCrusher(plan)
    readout.textContent='Tap a tile to record it in this journal.'
    for(const b of $('riteText').querySelectorAll('[data-batch]')){
      b.onclick=()=>place(positions.filter(p=>p.type===b.dataset.batch))
    }
    for(const b of $('riteText').querySelectorAll('[data-book]')){
      const name=b.dataset.book
      const quest=goals.find(g=>g.recipes?.some(r=>r.result.split(':')[1]===name))
      const index=quest.recipes.findIndex(r=>r.result.split(':')[1]===name)
      b.onclick=()=>{
        const top=$('content').scrollTop
        showRecipes(quest,index,[],{title,open:()=>reopen(summon,'[data-book="'+name+'"]',top)})
      }
    }
    if($('riteNext'))$('riteNext').onclick=()=>{
      display(stage+1)
      filters[stage].focus()
    }
    refresh()
  }
  filters.forEach((b,i)=>b.onclick=()=>display(i))
  buttons.forEach((b,i)=>{
    const p=positions[i]
    const describe=()=>readout.textContent=tileName(p.type)+' · '+where(p.index)
    b.onfocus=describe
    b.onmouseenter=describe
    b.onclick=()=>place([p])
  })
  $('riteReset').onclick=()=>{
    if(!resetPending){
      resetPending=true
      $('riteReset').textContent='Confirm reset'
      readout.textContent='Tap again to clear the '+(shared?'shared circle and '+ritual.name+' offerings.':ritual.name+' layout only.')
      return
    }
    const currentMarks=new Set(positions.map(markKey))
    state.steps=state.steps.filter(s=>!currentMarks.has(s))
    remember()
    refresh()
    readout.textContent='Layout cleared. Quest progress is unchanged.'
  }
  display(stage)
}
