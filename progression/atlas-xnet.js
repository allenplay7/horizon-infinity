// Offsets are relative to the controller. X increases east and Z increases south.
const routeParts=[
  ['barrel','Input','Input barrel',-1,-1,'Put three dirt and eight cobblestone here after setting the filter.'],
  ['connector_blue','Take','Source connector',0,-1,'Put this blue connector against the controller’s north face. Its west side extracts from the input barrel.'],
  ['netcable_blue','Link','Blue network cable',1,-1,'Connect the two blue connectors with a single blue cable. Keep the entire line the same color.'],
  ['connector_blue','Send','Destination connector',2,-1,'Use the east side of this blue connector to insert into the output barrel.'],
  ['barrel','Output','Output barrel',3,-1,'Start with an empty barrel. Only the eight cobblestone should arrive.'],
  ['heat_generator','Power','Heat Generator',-2,0,'Face the generator east toward the power cable. Add coal and check for stored energy on the controller.'],
  ['basic_universal_cable','FE','Basic Universal Cable',-1,0,'This cable carries power from Mekanism. Use the blue XNet cable in the item line above it.'],
  ['controller','Control','XNet Controller',0,0,'Point the screen south. Place a blue connector directly north of it. Check the energy reading with Jade.']
]
function networkPlan(raw){
  if(raw.length!==3||!raw.every(v=>/^-?\d{1,8}$/.test(v.trim())))return null
  const [x,y,z]=raw.map(Number)
  const coords=routeParts.map(([,,,dx,dz])=>[x+dx,y,z+dz])
  if(coords.some(pos=>pos.some(value=>Math.abs(value)>=30000000)))return null
  const at=coords.map(pos=>pos.join(' '))
  return {at,commands:[
    '/xnet connector '+at[7]+' 0 '+at[1]+' west ext',
    '/xnet connector '+at[7]+' 0 '+at[3]+' east ins'
  ]}
}
function showNetwork(saved){
  const tiles=routeParts.map(([sprite,short,title,x,z],index)=>
    '<button data-part="'+index+'" style="grid-column:'+(x+3)+';grid-row:'+(z+2)+'" aria-label="'+title+'" aria-controls="partInfo">'+
    pixel(sprite)+'<span>'+short+'</span></button>').join('')
  const fields=['X','Y','Z'].map(axis=>'<label>'+axis+'<input type="text" inputmode="text" autocomplete="off" spellcheck="false" placeholder="—" aria-label="Controller '+axis+'"></label>').join('')
  dialog('XNet item line','<section id="network">'+
    '<div class="netCaption"><span>Top view</span><span>↑ North</span><span>East →</span></div>'+
    '<div class="netMap" role="group" aria-label="Select a block for placement details">'+tiles+
    '<span class="netFlow" aria-hidden="true">Item flow →</span></div>'+
    '<div id="partInfo" aria-live="polite"></div>'+
    '<div class="netTabs"><button data-panel="build" aria-controls="netBuild" aria-pressed="true">Build &amp; test</button>'+
    '<button data-panel="setup" aria-controls="netSetup" aria-pressed="false">Operator setup</button></div>'+
    '<div id="netBuild"><ol>'+
    '<li>Place all eight blocks on one level. Select a block above for placement details and available recipes. Fuel the generator with coal.</li>'+
    '<li>Open a fresh controller. Left-click the first top slot once to create item channel 0. Right-click it to pause.</li>'+
    '<li>Use <strong>Operator setup</strong> to connect both barrels. Select cobblestone in your hotbar before opening the controller. Click the first slot of row two to set the filter.</li>'+
    '<li>Add three dirt and eight cobblestone to the input barrel. Right-click the first top slot again to run. Check the two barrels after a few seconds.</li></ol>'+
    '<div class="netTest">'+pixel('cobblestone')+'<div><b>Filter check</b><br>All 8 cobblestone move across. All 3 dirt stay behind.</div></div></div>'+
    '<div id="netSetup" hidden><p>Ask an operator to link the two barrel faces. Use an empty item channel 0 and the exact layout above. Enter the controller’s block coordinates.</p>'+
    '<div id="netCoords">'+fields+'</div><div class="netTools"><button id="exampleCoords">Use workshop example</button><button id="clearCoords">Clear</button></div>'+
    '<div id="netOutput" aria-live="polite"></div>'+
    '<p class="netNote">Coordinates stay on this page. Copy one command at a time into game chat. Nothing runs automatically.</p></div></section>')
  const inputs=Array.from($('netCoords').querySelectorAll('input'))
  const buttons=$('network').querySelectorAll('[data-part]')
  let part=saved?.part??7,plan=null
  function draw(){
    buttons.forEach((b,i)=>b.setAttribute('aria-pressed',part===i))
    const [key,,title,dx,dz,hint]=routeParts[part]
    const offset=[dx===0?'':Math.abs(dx)+(dx<0?' west':' east'),dz?'1 north':''].filter(Boolean).join(', ')
    const where=plan?plan.at[part]:offset||'Origin'
    const quest=goals.find(g=>g.recipes?.some(r=>r.result.split(':')[1]===key))
    $('partInfo').innerHTML='<div><strong>'+title+'</strong><b>'+where+'</b></div><p>'+hint+'</p>'+
      (quest?'<button id="netRecipe">'+icon('book')+'View recipe'+icon('right')+'</button>':'')
    if(quest)$('netRecipe').onclick=()=>{
      const previous={part,values:inputs.map(f=>f.value),setup:!$('netSetup').hidden}
      const index=quest.recipes.findIndex(r=>r.result.split(':')[1]===key)
      showRecipes(quest,index,[],{title:'XNet item line',open:()=>showNetwork(previous)})
    }
  }
  buttons.forEach((b,i)=>b.onclick=()=>{part=i;draw()})
  const tabs=$('network').querySelectorAll('[data-panel]')
  tabs.forEach(b=>b.onclick=()=>{
    const setup=b.dataset.panel==='setup'
    tabs.forEach(t=>t.setAttribute('aria-pressed',b===t))
    $('netBuild').hidden=setup
    $('netSetup').hidden=!setup
  })
  function commands(){
    plan=networkPlan(inputs.map(f=>f.value))
    draw()
    const out=$('netOutput')
    out.replaceChildren()
    if(!plan){
      out.textContent=inputs.some(f=>f.value)?'Use whole block coordinates within the world border.':'Enter X, Y and Z to see both commands.'
      return
    }
    plan.commands.forEach((command,i)=>{
      const row=document.createElement('div')
      row.innerHTML='<code></code><button aria-label="Copy '+(i?'insert':'extract')+' command">Copy</button>'
      const code=row.firstChild,button=row.lastChild
      code.textContent=command
      button.onclick=async()=>{
        try{
          await navigator.clipboard.writeText(command)
          button.textContent='Copied'
        }catch{
          const range=document.createRange()
          range.selectNodeContents(code)
          const selection=window.getSelection()
          selection.removeAllRanges()
          selection.addRange(range)
          button.textContent='Selected'
        }
      }
      out.append(row)
    })
  }
  $('netCoords').oninput=commands
  function fill(values){inputs.forEach((f,i)=>f.value=values[i]);commands()}
  $('exampleCoords').onclick=()=>fill([191,110,172])
  $('clearCoords').onclick=()=>{fill(['','','']);inputs[0].focus()}
  if(saved){
    fill(saved.values)
    if(saved.setup)tabs[1].click()
    buttons[part].focus()
  }else commands()
}
