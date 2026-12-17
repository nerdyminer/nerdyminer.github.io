// Núcleo compartido por las tres propuestas. Cada plantilla define el objeto V antes de este bloque:
// V.box(p, n, state), V.edge(e, d, active), V.defs(), V.info(n, rel), V.path(groups, forward, n), V.underlay(cols, height).
const data=/*DATOS*/;
const {nodes,edges,stages}=data,by=new Map(nodes.map(n=>[n.id,n])),get=id=>by.get(id),$=id=>document.getElementById(id)
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'')
const KINDS=['Apunte','Clase','Artículo','Proyecto']
const kindIndex=n=>KINDS.indexOf(n.kind)
const PRESETS=[
 [0,'Series temporales y grafos convergen en la reconstrucción de los recorridos de una flota.'],
 [32,'Del problema de contorno a la matriz de rigidez, por ramas de álgebra, cálculo y matrices dispersas.'],
 [80,'Del dato diario de molienda a la interpretación de una regresión Bayesiana.'],
 [92,'Segregación, descarga y orquestación para estudiar la memoria de un acopio.'],
 [13,'Una primera lectura para recorrer hacia adelante con “Qué sigue”.'],
]
const hash=()=>Number(location.hash.slice(1))
let goal=location.hash&&by.has(hash())?hash():32,mode='route',w,h,z=1,focus,help
const counts=Object.fromEntries(KINDS.map(k=>[k,nodes.filter(n=>n.kind===k).length]))
if($('stats'))$('stats').innerHTML=V.stats?V.stats(nodes.length,edges.length,counts):nodes.length+' entradas y '+edges.length+' relaciones'
if($('presets'))$('presets').innerHTML=V.presets(PRESETS.map(([id,text])=>({id,name:get(id).name,kind:get(id).kind,k:kindIndex(get(id)),text})))
function options(){
 const q=norm($('search').value).trim()
 const ns=nodes.filter(n=>norm([n.name,n.title,n.summary,...n.sections].join(' ')).includes(q)).sort((a,b)=>a.name.localeCompare(b.name,'es'))
 $('select').innerHTML=(q?'<option value="">'+ns.length+' resultados</option>':'')+ns.map(n=>'<option value="'+n.id+'">'+esc(n.name)+'</option>').join('')
 if(!q)$('select').value=goal
}
function choose(id){
 if(!by.has(id))return
 goal=id
 if(hash()!==id||!location.hash)location.hash=id
 $('search').value='';options();render()
}
window.onhashchange=()=>{if(location.hash&&hash()!==goal)choose(hash())}
$('search').oninput=options
$('search').onkeydown=e=>{if(e.key==='Enter'&&$('select').options.length>1)choose(Number($('select').options[1].value))}
$('select').onchange=e=>{if(e.target.value!=='')choose(+e.target.value)}
$('extra').onchange=()=>render()
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-id],[data-mode],[data-action]')
 if(!b)return
 if(b.dataset.action){V.action&&V.action(b.dataset.action,b);return}
 if(b.dataset.mode){mode=b.dataset.mode;render()}else choose(+b.dataset.id)
})
function relations(n){
 const pack=(e,reverse)=>{const id=reverse?e.to:e.from;return {id,name:get(id).name,kind:get(id).kind,k:kindIndex(get(id)),reason:e.reason,type:e.type,citation:e.citation}}
 const incoming=edges.filter(e=>e.to===n.id)
 return {
  bases:incoming.filter(e=>e.type==='base').map(e=>pack(e,false)),
  supports:incoming.filter(e=>e.type==='apoyo').map(e=>pack(e,false)),
  next:edges.filter(e=>e.from===n.id).map(e=>pack(e,true)),
  root:!incoming.some(e=>e.type==='base'),
 }
}
function sequence(n){
 const forward=mode==='next'
 const ids=new Set([n.id,...(forward?n.descendants:n.ancestors)])
 const groups=stages.map(l=>l.filter(i=>ids.has(i))).filter(l=>l.length).map(l=>l.map(i=>({id:i,name:get(i).name,k:kindIndex(get(i)),on:i===n.id})))
 V.path(groups,forward,n,ids.size)
}
function subset(id,view,extra){
 const ids=new Set([id])
 if(view==='all')nodes.forEach(n=>ids.add(n.id))
 if(view==='route')get(id).ancestors.forEach(i=>ids.add(i))
 if(view==='next')get(id).descendants.forEach(i=>ids.add(i))
 const es=edges.filter(e=>{
   if(!extra&&e.type==='apoyo')return false
   if(view==='near')return e.to===id||e.from===id
   if(view==='route'&&e.type==='apoyo')return e.to===id
   if(view==='next'&&e.type==='apoyo')return e.from===id
   return ids.has(e.to)&&ids.has(e.from)
 })
 es.forEach(e=>{ids.add(e.to);ids.add(e.from)})
 return {ids,es}
}
const G=V.geometry||{col:278,row:84,half:100,pad:124}
function layout(ids,es){
 // Capas topológicas. Los puntos intermedios reservan espacio para las aristas largas.
 let ranks=new Map(),cols=[]
 while(ranks.size<ids.size){
  let batch=nodes.filter(n=>ids.has(n.id)&&!ranks.has(n.id)&&es.every(e=>e.to!==n.id||ranks.has(e.from)))
  if(!batch.length)throw Error('Ciclo')
  batch.forEach(n=>ranks.set(n.id,cols.length));cols.push([])
 }
 for(let id of [...ranks.keys()].reverse()){
  const targets=es.filter(e=>e.from===id).map(e=>ranks.get(e.to))
  if(targets.length)ranks.set(id,Math.min(...targets)-1)
 }
 const points=new Map()
 function point(k,id){
  const p={k,id,prev:[],next:[],size:id==null?12:G.row,y:cols[k].length*G.row}
  cols[k].push(p);return p
 }
 for(const [id,k] of ranks)points.set(id,point(k,id))
 const paths=es.map(e=>{
  const a=points.get(e.from),b=points.get(e.to),seg=[a]
  for(let k=a.k+1;k<b.k;k++)seg.push(point(k,null))
  seg.push(b)
  seg.slice(1).forEach((p,i)=>{seg[i].next.push(p);p.prev.push(seg[i])})
  return {e,seg}
 })
 const top=G.top||0
 const height=Math.max(...cols.map(c=>c.reduce((s,p)=>s+p.size,0)))+48
 for(let i=0;i<10;i++){
   for(const c of (i%2?[...cols].reverse():cols)){
     for(const p of c){
      const peers=i%2?p.next:p.prev
      p.sort=peers.length?peers.reduce((s,v)=>s+v.y,0)/peers.length:p.y
     }
     c.sort((a,b)=>a.sort-b.sort)
     let y=top+(height-c.reduce((s,p)=>s+p.size,0))/2
     for(const p of c){p.y=y+p.size/2;p.x=G.pad+G.col*p.k;y+=p.size}
   }
 }
 return {points,paths,cols:cols.length,width:2*G.pad+G.col*(cols.length-1),height:height+top}
}
function edgePath({seg,e}){
 const a=seg[0],b=seg.at(-1)
 const spread=(p,arr,other)=>{let list=[...arr].sort((a,b)=>a.y-b.y);return p.y+Math.min(9,44/list.length)*(list.indexOf(other)-(list.length-1)/2)}
 let x=a.x+G.half,y=spread(a,a.next,seg[1]),d='M'+x+' '+y
 for(const p of seg.slice(1)){
   let tx=p.x-G.half,ty=p===b?spread(b,b.prev,seg.at(-2)):p.y,m=(tx+x)/2
   d+=' C'+m+' '+y+' '+m+' '+ty+' '+tx+' '+ty
   if(p!==b)d+=' h'+2*G.half
   x=p.x+G.half;y=ty
 }
 return V.edge(e,d,e.to===goal||e.from===goal)
}
function box(p){
 const n=get(p.id),active=n.id===goal
 const support=!get(goal).ancestors.includes(n.id)&&mode==='route'&&!active
 return V.box(p,n,{active,support,k:kindIndex(n)})
}
function wrap(text,max){
 const lines=['']
 for(const word of text.split(' ')){
   if((lines.at(-1)+' '+word).trim().length>max)lines.push(word)
   else lines[lines.length-1]=(lines.at(-1)+' '+word).trim()
 }
 return lines
}
function zoom(scale,center=false){
 const vp=$('viewport'),svg=$('map'),old=z
 z=Math.max(.12,Math.min(2.4,scale))
 const x=center?focus.x:(vp.scrollLeft+vp.clientWidth/2)/old,y=center?focus.y:(vp.scrollTop+vp.clientHeight/2)/old
 svg.style.width=w*z+'px';svg.style.height=h*z+'px'
 vp.scrollLeft=x*z-vp.clientWidth/2;vp.scrollTop=y*z-vp.clientHeight/2
}
const fit=()=>Math.min(1.13,($('viewport').clientWidth-10)/w,($('viewport').clientHeight-10)/h)
$('fit').onclick=()=>zoom(fit(),true)
$('minus').onclick=()=>zoom(z/1.25)
$('plus').onclick=()=>zoom(z*1.25)
function render(){
 const n=get(goal)
 $('info').innerHTML=V.info(n,relations(n));$('info').scrollTop=0
 sequence(n)
 document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('on',b.dataset.mode===mode))
 const {ids,es}=subset(goal,mode,$('extra').checked)
 const L=layout(ids,es)
 w=L.width;h=L.height;focus=L.points.get(goal)
 const svg=$('map')
 svg.setAttribute('viewBox','0 0 '+w+' '+h)
 svg.innerHTML='<defs>'+V.defs()+'</defs>'+(V.underlay?V.underlay(L.cols,h):'')+L.paths.map(edgePath).join('')+[...L.points.values()].map(box).join('')
 $('count').textContent=ids.size+(ids.size===1?' entrada':' entradas')+' y '+es.length+(es.length===1?' flecha':' flechas')
 help='Leemos de izquierda a derecha. Selecciona una entrada para ver sus conexiones; arrastra el fondo para desplazar el mapa.'+([...ids].some(i=>get(i).status)?' El punto marca contenido en desarrollo.':'')
 $('hint').textContent=help
 if($('select').value!==String(goal)&&!$('search').value)$('select').value=goal
 zoom(Math.max(mode==='all'?.82:.78,fit()),true)
}
const vp=$('viewport')
let drag
vp.onpointerdown=e=>{if(e.target.closest('g[data-id]')||e.pointerType==='touch')return;drag=[e.clientX+vp.scrollLeft,e.clientY+vp.scrollTop];vp.setPointerCapture(e.pointerId)}
vp.onpointermove=e=>{if(drag){vp.scrollLeft=drag[0]-e.clientX;vp.scrollTop=drag[1]-e.clientY}}
vp.onlostpointercapture=()=>drag=null
$('map').onkeydown=e=>{if((e.key==='Enter'||e.key===' ')&&e.target.closest('g[data-id]')){e.preventDefault();choose(+e.target.closest('g[data-id]').dataset.id)}}
$('map').onmouseover=e=>{
 const p=e.target.closest('[data-from]'),g=e.target.closest('g[data-id]')
 if(p){const a=+p.dataset.from,b=+p.dataset.to;$('hint').textContent=get(a).name+' → '+get(b).name+': '+edges.find(x=>x.from===a&&x.to===b).reason}
 if(g){
  const id=+g.dataset.id,near=new Set([id])
  $('map').querySelectorAll('[data-from]').forEach(el=>{let a=+el.dataset.from,b=+el.dataset.to,hit=a===id||b===id;el.style.opacity=hit?1:.08;if(hit){near.add(a);near.add(b)}})
  $('map').querySelectorAll('g[data-id]').forEach(el=>el.style.opacity=near.has(+el.dataset.id)?1:.3)
  $('hint').textContent=get(id).title
 }
}
$('map').onmouseout=()=>{$('map').querySelectorAll('g[data-id],[data-from]').forEach(el=>el.style.opacity='');$('hint').textContent=help}
options();render()
