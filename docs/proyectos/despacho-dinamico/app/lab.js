"use strict";
const el=id=>document.getElementById(id);
const fmt=n=>Number(n.toFixed(1)).toLocaleString("en-US");
const time=m=>[8+Math.floor(m/60),Math.floor(m%60),Math.floor(m*60+.001)%60]
    .map(n=>String(n).padStart(2,"0")).join(":");
// Proyectamos las coordenadas de la mina, en metros, sobre el plano de 760 x 414.
const everything=[...NETWORK.benches.flat(), ...Object.values(NETWORK.nodes)];
const limits=[0,1].map(k=>[Math.min(...everything.map(p=>p[k])), Math.max(...everything.map(p=>p[k]))]);
const scale=Math.min(660/(limits[0][1]-limits[0][0]), 366/(limits[1][1]-limits[1][0]));
const project=(x,y)=>[40+(x-limits[0][0])*scale, 390-(y-limits[1][0])*scale];
const positions=[...faces.map(f=>f.name), ...dumps].map(n=>project(...NETWORK.nodes[n]));
const polyline=points=>points.map(p=>project(p[0],p[1]).map(v=>v.toFixed(1)).join(",")).join(" ");
let playing=false;
function terrain() {
  // Cada contorno es un par de bancos y el exterior es la cresta del rajo.
  el("bench").innerHTML=[...NETWORK.benches].reverse().map((ring,i)=>
    '<polygon points="'+polyline(ring)+'" stroke="'+(i?"#949d85":"#647861")+'" stroke-width="'+
    (i?.8:1.6)+'" fill="'+(i%2?"#668371":"#efdeaf")+'" fill-opacity=".13"/>').join("");
  const lines=(color,width)=>NETWORK.edges.map(e=>
    '<polyline points="'+polyline(e.points)+'" fill="none" stroke="'+color+'" stroke-width="'+width+
    '" stroke-linecap="round" stroke-linejoin="round"/>').join("");
  const [bx,by]=project(...NETWORK.nodes.Salida);
  el("roads").innerHTML=lines("#465851",9)+lines("#f8f2d9",5)+
    '<text x="'+(bx+6)+'" y="'+(by+18)+'" font-size="12">SALIDA DEL RAJO</text>'+
    '<path d="M560 397v6h'+(500*scale).toFixed(1)+'v-6" stroke="#183a36" fill="none" stroke-width="1.5"/>'+
    '<text x="'+(560+500*scale+8).toFixed(1)+'" y="403" font-size="12">500 m</text>';
}
// Ubicamos la etiqueta de cada sitio donde no tape los caminos.
const labelOffset=[[-50,-44],[20,6],[-72,-44],[-54,-46],[-112,-12],[-54,-46]];
function drawMap() {
  const S=state;
  const job=S.jobs[0];
  const advice=job && proposal(job.truck).best;
  el("labels").innerHTML=positions.map(([x,y],i)=>{
    const s=S.shovels[i], down=(s?.down || (i===3?S.down:0))>S.now;
    const name=s?s.name:dumps[i-3];
    const color=down?"#a3381b":advice?.i===i?"#236039":"#153b36";
    const [sx,sy]=labelOffset[i];
    return '<g transform="translate('+x+' '+y+')"><circle r="7" fill="'+color+'" stroke="white" stroke-width="2"/>'+
      '<rect x="'+sx+'" y="'+sy+'" width="100" height="28" rx="2" fill="'+color+'"/>'+
      '<text x="'+(sx+50)+'" y="'+(sy+19)+'" text-anchor="middle" fill="white" font-size="16">'+name+'</text></g>';
  }).join("");
  let line="";
  if(job && advice){
    const from=job.truck.from;
    const rest=route(from.node,faces[advice.i].name).path;
    line='<polyline points="'+polyline([...from.prefix,...rest].map(v=>[v.x,v.y]))+
      '" fill="none" stroke="#277751" stroke-width="4" stroke-dasharray="6 6"/>';
  }
  el("fleet").innerHTML=line+S.trucks.map(t=>{
    let x,y;
    if(t.phase==="empty" || t.phase==="haul"){
      // Avanzamos sobre el camino según el tiempo que toma cada tramo.
      const nominal=t.path[t.path.length-1].t;
      const here=pointAt(t.path,(1-Math.max(0,t.left)/t.total)*nominal);
      [x,y]=project(here.x,here.y);
    } else if(["hold","pending"].includes(t.phase) && t.from.prefix.length) {
      [x,y]=project(t.from.prefix[0].x,t.from.prefix[0].y);
    } else {
      const site=["hold","pending"].includes(t.phase)?(t.origin<3?t.origin+3:t.origin-3):
          ["plant","dump"].includes(t.phase)?t.dest+3:t.i;
      [x,y]=positions[site];
      x+=(site<3?1:-1)*(12+12*Math.max(0,(t.phase==="plant"?S.waiting:S.shovels[site]?.queue||[]).indexOf(t)));
      y+=t.phase==="load"||t.phase==="dump"?10:0;
    }
    return '<g transform="translate('+x.toFixed(1)+' '+y.toFixed(1)+')"><title>'+t.id+'</title>'+
      (job?.truck===t?'<circle r="13" stroke="#a13719" fill="none" stroke-width="3"/>':'')+
      '<rect x="-6" y="-4" width="12" height="8" rx="1.6" stroke="#163832" stroke-width="1.8" fill="'+
      (["plant","haul","dump"].includes(t.phase)?"#fa853c":"white")+'"/></g>';
  }).join("");
}
function render() {
  const S=state, end=S.now>=horizon;
  if(end) playing=false;
  el("play").textContent=playing?"Pausar":"Iniciar";
  el("clock").textContent=time(S.now);
  for(const id of ["play","stop","next"]) el(id).disabled=end;
  el("w").textContent=weight.toFixed(1);
  el("s").textContent=Math.round(slack*100)+"%";
  const avg=S.cycle.reduce((a,b)=>a+b,0)/S.cycle.length;
  const metrics=[["Cargado",fmt(S.moved)+" t"],["Ciclo medio",S.cycle.length?fmt(avg)+" min":"Sin cierre"],
    ["Tolva",Math.round(S.hopper)+" / 600 t"],["Cola en planta",S.waiting.length+" cam."]];
  el("metrics").innerHTML=metrics.map(([k,v])=>'<div><span>'+k+'</span><strong>'+v+'</strong></div>').join("");
  el("loaders").innerHTML=S.shovels.map(s=>'<div class="row"><b>'+s.name+'</b><span>'+
    (s.down>S.now?"Detenida":s.queue.length+" en cola")+'</span><div class="track"><i style="width:'+
    Math.min(100,s.done/s.target*100)+'%"></i><em style="left:'+S.now/horizon*100+
    '%"></em></div><span>'+Math.round(s.done/100)/10+' / '+s.target/1000+' kt</span></div>').join("");
  const alarms=[...S.shovels,{name:"Planta",down:S.down}].filter(s=>s.down>S.now);
  el("alarm").textContent=alarms.map(s=>s.name+" hasta "+time(s.down)).join(", ");
  drawMap();
  const job=S.jobs[0];
  el("pending").textContent=end?"Turno cerrado":S.jobs.length+(S.jobs.length===1?" pendiente":" pendientes");
  el("notice").textContent="La marca vertical indica el plan a esta hora. Cada propuesta vence en 2 min simulados.";
  if(job && !end){
    const {rows,best,base}=proposal(job.truck);
    const different=best && base.i!==best.i;
    const reason=el("reason")?.value || "Condición del camino";
    const from=job.truck.from;
    el("rec").innerHTML='<div class="stamp">'+job.truck.id+(from.prefix.length?' / EN RUTA, VIRA EN ':' / DESDE ')+
      from.node.toUpperCase()+' / '+Math.ceil(60*(job.created+2-S.now))+' s</div><h3>'+
      (best?"Enviar a "+best.name:base?"Mantener "+base.name:"Sin frente disponible")+'</h3><p>'+
      (different?"El plan prioriza "+base.name+". Diferencia de puntaje de "+Math.abs(base.score-best.score).toFixed(1)+" min.":
       best?"La recomendación coincide con el plan.":base?"Ningún frente cumple la holgura. Se conserva el plan.":"Se reintentará cuando haya un frente disponible.")+
      '</p><table><thead><tr><th>Frente</th><th>Llega</th><th>Inicio</th><th>Costo</th></tr></thead><tbody>'+
      rows.map(r=>'<tr class="'+(best===r?"best":"")+'"><td>'+r.name+'</td>'+
        (r.up?'<td>'+r.arrive.toFixed(1)+'</td><td>'+r.start.toFixed(1)+'</td><td>'+(r.allowed?r.score.toFixed(1):"Fuera")+'</td>':'<td colspan="3">Detenida</td>')+'</tr>').join("")+
      '</tbody></table><p>Minutos desde ahora. Fuera indica que se excede la cuota.</p>'+
      (different?'<select id="reason" aria-label="Motivo para mantener el plan"><option>Condición del camino</option><option>Mezcla de mineral</option><option>Prioridad de fase</option><option>Otro motivo</option></select>':'')+
      '<div class="actions">'+(best?'<button class="primary" id="yes">Aceptar '+best.name+'</button>':'')+
      (!best || different?'<button id="no">'+(base?"Seguir plan":"Esperar")+'</button>':'')+'</div>';
    if(el("reason")) {
      el("reason").value=reason;
      el("reason").onfocus=()=>{playing=false;el("play").textContent="Iniciar";};
    }
    if(el("yes")) el("yes").onclick=()=>{resolve(true,"Aceptada");render();};
    if(el("no")) el("no").onclick=()=>{resolve(false,el("reason")?.value||"Sin alternativa");render();};
  } else {
    el("rec").innerHTML='<div class="stamp">'+(end?"CIERRE":"CONTROL DE TURNO")+'</div><h3>'+
      (end?fmt(S.received)+" t a planta":"Sin decisiones pendientes")+'</h3><p>'+
      (end?"Se completaron "+S.cycle.length+" ciclos. Descarga la bitácora antes de reiniciar.":
       "Avanza hasta que la regla de espera y el plan difieran. También puedes detener un equipo para ensayar una contingencia.")+'</p>';
  }
  el("next").disabled=end || !!job;
  el("log").innerHTML=S.history.slice(0,30).map(h=>'<div><time>'+time(h.minute)+'</time>'+h.text+'</div>').join("")||"Aún no hay decisiones registradas.";
}
el("play").onclick=()=>{playing=!playing;render();};
el("reset").onclick=()=>{
  playing=false;weight=.2;slack=.1;
  el("weight").value=.2;el("slack").value=10;el("incident").selectedIndex=0;
  setup();render();
};
el("stop").onclick=()=>{playing=false;stop(el("incident").selectedIndex);render();};
el("weight").oninput=e=>{weight=+e.target.value;render();};
el("slack").oninput=e=>{slack=+e.target.value/100;render();};
el("next").onclick=()=>{playing=false;seek();render();};
el("export").onclick=()=>{
  const link=document.createElement("a");
  const csv=["hora,decisión",...state.history.slice().reverse().map(h=>time(h.minute)+',"'+h.text+'"')].join("\n");
  link.href=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
  link.download="bitacora.csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
terrain();setup();render();
setInterval(()=>{
  if(!playing)return;
  for(let n=0;n<parseInt(el("speed").value)/15;n++) tick();
  render();
},200);
