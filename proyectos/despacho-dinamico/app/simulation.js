// Maqueta de despacho. Un paso equivale a tres segundos de reloj de turno.
"use strict";
const horizon = 720, dt = .05, payload = 185, hopperMax = 600, drain = 4050 / 60;
const faces = [
  {name:"Ámbar", load:174, share:.80, target:24000},
  {name:"Jade", load:195, share:.65, target:31000},
  {name:"Ónix", load:152, share:0, target:37000}
];
const dumps = ["Planta","Acopio","Botadero"];
// Orientamos cada camino de la red en ambos sentidos.
const links = {};
for (const e of NETWORK.edges) {
  (links[e.from] ||= []).push({to:e.to, points:e.points, empty:e.empty, loaded:e.loaded});
  (links[e.to] ||= []).push({to:e.from, points:[...e.points].reverse(),
    empty:[...e.emptyBack].reverse(), loaded:[...e.loadedBack].reverse()});
}
const routes = new Map();
// Buscamos el recorrido más rápido y guardamos el instante nominal de paso por cada vértice.
function route(from, to, loaded=false) {
  const key = from+"|"+to+"|"+loaded;
  if (routes.has(key)) return routes.get(key);
  let found = {minutes:0, path:[]};
  if (from !== to) {
    const open = [{node:from, cost:0, hops:0,
      path:[{x:NETWORK.nodes[from][0], y:NETWORK.nodes[from][1], s:0, node:from}]}];
    const seen = new Set();
    while (open.length) {
      open.sort((a,b)=>a.cost-b.cost);
      const here = open.shift();
      if (here.node === to) {
        const total = here.cost + NETWORK.endpointSeconds;
        found = {minutes:total/60,
          path:here.path.map(v=>({x:v.x, y:v.y, node:v.node, t:v.s/here.cost*total/60}))};
        break;
      }
      if (seen.has(here.node)) continue;
      seen.add(here.node);
      const turn = here.node===NETWORK.switchback && here.hops ? NETWORK.switchbackSeconds : 0;
      for (const link of links[here.node]) {
        let cost = here.cost + turn;
        const path = here.path.slice();
        link.points.slice(1).forEach((p,k)=>{
          cost += link[loaded ? "loaded" : "empty"][k];
          path.push({x:p[0], y:p[1], s:cost,
            node:k===link.points.length-2 ? link.to : undefined});
        });
        open.push({node:link.to, cost, hops:here.hops+1, path});
      }
    }
  }
  routes.set(key, found);
  return found;
}
const siteName = k => k<3 ? dumps[k] : faces[k-3].name;
const atSite = k => ({node:siteName(k), lead:0, prefix:[]});
// Localizamos un punto del recorrido en el instante nominal indicado.
function pointAt(path, t) {
  const k = path.findIndex(v=>v.t>=t);
  if (k<=0) return k===0 ? path[0] : path[path.length-1];
  const a=path[k-1], b=path[k], f=(t-a.t)/Math.max(1e-9,b.t-a.t);
  return {x:a.x+f*(b.x-a.x), y:a.y+f*(b.y-a.y), t};
}
// Un camión en ruta sólo puede cambiar de destino al alcanzar el próximo cruce.
function nextJunction(t) {
  const nominal = t.path[t.path.length-1].t;
  const now = (1-Math.max(0,t.left)/t.total)*nominal;
  const k = t.path.findIndex(v=>v.node && v.t>=now);
  const here = {...pointAt(t.path,now), t:0};
  return {
    node:t.path[k].node,
    lead:(t.path[k].t-now)*t.total/nominal,
    prefix:[here, ...t.path.slice(0,k+1).filter(v=>v.t>now).map(v=>({...v, t:v.t-now}))]
  };
}
let state, seed, weight = .2, slack = .1;
function random() {
  seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
const vary = x => x * (.88 + .24 * random());
function log(text) {
  state.history.unshift({minute:state.now, text});
}
function setup() {
  seed = 42;
  state = {
    now:0, hopper:300, down:0, dumpPosition:0, moved:0, received:0,
    history:[], jobs:[], cycle:[], waiting:[], shovels:[], trucks:[], warm:true
  };
  state.shovels = faces.map((f,i)=>({...f,i,down:0,done:0,queue:[],active:null,
    haul:route(f.name,"Planta",true).minutes*60}));
  for (let i=0;i<20;i++) {
    const truck = {id:"V"+String(i+1).padStart(2,"0"),origin:i%3,from:atSite(i%3)};
    state.trucks.push(truck);
    send(truck,i%3);
    truck.left *= random();
  }
  for (let n=0;n<900;n++) tick();
  state.warm = false;
  state.now = state.moved = state.received = 0;
  state.shovels.forEach(s=>s.done=0);
  state.cycle = [];
  state.trucks.forEach(t=>t.start=null);
  seek();
}
function travel(t,i) {
  return t.from.lead + route(t.from.node, faces[i].name).minutes;
}
function send(t,i) {
  const next = route(t.from.node, faces[i].name).path;
  // Unimos lo que falta hasta el cruce con el recorrido hacia la pala elegida.
  const lead = t.from.prefix.length ? t.from.prefix[t.from.prefix.length-1].t : 0;
  t.path = [...t.from.prefix, ...next.map(v=>({...v, t:v.t+lead}))];
  t.i=i;
  t.phase="empty";
  t.left=t.total=Math.max(dt,vary(travel(t,i)));
  t.start=state.now;
}
function backlog() {
  let tons=state.hopper;
  for (const t of state.trucks) {
    if ((t.phase==="haul" || t.phase==="plant") && t.dest===0) tons+=payload;
    if (["empty","queue","load"].includes(t.phase)) tons+=faces[t.i].share*payload;
  }
  return tons;
}
function options(t) {
  const now=state.now;
  const clear=Math.max(0,state.down-now)+backlog()/drain;
  return state.shovels.map(s=>{
    const ahead=state.trucks.filter(v=>v!==t && v.i===s.i && ["queue","empty"].includes(v.phase)).length;
    const arrive=travel(t,s.i);
    const service=(s.load+42)/60;
    const start=Math.max(arrive,(s.active?.left||0)+ahead*service,s.down-now);
    const penalty=s.share*Math.max(0,clear-start-service-s.haul/60);
    const committed=s.done+payload*(ahead+Number(!!s.active));
    const planAt=minutes=>s.target*Math.min(minutes/horizon,1);
    const deficit=Math.min(planAt(now+arrive)-committed,s.target/24);
    const allowed=committed+payload<=(1+slack)*planAt(now+arrive+30)+payload;
    return {i:s.i,name:s.name,up:s.down<=now,allowed,arrive,ahead,start,penalty,
            score:start+weight*penalty,deficit};
  });
}
function proposal(t) {
  const rows=options(t), valid=rows.filter(r=>r.up);
  const base=valid.slice().sort((a,b)=>b.deficit-a.deficit)[0];
  const best=valid.filter(r=>r.allowed).sort((a,b)=>a.score-b.score)[0];
  return {rows,base,best};
}
function decide(t,forced=false) {
  t.phase="pending";
  const {base,best}=proposal(t);
  if (!base) {t.phase="hold";return;}
  if (!state.warm && best && best.i!==base.i && (forced || base.score-best.score>=1)) {
    state.jobs.push({truck:t,created:state.now});
  } else send(t,base.i);
}
function resolve(useAdvice,reason) {
  const job=state.jobs.shift();
  if (!job) return;
  const t=job.truck;
  const {base,best}=proposal(t);
  if (!base) {t.phase="hold";log(t.id+" en espera sin frente disponible");return;}
  const chosen=useAdvice && best ? best : base;
  send(t,chosen.i);
  log(t.id+" → "+chosen.name+" / "+reason+
      " (plan "+base.name+", sugerencia "+(best?.name || "sin opción")+
      ", peso "+weight.toFixed(1)+", holgura "+Math.round(slack*100)+"%)");
}
function stop(index) {
  if(index===0) {
    state.down=state.now+20;
    log("Planta detenida por 20 min");
  } else {
    const s=state.shovels[index-1];
    s.down=state.now+20;
    const affected=state.trucks.filter(t=>t.i===s.i && ["queue","empty"].includes(t.phase));
    s.queue=[];
    log(s.name+" detenida / "+affected.length+" por reasignar");
    for (const t of affected) {
      t.origin=s.i+3;
      t.from = t.phase==="empty" ? nextJunction(t) : atSite(s.i+3);
      decide(t,true);
    }
  }
}
function tick() {
  const S=state;
  if(S.now>=horizon) return;
  S.now=Math.min(horizon,Math.round((S.now+dt)*20)/20);
  if(S.down<=S.now) S.hopper=Math.max(0,S.hopper-dt*drain);
  S.dumpPosition=Math.max(0,S.dumpPosition-dt);
  for(const s of S.shovels) {
    if(s.down>S.now) continue;
    if(!s.active && s.queue.length) {
      const t=s.active=s.queue.shift();
      t.phase="load";
      t.left=vary(s.load/60)+.7;
    }
    if(s.active && (s.active.left-=dt)<=0) {
      const t=s.active;
      s.active=null;
      s.done+=payload;
      S.moved+=payload;
      t.dest=s.share===0 ? 2 : random()<s.share ? 0 : 1;
      t.phase="haul";
      const trip=route(s.name,dumps[t.dest],true);
      t.path=trip.path;
      t.left=t.total=vary(trip.minutes);
    }
  }
  if(!S.dumpPosition && S.waiting.length && S.down<=S.now && S.hopper+payload<=hopperMax) {
    const t=S.waiting.shift();
    S.hopper+=payload;
    S.received+=payload;
    t.phase="dump";
    t.left=S.dumpPosition=1.3;
  }
  for(const t of S.trucks) {
    if(t.phase==="hold") {decide(t);continue;}
    if(!["empty","haul","dump"].includes(t.phase) || (t.left-=dt)>0) continue;
    if(t.phase==="empty") {
      t.phase="queue";
      S.shovels[t.i].queue.push(t);
    } else if(t.phase==="haul") {
      if(t.dest===0) {t.phase="plant";S.waiting.push(t);}
      else {t.phase="dump";t.left=1.3;}
    } else {
      if(t.start!==null) S.cycle.push(S.now-t.start);
      t.origin=t.dest;
      t.from=atSite(t.dest);
      decide(t);
    }
  }
  while(S.jobs.length && (S.now-S.jobs[0].created>=2 || S.now>=horizon)) resolve(false,"Venció la propuesta");
}
function seek() {
  while(!state.jobs.length && state.now<horizon) tick();
}
