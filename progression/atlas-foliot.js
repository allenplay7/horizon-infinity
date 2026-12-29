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
  W:['chalk_glyph_white','Chalk mark'],
  B:['brush','Chalk Brush'],
  T:['chest','Chest'],
  D:['dispenser','Dispenser'],
  H:['hopper','Hopper']
}
function showFoliot(stage=1){
  const key='foliot/v1/'
  const phases=['Prepare','Draw','Offer','Summon']
  const groups=['GCW','BTDH']
  const positions=Array.from(foliotPlan.join(''),(type,index)=>({type,index})).filter(p=>p.type!=='.')
  const marked=p=>state.steps.includes(key+p.index)
  const where=i=>{
    const x=i%9-4,z=Math.floor(i/9)-4
    return [x?Math.abs(x)+(x<0?' west':' east'):'',z?Math.abs(z)+(z<0?' north':' south'):''].filter(Boolean).join(', ')||'Center'
  }
  const tileName=type=>(groups[1].includes(type)?'Bowl with ':'')+foliotTiles[type][1]
  const board=positions.map(({index:i,type})=>{
    const label=tileName(type)+' · '+where(i)
    return '<button data-position="'+i+'" data-piece="'+type+'" style="grid-area:'+(1+Math.floor(i/9))+' / '+(1+i%9)+'" title="'+label+'" aria-label="'+label+'">'+pixel(foliotTiles[type][0])+'</button>'
  }).join('')
  dialog('Foliot Janitor','<section id="ritual"><div class="riteMain"><div class="netCaption"><span>9 × 9 · Top view</span><span>↑ North</span><span>East →</span></div>'+
    '<div id="circle" role="group" aria-label="Ritual layout, one square per block">'+board+'</div>'+
    '<div id="riteReadout" role="status"></div><div class="riteMeter"><span></span></div>'+
    '<div class="riteProgress"><b id="riteCount"></b><button id="riteReset">Reset layout</button></div></div>'+
    '<div class="riteGuide"><div class="netTabs" aria-label="Ritual steps" role="group">'+phases.map((title,i)=>'<button data-phase="'+i+'">'+title+'</button>').join('')+'</div>'+
    '<div id="riteText"></div></div></section>')
  const filters=Array.from($('ritual').querySelectorAll('[data-phase]'))
  const buttons=Array.from($('circle').querySelectorAll('button'))
  const readout=$('riteReadout')
  let resetPending=false
  function refresh(){
    const placed=positions.filter(marked).length
    const total=positions.length
    $('riteCount').textContent=placed+' / '+total+' marked'+(placed===total?' · Ready to summon':'')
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
      if(marked(p)===all)toggle(state.steps,key+p.index)
    }
    save()
    refresh()
    const p=parts[0]
    readout.textContent=(all?'Cleared · ':'Marked · ')+tileName(p.type)+(parts.length===1?' · '+where(p.index):' × '+parts.length)
  }
  const checklist=types=>'<div class="riteTiles">'+Array.from(types,t=>'<button data-batch="'+t+'">'+pixel(foliotTiles[t][0])+foliotTiles[t][1]+'<b></b></button>').join('')+'</div>'
  const links=(...names)=>'<div class="riteBooks">'+names.map(name=>'<button data-book="'+name+'">'+pixel(name)+itemName(name)+icon('right')+'</button>').join('')+'</div>'
  function display(next){
    stage=next
    filters.forEach((b,i)=>b.setAttribute('aria-pressed',i===stage))
    const sections=[
      '<h3>Kindle Spirit Fire</h3><p>Break grass or ferns without shears for Demon’s Dream Seeds (Datura). Keep one for the Dictionary. Plant another on farmland and harvest the ripe Demon’s Dream Fruit.</p>'+
      '<p>Drop the fruit on stone. Use flint and steel on that face, then toss these materials into the blue fire one at a time.</p>'+
      '<dl><dt>Andesite</dt><dd>Otherstone</dd><dt>Oak sapling</dt><dd>Otherworld sapling</dd><dt>Otherworld log</dt><dd>Otherworld Ashes</dd><dt>Impure White Chalk</dt><dd>White Chalk</dd></dl><p>Grow the new sapling for Otherworld logs.</p>'+
      links('dictionary_of_spirits','chalk_white_impure'),
      '<h3>Draw the circle</h3><p>Choose a flat 9 × 9 space. Put the Golden Ritual Bowl at the center and a candle on each diagonal next to it.</p>'+
      checklist(groups[0])+'<p>Use purified White Chalk on the top of a solid block for each diamond shown. One fresh stick of chalk covers all 24 marks. Tap each square as you go, or mark a whole group above.</p>'+
      links('golden_sacrificial_bowl','chalk_white_impure'),
      '<h3>Set four offerings</h3><p>Place a Sacrificial Bowl at each outer icon. The player who will summon the Janitor must put one item in each bowl. Keep a second chest for the delivery test.</p>'+
      checklist(groups[1])+'<p>These four positions are suggestions. Keep them level with the golden bowl and clear of the chalk. Stay within eight blocks of the center on each horizontal axis.</p>'+
      links('sacrificial_bowl','brush','hopper'),
      '<h3>Call the Janitor</h3><p>Combine the Foliot book with the Dictionary. Use the bound book on the golden bowl. Wait about 40 seconds while the offerings disappear.</p>'+
      links('book_of_binding_foliot','book_of_binding_bound_foliot')+
      '<h3>Check the delivery</h3><p>A new Book of Calling starts in <b>Set Base Location</b>. Sneak-use it on the ground where the Janitor should work. Stand and use it in the air to switch to <b>Set Deposit</b>, then sneak-use it on the delivery chest.</p>'+
      '<p>Drop a single item near the base. Mark this quest complete in your journal once the item reaches the chest.</p>'
    ]
    $('riteText').innerHTML=sections[stage]+(stage<3?'<button id="riteNext">Next · '+phases[stage+1]+icon('right')+'</button>':'')
    readout.textContent='Tap a tile to record it in this journal.'
    for(const b of $('riteText').querySelectorAll('[data-batch]')){
      b.onclick=()=>place(positions.filter(p=>p.type===b.dataset.batch))
    }
    for(const b of $('riteText').querySelectorAll('[data-book]')){
      const name=b.dataset.book
      const quest=goals.find(g=>g.recipes?.some(r=>r.result.split(':')[1]===name))
      const index=quest.recipes.findIndex(r=>r.result.split(':')[1]===name)
      b.onclick=()=>showRecipes(quest,index,[],{title:'Foliot Janitor',open:()=>showFoliot(stage)})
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
      readout.textContent='Tap again to clear only the ritual layout.'
      return
    }
    state.steps=state.steps.filter(s=>!s.startsWith(key))
    save()
    refresh()
    readout.textContent='Layout cleared. Quest progress is unchanged.'
  }
  display(stage)
}
