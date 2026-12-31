"""Vista navegable de las dependencias del estudio. Requiere Graphviz."""

import json
from pathlib import Path
import subprocess

from definitions import assets, checks, defs

def build_payload() -> dict[str, object]:
    """
    Extrae activos, controles y dependencias del grafo resuelto por Dagster.
    """
    graph = defs.resolve_asset_graph()
    assets: list[dict[str, object]] = []
    checks: list[dict[str, object]] = []
    edges: list[dict[str, str]] = []

    for level, keys in enumerate(graph.toposorted_asset_keys_by_level):
        for key in sorted(keys, key=lambda item: item.to_user_string()):
            node = graph.get(key)
            name = key.to_user_string()
            assets.append(
                {
                    "id": name,
                    "kind": "asset",
                    "level": level,
                    "group": node.group_name,
                    "kinds": sorted(node.kinds),
                    "description": node.description or "Activo de software materializable.",
                    "parents": sorted(parent.to_user_string() for parent in node.parent_keys),
                    "checks": sorted(check.name for check in node.check_keys),
                }
            )
            edges.extend(
                {"from": parent.to_user_string(), "to": name}
                for parent in sorted(node.parent_keys, key=lambda item: item.to_user_string())
            )

            for check_key in sorted(node.check_keys, key=lambda item: item.name):
                check_id = f"check::{name}::{check_key.name}"
                spec = graph.get_check_spec(check_key)
                checks.append(
                    {
                        "id": check_id,
                        "kind": "check",
                        "asset": name,
                        "name": check_key.name,
                        "level": level,
                        "group": node.group_name,
                        "description": spec.description or "Verificación declarada sobre el activo.",
                        "blocking": bool(spec.blocking),
                    }
                )
                edges.append({"from": name, "to": check_id})

    return {
        "assets": assets,
        "checks": checks,
        "edges": edges,
        "groups": sorted(graph.all_group_names),
    }


labels = {
    "model_tests": "Pruebas del motor",
    "training": "Turnos 1 a 8",
    "evaluation": "Turnos 9 a 40",
    "grid": "Calibración",
    "parameters": "Ajuste de la tolva",
    "baseline": "Línea base",
    "shifts": "Políticas",
    "frontier": "Seis pesos",
    "seeds": "Cinco semillas",
    "paired": "Remuestreo",
    "tables": "Consolidación",
    "csv_files": "Ocho tablas",
    "charts": "Diez figuras",
}

controls = {
    spec.asset_key.to_user_string(): spec
    for check in checks
    for spec in check.check_specs
}
graph = [
    'digraph relevo {',
    'graph [bgcolor="#faf9f5", pad=.24, nodesep=.24, ranksep=.32]',
    'node [shape=box, style="rounded,filled", color="#92aaa5", fillcolor="#ffffff",',
    'fontname="Helvetica", fontsize=13, fontcolor="#153639", margin=".16,.10"]',
    'edge [color="#63817e", arrowsize=.65]',
]
info = {}
for asset in assets:
    key = asset.key.to_user_string()
    parents = sorted(parent.to_user_string() for parent in asset.dependency_keys)
    control = controls.get(key)
    border = 'color="#ab561f", fillcolor="#fff1df", penwidth=1.6' if control else ''
    graph.append(f'{key} [id="{key}", label="{labels[key]}", {border}]')
    graph.extend(f'{parent} -> {key}' for parent in parents)
    info[key] = dict(
        title=labels[key],
        description=asset.specs_by_key[asset.key].description,
        parents=parents,
        check=control.description if control else "",
        rule=control.name if control else "",
    )
graph.append("}")
svg = subprocess.check_output(
    ["dot", "-Tsvg"],
    input="\n".join(graph),
    text=True,
)
svg = svg[svg.index("<svg"):]
folder = Path(__file__).resolve().parent / "dag"
folder.mkdir(exist_ok=True)
(folder / "relevo.svg").write_text(svg, encoding="utf-8")
payload = build_payload()
for item in payload["assets"]:
    item["label"] = labels.get(item["id"], item["id"])

page = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dagster Asset Graph | Relevo</title>
<style>
:root{--bg:#f7f7fb;--panel:#fff;--ink:#20212b;--muted:#6d6e7b;--line:#dedee8;--purple:#5b3fd3;--purple2:#7357e8;--asset:#f0edff;--check:#e8faf1;--green:#198754;--shadow:0 12px 35px rgba(40,32,80,.09)}
*{box-sizing:border-box}html,body{margin:0;min-height:100%;background:var(--bg);color:var(--ink);font:14px/1.45 Inter,ui-sans-serif,system-ui,-apple-system,sans-serif}
button,input{font:inherit}.shell{min-height:100vh;display:grid;grid-template-rows:58px 1fr}
.topbar{display:flex;align-items:center;gap:14px;padding:0 18px;background:#251b45;color:#fff;border-bottom:1px solid #403365}
.mark{width:30px;height:30px;border-radius:8px;display:grid;place-items:center;background:linear-gradient(135deg,#8d73ff,#5b3fd3);font-weight:900}
.topbar strong{font-size:15px}.crumb{color:#bdb4df}.stats{margin-left:auto;display:flex;gap:8px}.stat{background:#3b2d62;border:1px solid #574679;border-radius:20px;padding:5px 10px;font-size:12px}
.workspace{display:grid;grid-template-columns:240px minmax(620px,1fr) 310px;min-height:0}
.rail,.detail{background:var(--panel);padding:18px;overflow:auto}.rail{border-right:1px solid var(--line)}.detail{border-left:1px solid var(--line)}
.eyebrow{font-size:10px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 8px}h1{font-size:17px;margin:0 0 4px}.rail p{color:var(--muted);font-size:12px;margin:0 0 18px}
.search{width:100%;border:1px solid var(--line);border-radius:8px;padding:9px 10px;margin-bottom:18px}.filter{display:flex;align-items:center;gap:8px;width:100%;border:0;background:none;padding:8px 6px;border-radius:7px;cursor:pointer;color:var(--ink);text-align:left}.filter:hover,.filter.active{background:#f0edff;color:#4930bb}.dot{width:9px;height:9px;border-radius:50%;background:var(--purple)}.dot.check{background:var(--green)}
.canvas-wrap{position:relative;overflow:auto;background-image:radial-gradient(#d7d7e2 1px,transparent 1px);background-size:20px 20px}.canvas{position:relative;min-width:930px;min-height:610px;padding:76px 60px}
.group{position:absolute;border:1px dashed #bdb6df;background:rgba(240,237,255,.42);border-radius:14px}.group-label{position:absolute;top:-25px;left:3px;color:#665a91;font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.08em}
.node{position:absolute;width:215px;min-height:92px;border:1px solid #bbb3e5;border-radius:10px;background:var(--panel);box-shadow:var(--shadow);padding:13px 14px;cursor:pointer;z-index:2;transition:.15s transform,.15s border-color}.node:hover,.node.selected{transform:translateY(-2px);border-color:var(--purple)}.node.dim{opacity:.2}.node-kind{display:flex;align-items:center;gap:6px;color:var(--purple);font-size:10px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.node h2{font:700 14px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace;margin:7px 0 6px;overflow-wrap:anywhere}.chips{display:flex;flex-wrap:wrap;gap:4px}.chip{font-size:10px;background:var(--asset);color:#4c3b99;border-radius:10px;padding:2px 7px}
.check-node{position:absolute;width:190px;border:1px solid #9ed4b9;background:#f4fff9;border-radius:9px;padding:10px 12px;cursor:pointer;z-index:2;box-shadow:var(--shadow)}.check-node.selected{outline:2px solid #49a878}.check-node.dim{opacity:.2}.check-node h2{font:700 12px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace;margin:4px 0}.check-symbol{color:var(--green);font-weight:900}
svg.edges{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none}.edge{fill:none;stroke:#8c83b4;stroke-width:2}.edge.check{stroke:#78b798;stroke-dasharray:5 4}
.empty{display:grid;place-items:center;height:100%;color:var(--muted);text-align:center}.detail h2{font-size:17px;overflow-wrap:anywhere}.detail dl{display:grid;grid-template-columns:85px 1fr;gap:8px;margin-top:18px}.detail dt{color:var(--muted)}.detail dd{margin:0}.detail code{font-size:11px;background:#f1f1f6;padding:2px 5px;border-radius:4px}.callout{margin-top:18px;border-left:3px solid var(--purple);background:#f4f1ff;padding:10px 12px;font-size:12px}
.legend{position:absolute;bottom:18px;left:22px;background:#fff;border:1px solid var(--line);border-radius:9px;padding:9px 12px;display:flex;gap:14px;font-size:11px;z-index:5;box-shadow:var(--shadow)}
@media(max-width:920px){.workspace{grid-template-columns:1fr}.rail,.detail{border:0;border-bottom:1px solid var(--line)}.canvas-wrap{min-height:560px}.stats{display:none}}
.shell{height:100dvh;min-height:0}.workspace{grid-template-columns:218px minmax(0,1fr) 280px}
.canvas-wrap{overflow:hidden}.viewport{position:absolute;inset:0;overflow:auto;cursor:grab;touch-action:pan-x pan-y}
.canvas{padding:0;min-width:0;min-height:0;transform-origin:top left}
.node,.check-node{font:inherit;text-align:left;color:inherit;height:95px;min-height:0}
.check-node{width:215px;height:68px}.check-node h2{overflow-wrap:anywhere;margin:2px 0}
.node.selected{box-shadow:0 0 0 2px var(--purple)}.node-kind{font-size:9px}.chip{font-size:11px}
.edge.focus{stroke:var(--purple);stroke-width:3}.detail dd{overflow-wrap:anywhere}
.detail dl{grid-template-columns:75px minmax(0,1fr)}.link,.download{cursor:pointer;border:0;padding:0;background:none;color:var(--purple);font:12px/1.6 monospace;overflow-wrap:anywhere;text-align:left}
.link{display:block}.link:hover{text-decoration:underline}.download{display:inline-block;margin:20px 6px}
.zoom{position:absolute;right:12px;bottom:12px;display:flex;border:1px solid var(--line);border-radius:8px;background:white;box-shadow:var(--shadow);overflow:hidden;z-index:6}
.zoom button{cursor:pointer;border:0;background:white;padding:8px 11px;color:#4930bb}
.zoom button:hover{background:var(--asset)}.legend{left:12px;bottom:12px;gap:8px;pointer-events:none}
@media(max-width:1000px){.workspace{grid-template-columns:176px minmax(0,1fr) 205px}.legend{display:none}.detail,.rail{padding:12px}.detail dl{display:block}.detail dt{margin-top:12px}.canvas-wrap{min-height:0}.stats{display:flex}}
@media(max-width:740px){.workspace{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(245px,1fr) 188px}
.topbar{gap:7px;padding:0 10px;font-size:12px}.topbar strong{font-size:13px}.shell{grid-template-rows:48px 1fr}
.rail{padding:7px;display:flex;flex-wrap:wrap;align-items:center}.rail h1,.rail p,.rail .eyebrow,.download,.stats{display:none}
.rail .filter{font-size:11px;padding:5px;width:auto;white-space:nowrap}.rail .dot{width:6px;height:6px}
.search{margin:0 0 4px;padding:6px;font-size:16px}#groups{display:flex;overflow:auto;width:100%}
.detail{font-size:13px}.detail h2,.detail p{margin:4px 0}.detail dl{display:grid;margin-top:10px}.detail dt{margin:0}
.shell{min-height:610px}}
</style></head><body><div class="shell"><header class="topbar"><span class="mark">D</span><strong>Dagster</strong><span class="crumb">/ Asset Graph / relevo</span><div class="stats"><span class="stat" id="asset-count"></span><span class="stat" id="check-count"></span></div></header>
<div class="workspace"><aside class="rail"><div class="eyebrow">Definición publicada</div><h1>Asset Graph</h1><p>Dependencias y controles del trabajo <code>relevo</code>.</p><input class="search" id="search" type="search" placeholder="Buscar activo o check..."><div class="eyebrow">Mostrar</div><button class="filter active" data-filter="all"><span class="dot"></span>Todo el grafo</button><button class="filter" data-filter="asset"><span class="dot"></span>Activos</button><button class="filter" data-filter="check"><span class="dot check"></span>Asset checks</button><div class="eyebrow" style="margin-top:20px">Grupos</div><div id="groups"></div><a class="download" href="relevo.svg" download>Descargar SVG</a></aside>
<main class="canvas-wrap"><div class="viewport"><div class="canvas" id="canvas"><svg class="edges" id="edges"><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#8c83b4"/></marker></defs></svg></div></div><div class="legend"><span>▭ activo materializable</span><span style="color:#198754">◆ check</span><span>→ dependencia</span></div><div class="zoom"><button id="out" aria-label="Alejar">−</button><button id="fit">Ajustar</button><button id="in" aria-label="Acercar">+</button></div></main>
<aside class="detail" id="detail" aria-live="polite"><div class="empty"><div><strong>Selecciona una entidad</strong><p>Revisa dependencias, grupo, tipos y verificaciones.</p></div></div></aside></div></div>
<script>const DATA=__PAYLOAD__;const canvas=document.getElementById('canvas'),svg=document.getElementById('edges'),detail=document.getElementById('detail'),search=document.getElementById('search');const all=[...DATA.assets,...DATA.checks];let filter='all',group='all',selected=null;
document.getElementById('asset-count').textContent=`${DATA.assets.length} assets`;document.getElementById('check-count').textContent=`${DATA.checks.length} checks`;
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
const groupName=g=>({preparacion:'Preparación',calibracion:'Calibración',simulacion:'Simulación',resultados:'Resultados'}[g]||g);
function drawGroups(){const gs=document.getElementById('groups');gs.innerHTML='<button class="filter active" data-group="all">Todos los grupos</button>'+DATA.groups.map(g=>`<button class="filter" data-group="${esc(g)}">${esc(groupName(g))}</button>`).join('');gs.querySelectorAll('[data-group]').forEach(b=>b.onclick=()=>{group=b.dataset.group;gs.querySelectorAll('button').forEach(x=>x.classList.toggle('active',x===b));applyFilter(true)})}
const viewport=document.querySelector('.viewport');
const positions={}, nodes=new Map(), entities=new Map(all.map(n=>[n.id,n]));
const levels=Array.from(new Set(DATA.assets.map(n=>n.level)));
const width=levels.length*294+52,height=815;
canvas.style.width=width+'px';canvas.style.height=height+'px';
for(const level of levels){
 const column=DATA.assets.filter(n=>n.level===level);
 column.forEach((n,i)=>{
  const y=column.length===1?320:column.length===2?165+i*155:130+i*151;
  positions[n.id]={x:60+level*294,y};
 });
}
for(const n of DATA.checks){
 const p=positions[n.asset];
 positions[n.id]={x:p.x,y:p.y+115};
}
function draw(){
 for(const g of DATA.groups){
  const members=all.filter(n=>n.group===g);
  const xs=members.map(n=>positions[n.id].x), ys=members.map(n=>positions[n.id].y);
  const box=document.createElement('div');
  box.className='group';
  Object.assign(box.style,{left:Math.min(...xs)-22+'px',top:Math.min(...ys)-24+'px',
    width:Math.max(...xs)-Math.min(...xs)+259+'px',height:Math.max(...ys)-Math.min(...ys)+143+'px'});
  box.innerHTML='<span class="group-label">'+esc(groupName(g))+'</span>';
  canvas.append(box);
 }
 for(const n of all){
  const el=document.createElement('button'),p=positions[n.id];
  el.className=n.kind==='asset'?'node':'check-node';
  el.dataset.id=n.id;el.style.left=p.x+'px';el.style.top=p.y+'px';
  el.innerHTML=n.kind==='asset'?
   '<div class="node-kind">▭ Software-defined asset</div><h2>'+esc(n.id)+'</h2><div class="chips">'+n.kinds.map(k=>'<span class="chip">'+esc(k)+'</span>').join('')+'</div>':
   '<span class="check-symbol">◆ Asset check</span><h2>'+esc(n.name)+'</h2>';
  el.onclick=()=>select(n);canvas.append(el);nodes.set(n.id,el);
 }
 for(const e of DATA.edges){
  const a=positions[e.from],b=positions[e.to],check=e.to.startsWith('check::');
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');
  const x=a.x+215,y=a.y+47,Y=b.y+47,m=(x+b.x)/2;
  let line='M'+x+' '+y+' C'+m+' '+y+','+m+' '+Y+','+b.x+' '+Y;
  if(check) line='M'+(a.x+108)+' '+(a.y+95)+' V'+b.y;
  else if(b.x-a.x>590){
   const lane=a.y<300?54:776;
   line='M'+x+' '+y+' H'+(x+22)+' V'+lane+' H'+(b.x-55)+' V'+Y+' H'+b.x;
  }else if(b.x-a.x>300){
   const lane=a.y<320?Math.min(a.y+44,292):a.y+87;
   line='M'+x+' '+y+' L'+(x+38)+' '+lane+' H'+(b.x-40)+' Q'+(b.x-22)+' '+lane+' '+(b.x-22)+' '+Y+' H'+b.x;
  }
  path.setAttribute('d',line);path.setAttribute('class','edge'+(check?' check':''));
  if(!check)path.setAttribute('marker-end','url(#arrow)');
  path.dataset.from=e.from;path.dataset.to=e.to;svg.append(path);
 }
}
let scale=1;
function center(id){
 const p=positions[id];
 viewport.scrollLeft=(p.x+108)*scale-viewport.clientWidth/2;
 viewport.scrollTop=(p.y+50)*scale-viewport.clientHeight/2;
}
function zoom(value,id){
 scale=Math.max(.1,Math.min(1.5,value));
 canvas.style.zoom=scale;
 canvas.style.marginTop=Math.max(0,(viewport.clientHeight/scale-height)/2)+'px';
 canvas.style.marginLeft=Math.max(0,(viewport.clientWidth/scale-width)/2)+'px';
 if(id)center(id);
}
document.getElementById('fit').onclick=()=>zoom(Math.min(viewport.clientWidth/width,viewport.clientHeight/height));
window.addEventListener('resize',()=>zoom(scale,selected));
document.getElementById('in').onclick=()=>zoom(scale*1.3,selected);
document.getElementById('out').onclick=()=>zoom(scale/1.3,selected);
let drag;
viewport.onpointerdown=e=>{
 if(e.pointerType==='touch'||e.target.closest('button'))return;
 drag=[e.clientX+viewport.scrollLeft,e.clientY+viewport.scrollTop];
 viewport.setPointerCapture(e.pointerId);
};
viewport.onpointermove=e=>{if(drag){viewport.scrollLeft=drag[0]-e.clientX;viewport.scrollTop=drag[1]-e.clientY}};
viewport.onlostpointercapture=()=>drag=null;
function links(ids){
 return ids.map(id=>'<button class="link" data-ref="'+esc(id)+'">'+esc(entities.get(id).name||id)+'</button>').join('')||'Ninguno';
}
function select(n,move=false){
 selected=n.id;
 nodes.forEach((el,id)=>el.classList.toggle('selected',id===selected));
 svg.querySelectorAll('.edge').forEach(e=>e.classList.toggle('focus',[e.dataset.from,e.dataset.to].includes(selected)));
 const asset=n.kind==='asset';
 const downstream=DATA.assets.filter(a=>a.parents.includes(n.id)).map(a=>a.id);
 const controls=DATA.checks.filter(c=>c.asset===n.id).map(c=>c.id);
 detail.innerHTML='<div class="eyebrow">'+(asset?'Software-defined asset':'Asset check')+'</div><h2>'+esc(n.name||n.id)+'</h2>'+
  (asset?'<strong>'+esc(n.label)+'</strong>':'')+'<p>'+esc(n.description)+'</p><dl><dt>Grupo</dt><dd>'+esc(groupName(n.group))+'</dd>'+
  (asset?'<dt>Kinds</dt><dd>'+n.kinds.map(k=>'<code>'+esc(k)+'</code>').join(' ')+'</dd><dt>Upstream</dt><dd>'+links(n.parents)+'</dd><dt>Downstream</dt><dd>'+links(downstream)+'</dd><dt>Checks</dt><dd>'+links(controls)+'</dd>':
  '<dt>Activo</dt><dd>'+links([n.asset])+'</dd><dt>Bloqueante</dt><dd>'+(n.blocking?'Sí':'No')+'</dd>')+'</dl>'+
  (n.blocking?'<div class="callout">Si falla este control, se detienen los cálculos que dependen del activo.</div>':'');
 detail.scrollTop=0;
 detail.querySelectorAll('[data-ref]').forEach(b=>b.onclick=()=>{
  if(nodes.get(b.dataset.ref).classList.contains('dim')){
   search.value='';group=filter='all';drawGroups();
   document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x.dataset.filter==='all'));
   applyFilter();
  }
  select(entities.get(b.dataset.ref),true);
 });
 if(move||scale<.45)zoom(scale<.45 ? .85 : scale,selected);
}
function applyFilter(move=false){
 const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const q=normalize(search.value.trim());
 const matches=all.filter(n=>(filter==='all'||filter===n.kind)&&(group==='all'||group===n.group)&&
  normalize([n.name||n.id,n.label,n.description,n.group,...(n.kinds||[])].join(' ')).includes(q));
 nodes.forEach((el,id)=>el.classList.toggle('dim',!matches.includes(entities.get(id))));
 svg.querySelectorAll('.edge').forEach(e=>{
  e.style.opacity=[e.dataset.from,e.dataset.to].some(id=>nodes.get(id).classList.contains('dim'))?'.1':'1';
 });
 if(move&&matches.length)select(matches[0],true);
 if(!matches.length)detail.innerHTML='<div class="empty">Sin coincidencias</div>';
}
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{
 filter=b.dataset.filter;
 document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));
 applyFilter(true);
});
search.oninput=()=>applyFilter(true);
drawGroups();draw();zoom(viewport.clientWidth<500 ? .8 : .92);select(entities.get('shifts')||DATA.assets[0],true);
</script></body></html>"""
(folder / "index.html").write_text(
    page.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")),
    encoding="utf-8",
)
