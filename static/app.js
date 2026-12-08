/* V1 presentation retained. All editing is local; only explicit buttons call NFP. */
'use strict';
const $ = id => document.getElementById(id);
const cv = $('cv'), cx = cv.getContext('2d');
let A = [], B = [], response = null, presets = [];
let viewport = {s:40, ox:-1, oy:-1};
let drawing = null, drawingBackup = null, drawingPresetBackup = null, editTarget = null, drag = null;
let revision = 0, busy = false, renderPending = false, probeOffset = [0,0];
let capabilities = null;
const clone = x => JSON.parse(JSON.stringify(x));
const qB = () => Number($('rotB').value);
const rotate = (p,q) => {
  const [x,y] = p;
  return [[x,y],[-y,x],[-x,-y],[y,-x]][((q%4)+4)%4];
};
const part = k => k==='A' ? A : B;
const displayPart = k => {
  if(response) return response[k==='A' ? 'displayA' : 'displayB'];
  return k==='A' ? A : B.map(p=>rotate(p,qB()));
};
const TX = (p,v=viewport) => [35+(p[0]-v.ox)*v.s,cv.height-35-(p[1]-v.oy)*v.s];

function tell(text,error=false){
  $('status').textContent=text;
  $('status').classList.toggle('error',error);
}
function scheduleDraw(){
  if(renderPending) return;
  renderPending=true;
  requestAnimationFrame(()=>{renderPending=false;draw();});
}
function pointer(e){
  const r=cv.getBoundingClientRect();
  return [(e.clientX-r.left)*cv.width/r.width,(e.clientY-r.top)*cv.height/r.height];
}
function world(e){
  const [x,y]=pointer(e);
  let p=[(x-35)/viewport.s+viewport.ox,(cv.height-35-y)/viewport.s+viewport.oy];
  if($('snap').checked) p=p.map(v=>Math.round(v*10)/10);
  return p.map(v=>Number(v.toFixed(8)));
}
function fitView(){
  const points=[...A,...B.map(p=>rotate(p,qB())),[0,0]];
  if(response) response.nfp.forEach(r=>points.push(...r.shell));
  if(!points.length) return;
  let xmin=Infinity,ymin=Infinity,xmax=-Infinity,ymax=-Infinity;
  points.forEach(([x,y])=>{xmin=Math.min(xmin,x);ymin=Math.min(ymin,y);xmax=Math.max(xmax,x);ymax=Math.max(ymax,y);});
  const w=Math.max(xmax-xmin,1),h=Math.max(ymax-ymin,1);
  const s=Math.min((cv.width-70)/w,(cv.height-70)/h);
  viewport={s,ox:xmin-(cv.width-70-w*s)/(2*s),oy:ymin-(cv.height-70-h*s)/(2*s)};
  scheduleDraw();
}
function addPath(points,offset=[0,0]){
  points.forEach((p,i)=>{
    const q=TX([p[0]+offset[0],p[1]+offset[1]]);
    i?cx.lineTo(...q):cx.moveTo(...q);
  });
  cx.closePath();
}
function path(points,offset=[0,0]){cx.beginPath();addPath(points,offset);}
function draw(){
  cx.clearRect(0,0,cv.width,cv.height);
  if(response && $('showNfp').checked){
    response.nfp.forEach(r=>{
      cx.beginPath();addPath(r.shell);r.holes.forEach(h=>addPath(h));
      cx.fillStyle='rgba(43,79,208,.14)';cx.fill('evenodd');
      cx.strokeStyle='#2b4fd0';cx.lineWidth=1.8;cx.stroke();
    });
  }
  if(response && $('previewSums').checked){
    cx.strokeStyle='rgba(43,79,208,.19)';cx.lineWidth=.6;
    response.pairSums.forEach(p=>{path(p);cx.stroke();});
  }
  const offset=$('probe').checked?probeOffset:[0,0];
  if(response && $('showPieces').checked){
    cx.setLineDash([4,3]);cx.strokeStyle='#c94f7c';cx.lineWidth=.9;
    response.piecesA.forEach(p=>{path(p);cx.stroke();});
    response.piecesB.forEach(p=>{path(p,offset);cx.stroke();});
    cx.setLineDash([]);
  }
  for(const k of ['A','B']){
    const points=displayPart(k), off=k==='B'?offset:[0,0];
    if(!points.length) continue;
    path(points,off);
    cx.fillStyle=k==='A'?'rgba(18,18,28,.13)':'rgba(192,57,43,.13)';cx.fill();
    cx.strokeStyle=k==='A'?'#12121c':'#c0392b';cx.lineWidth=1.7;cx.stroke();
    if(drawing===k || editTarget===k){
      points.forEach(p=>{const t=TX([p[0]+off[0],p[1]+off[1]]);cx.beginPath();cx.arc(...t,3.5,0,2*Math.PI);cx.fillStyle='#2b4fd0';cx.fill();});
    }
  }
  if($('probe').checked && response){
    const [x,y]=TX(probeOffset);
    cx.strokeStyle='#c0392b';cx.lineWidth=1.4;cx.beginPath();
    cx.moveTo(x-5,y);cx.lineTo(x+5,y);cx.moveTo(x,y-5);cx.lineTo(x,y+5);cx.stroke();
  }
}
function clearMetrics(){
  $('geo').replaceChildren();$('tim').replaceChildren();$('bar').replaceChildren();
  $('barlab').textContent='';$('comparison').replaceChildren();$('execution').replaceChildren();
  $('executionNote').textContent='Compute an NFP to inspect exact checks, reuse and fast paths.';
}
function invalidate(message='Shape or settings changed — click compute NFP.'){
  revision++;response=null;probeOffset=[0,0];clearMetrics();
  tell(message);scheduleDraw();
}
function syncEditors(){
  for(const k of ['A','B']) $('coords'+k).value=JSON.stringify(part(k));
}
function markCustom(){ $('preset').value='custom'; }
function setPart(k,p,fit=true){
  if(k==='A') A=clone(p);else B=clone(p);
  stopEditing();markCustom();invalidate();syncEditors();
  if(fit) fitView();
}
function stopEditing(){
  drawing=null;drawingBackup=null;drawingPresetBackup=null;editTarget=null;drag=null;
  $('drawActions').hidden=true;
  ['drawA','drawB'].forEach(id=>$(id).classList.remove('draw'));
  ['editA','editB'].forEach(id=>$(id).setAttribute('aria-pressed','false'));
}
function beginDraw(k){
  if(busy) return;
  if(drawing) cancelDraw();
  const previousPreset=$('preset').value;
  stopEditing();drawing=k;drawingBackup=clone(part(k));drawingPresetBackup=previousPreset;markCustom();
  if(k==='A') A=[];else B=[];
  $('probe').checked=false;
  $('draw'+k).classList.add('draw');$('drawActions').hidden=false;
  invalidate(`Drawing ${k}: click vertices; right-click or Enter finishes; Esc cancels. The view stays fixed.`);
  syncEditors();
}
function finishDraw(){
  if(!drawing) return;
  if(part(drawing).length<3){tell('Add at least 3 vertices before finishing.',true);return;}
  const name=drawing;stopEditing();syncEditors();
  invalidate(`${name} is ready. Click compute NFP to validate and calculate.`);
}
function cancelDraw(){
  if(!drawing) return;
  if(drawing==='A') A=drawingBackup;else B=drawingBackup;
  const previousPreset=drawingPresetBackup;
  stopEditing();$('preset').value=previousPreset||'custom';syncEditors();invalidate('Drawing cancelled. Previous polygon restored.');
}
function setEdit(k){
  if(busy) return;
  if(drawing) cancelDraw();
  const was=editTarget===k;stopEditing();
  editTarget=was?null:k;$('probe').checked=false;probeOffset=[0,0];
  $('edit'+k).setAttribute('aria-pressed',String(!was));
  tell(was?'Click compute NFP when ready.':`Editing ${k}: drag the blue vertex handles. No NFP is calculated while dragging.`);
  scheduleDraw();
}
function nearest(k,e){
  const p=pointer(e),points=displayPart(k);
  let best=-1,dist=12*12;
  points.forEach((v,i)=>{const q=TX(v),d=(p[0]-q[0])**2+(p[1]-q[1])**2;if(d<dist){best=i;dist=d;}});
  // A computed display may have normalized/reordered points; use raw coordinates for editing.
  return best;
}
cv.addEventListener('pointerdown',e=>{
  if(busy || e.button!==0) return;
  if(drawing){
    if(part(drawing).length>=128){tell('The low-load UI allows up to 128 vertices per polygon.',true);return;}
    const p=world(e);part(drawing).push(drawing==='B'?rotate(p,-qB()):p);
    revision++;syncEditors();scheduleDraw();return;
  }
  if(editTarget){
    if(response){invalidate('Drag a vertex, then click compute NFP.');}
    const index=nearest(editTarget,e);
    if(index>=0){drag={k:editTarget,index};cv.setPointerCapture(e.pointerId);}
    return;
  }
  if($('probe').checked && response){
    probeOffset=world(e);scheduleDraw();
    const classification=classifyTranslation(probeOffset,response.nfp);
    tell(`B translation (${probeOffset.map(v=>v.toFixed(3)).join(', ')}): ${classification}. Visual probe only.`);
  }
});
cv.addEventListener('pointermove',e=>{
  if(!drag || busy) return;
  const p=world(e);part(drag.k)[drag.index]=drag.k==='B'?rotate(p,-qB()):p;
  revision++;response=null;markCustom();clearMetrics();syncEditors();scheduleDraw();
  tell(`Editing ${drag.k} — click compute NFP after the adjustment.`);
});
cv.addEventListener('pointerup',()=>{drag=null;});
cv.addEventListener('pointercancel',()=>{drag=null;});
cv.addEventListener('contextmenu',e=>{e.preventDefault();finishDraw();});
document.addEventListener('keydown',e=>{
  if(['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)) return;
  if(e.key==='Enter' && drawing){e.preventDefault();finishDraw();}
  if(e.key==='Escape'){cancelDraw();stopEditing();scheduleDraw();}
  if((e.key==='Backspace'||e.key==='Delete') && drawing){e.preventDefault();$('undoDraw').click();}
});
$('drawA').onclick=()=>beginDraw('A');$('drawB').onclick=()=>beginDraw('B');
$('editA').onclick=()=>setEdit('A');$('editB').onclick=()=>setEdit('B');
$('finishDraw').onclick=finishDraw;$('cancelDraw').onclick=cancelDraw;
$('undoDraw').onclick=()=>{if(drawing){part(drawing).pop();revision++;syncEditors();scheduleDraw();}};
$('fit').onclick=fitView;
['showNfp','showPieces'].forEach(id=>$(id).onchange=scheduleDraw);
$('probe').onchange=()=>{stopEditing();probeOffset=[0,0];scheduleDraw();tell('Placement probe: compute an NFP, then click the canvas. No extra calculation is requested.');};

function readInput(){
  return {A:clone(A),B:clone(B),decomposer:$('decomposer').value,union:$('union').value,
    union_mode:$('unionMode').value,rotB:qB(),scale:Number($('scale').value),
    dedup:$('dedup').checked,prune:$('prune').checked,
    reuse_preparation:$('reusePrep').checked,reuse_result:$('reuseResult').checked,
    preview_sums:$('previewSums').checked};
}
['decomposer','union','unionMode','rotB','scale','dedup','prune','reusePrep','reuseResult','previewSums'].forEach(id=>{
  $(id).onchange=()=>{if(drawing) cancelDraw();stopEditing();invalidate();if(id==='rotB') fitView();};
});
function setBusy(value){
  busy=value;
  document.querySelectorAll('button,select,input,textarea').forEach(el=>{
    if(value){el.dataset.previousDisabled=String(el.disabled);el.disabled=true;}
    else{el.disabled=el.dataset.previousDisabled==='true';delete el.dataset.previousDisabled;}
  });
  $('go').textContent=value?'calculating…':'compute NFP';
}
async function post(url,body){
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),20000);
  try{
    const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:controller.signal});
    const d=await r.json();if(!r.ok || d.error) throw new Error(d.error||`HTTP ${r.status}`);return d;
  }catch(e){
    if(e.name==='AbortError') throw new Error('The request timed out. Reduce complexity; the server may still be finishing its native union call.');
    throw e;
  }finally{clearTimeout(timer);}
}
function table(id,rows){
  const target=$(id);target.replaceChildren();
  rows.forEach(([label,value,bold])=>{
    const tr=document.createElement('tr');
    for(const text of [label,value]){
      const td=document.createElement('td');td.textContent=String(text);if(bold) td.style.fontWeight='700';tr.appendChild(td);
    }
    target.appendChild(tr);
  });
}
const ms=x=>Number(x).toFixed(3)+' ms';
function metrics(s,clientMs){
  table('geo',[
    ['vertices  N_A / N_B',`${s.NA} / ${s.NB}`],['reflex    r_A / r_B',`${s.rA} / ${s.rB}`],
    ['pieces    m / n',`${s.m} / ${s.n}`],['convex sums m·n',s.raw_pairs],
    ['fed to union / edges',`${s.fed} / ${s.edges}`],['dedup / pruned',`${s.deduped} / ${s.pruned}`],
    ['regions / holes',`${s.regions} / ${s.holes}`],['NFP area',Number(s.area).toPrecision(7)]
  ]);
  const reused=s.result_cache_hit;
  table('tim',[
    ['validate input',`${ms(s.t_validate_ms)} (${s.validation_hits||0}/2 reused)`],['prepare + reuse',`${ms(s.t_prepare_ms)} (${s.preparation_hits}/2 cached)`],
    ['minkowski sums',reused?'reused':ms(s.t_minkowski_ms)],['filter',reused?'reused':ms(s.t_filter_ms)],
    ['union + geometry',reused?'reused':(s.boolean_bypassed?'bypassed (one region)':ms(s.t_union_ms))],
    ['output conversion',ms(s.t_output_ms)],['NFP STAGES',reused?'cached result':ms(s.t_amortised_ms),true],
    ['THIS REQUEST',ms(s.t_request_ms),true],['browser round trip',ms(clientMs)]
  ]);
  table('execution',[
    ['backend',s.backend_version||'1.1'],['input checks reused',`${s.validation_hits||0} / 2`],
    ['convex kernels evaluated',s.kernel_evaluations??s.raw_pairs],['translated templates reused',s.template_reuse||0],
    ['rectangle shortcut',s.rectangle_pair_fast_path?'yes':'no'],
    ['bulk GEOS conversion',s.bulk_union_input?'yes':'no'],
    ['NFP result reuse',s.result_cache_mode||'none']
  ]);
  $('executionNote').textContent=`Partition validation: ${s.partition_check||'coverage check'}. Integer predicates are exact for the quantized input; Boolean output retains finite-precision limits. All ${s.raw_pairs} component pairs are represented.`;
  const tot=s.t_minkowski_ms+s.t_filter_ms+s.t_union_ms||1;
  $('bar').replaceChildren();
  if(!reused) [[s.t_minkowski_ms,'#12121c'],[s.t_filter_ms,'#c94f7c'],[s.t_union_ms,'#2b4fd0']].forEach(([v,color])=>{
    const bar=document.createElement('i');bar.style.width=100*v/tot+'%';bar.style.background=color;$('bar').appendChild(bar);
  });
  $('barlab').textContent=reused?'Cache hit — not a fresh NFP benchmark.':
    `NFP stages — minkowski ${(100*s.t_minkowski_ms/tot).toFixed(0)}%, filter ${(100*s.t_filter_ms/tot).toFixed(0)}%, union ${(100*s.t_union_ms/tot).toFixed(0)}%. One run.`;
}
$('go').onclick=async()=>{
  if(busy) return;
  if(drawing){finishDraw();if(drawing) return;}
  if(A.length<3 || B.length<3){tell('Both polygons need at least 3 vertices.',true);return;}
  const input=readInput(),token=revision;
  stopEditing();setBusy(true);tell('Calculating one NFP…');
  const t0=performance.now();
  try{
    const result=await post('/api/nfp',input);
    if(token!==revision){tell('Input changed. The older result was discarded.');return;}
    response=result;probeOffset=[0,0];metrics(result.stats,performance.now()-t0);fitView();
    const s=result.stats;
    let text=s.result_cache_hit?'NFP restored from cache.':'NFP calculated.';
    text+=` ${s.m} × ${s.n} convex pieces; ${s.holes} hole(s) preserved.`;
    if(input.preview_sums) text+=` Showing ${s.preview_shown}/${s.preview_total} pair sums.`;
    if(s.prune_limited) text+=' Pruning stopped at its work limit; remaining sums were retained.';
    tell(text);
  }catch(e){response=null;clearMetrics();scheduleDraw();tell(e.message,true);}
  finally{setBusy(false);}
};
$('clearCache').onclick=async()=>{
  if(busy) return;setBusy(true);
  try{await post('/api/cache/clear',{});invalidate('Caches cleared. The next calculation prepares the shapes again.');}
  catch(e){tell(e.message,true);}finally{setBusy(false);}
};
$('compareBtn').onclick=async()=>{
  if(busy) return;
  if(drawing){tell('Finish drawing before comparing algorithms.',true);return;}
  setBusy(true);tell('Comparing three decompositions once each, plus a GEOS reference…');
  try{
    const d=await post('/api/compare',readInput());
    const t=document.createElement('table'),head=document.createElement('tr');
    ['method','pieces','sums','request','vs reference'].forEach(text=>{const th=document.createElement('th');th.textContent=text;head.appendChild(th);});
    t.appendChild(head);
    d.rows.forEach(r=>{
      const tr=document.createElement('tr');
      const values=r.error?[r.decomposer,'—','—','—',r.error]:[r.decomposer,`${r.m} × ${r.n}`,r.raw_pairs,ms(r.t_request_ms),r.agrees?'within tolerance':'DIFFERS'];
      values.forEach(text=>{const td=document.createElement('td');td.textContent=text;tr.appendChild(td);});t.appendChild(tr);
    });
    const note=document.createElement('div');note.className='hint';
    note.textContent=`Reference: ${d.reference}. ${d.note} Agreement is not a proof of exactness.`;
    $('comparison').replaceChildren(t,note);tell('Comparison complete. The canvas still shows your last explicitly computed NFP.');
  }catch(e){tell(e.message,true);}finally{setBusy(false);}
};

$('benchmarkBtn').onclick=async()=>{
  if(busy) return;
  if(drawing){tell('Finish drawing before comparing backends.',true);return;}
  setBusy(true);tell('Comparing previous and enhanced backends: 3 matched samples per version, result caches off…');
  try{
    const d=await post('/api/benchmark',readInput());
    const t=document.createElement('table');
    const rows=[['backend','median full request'],['previous 1.1',ms(d.previous_ms)],['enhanced 1.2',ms(d.enhanced_ms)]];
    for(const row of rows){
      const tr=document.createElement('tr');
      row.forEach(text=>{const td=document.createElement('td');td.textContent=text;tr.appendChild(td);});t.appendChild(tr);
    }
    const note=document.createElement('div');note.className='hint';
    const delta=d.agrees?`Observed ratio: ${d.speedup.toFixed(2)}× (previous / enhanced; >1 means faster).`:'Geometry comparison FAILED — do not interpret a speed ratio as success.';
    note.textContent=`${delta} ${d.mode} mode; ${d.repeats} samples/version; ${d.warmups_excluded} warm-ups excluded. Geometry ${d.agrees?'within tolerance':'DIFFERS'}. ${d.note}`;
    $('comparison').replaceChildren(t,note);
    tell('Backend comparison complete. The canvas still shows your last explicitly computed NFP.',!d.agrees);
  }catch(e){tell(e.message,true);}finally{setBusy(false);}
};

// Standard, independently editable part generators. No server work on shape edits.
const SHAPES=[['rectangle','rectangle'],['triangle','triangle'],['regular','regular polygon'],['lshape','L-bracket'],['ushape','U-channel'],['star','star'],['gear','gear'],['comb','slotted comb'],['zigzag','zigzag']];
for(const el of document.querySelectorAll('.shape-editor')){
  const k=el.dataset.part;
  el.innerHTML=`<h2>Polygon ${k}</h2>
    <label for="shape${k}">standard shape</label><select id="shape${k}">${SHAPES.map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select>
    <div class="dimensions"><div><label for="width${k}">width</label><input type="number" id="width${k}" min="0.01" max="100000" step="0.5" value="${k==='A'?10:4}"></div>
    <div><label for="height${k}">height</label><input type="number" id="height${k}" min="0.01" max="100000" step="0.5" value="${k==='A'?8:3}"></div></div>
    <div class="dimensions"><div><label for="detail${k}">sides / teeth / slots</label><input type="number" id="detail${k}" min="3" max="24" step="1" value="6"></div>
    <div><label for="depth${k}">depth / inner ratio</label><input type="number" id="depth${k}" min="0.1" max="0.85" step="0.05" value="0.5"></div></div>
    <button id="generate${k}" style="margin-top:8px">apply standard shape ${k}</button>
    <label for="coords${k}">coordinates [[x,y], …]</label><textarea id="coords${k}" spellcheck="false"></textarea>
    <button id="applyCoords${k}" style="margin-top:6px">apply coordinates ${k}</button>`;
  $('generate'+k).onclick=()=>{
    try{
      const w=Number($('width'+k).value),h=Number($('height'+k).value),n=Number($('detail'+k).value),d=Number($('depth'+k).value);
      if(!Number.isFinite(w)||!Number.isFinite(h)||w<=0||h<=0||w>100000||h>100000) throw new Error('Width and height must be positive and no more than 100,000.');
      if(!Number.isInteger(n)||n<3||n>24||!Number.isFinite(d)||d<.1||d>.85) throw new Error('Detail must be 3–24; depth / ratio must be 0.1–0.85.');
      setPart(k,generateShape($('shape'+k).value,w,h,n,d));
    }catch(e){tell(e.message,true);}
  };
  $('applyCoords'+k).onclick=()=>{try{setPart(k,validatePoints(JSON.parse($('coords'+k).value)));}catch(e){tell(`Polygon ${k}: ${e.message}`,true);}};
}
function generateShape(type,w,h,n,d){
  const t=(type==='ushape'?Math.min(w/2,h):Math.min(w,h))*d;
  let p=[];
  if(type==='rectangle') p=[[0,0],[w,0],[w,h],[0,h]];
  if(type==='triangle') p=[[0,0],[w,0],[w/2,h]];
  if(type==='lshape') p=[[0,0],[w,0],[w,t],[t,t],[t,h],[0,h]];
  if(type==='ushape') p=[[0,0],[w,0],[w,h],[w-t,h],[w-t,t],[t,t],[t,h],[0,h]];
  if(['regular','star','gear'].includes(type)){
    const count=type==='regular'?n:type==='star'?2*n:4*n;
    for(let i=0;i<count;i++){
      const ratio=type==='regular'?1:type==='star'?(i%2?d:1):([0,3].includes(i%4)?d:1);
      const a=2*Math.PI*i/count;p.push([w/2+Math.cos(a)*w/2*ratio,h/2+Math.sin(a)*h/2*ratio]);
    }
  }
  if(type==='comb'){
    p=[[0,0]];const step=w/(2*n+1);
    for(let i=0;i<n;i++){const x=(2*i+1)*step;p.push([x,0],[x,h*d],[x+step,h*d],[x+step,0]);}
    p.push([w,0],[w,h],[0,h]);
  }
  if(type==='zigzag'){
    p=[[0,0],[w,0],[w,h]];
    for(let i=1;i<=2*n;i++) p.push([w-i*w/(2*n),i%2?h*(1-d):h]);
  }
  return p.map(v=>v.map(x=>Number(x.toFixed(8))));
}
function validatePoints(p){
  if(!Array.isArray(p)||p.length<3||p.length>129) throw new Error('Use 3–128 vertices (an optional repeated closing point is allowed).');
  if(p.some(v=>!Array.isArray(v)||v.length!==2||v.some(x=>typeof x!=='number'||!Number.isFinite(x)))) throw new Error('Each vertex must be [x, y] with finite numbers.');
  const out=p.length>3 && p[0][0]===p.at(-1)[0] && p[0][1]===p.at(-1)[1]?p.slice(0,-1):p;
  if(out.length>128) throw new Error('Use at most 128 distinct boundary vertices.');
  return out;
}
function applyInput(d){
  const input=d.input||d;
  const a=validatePoints(input.A),b=validatePoints(input.B);
  const cfg={...(input.config||{}),...input};
  if(cfg.union && capabilities && !capabilities.engines[cfg.union]) throw new Error(`This session does not have ${cfg.union}. Select an available union engine or install its wheel.`);
  const mapping={decomposer:'decomposer',union:'union',union_mode:'unionMode',rotB:'rotB',scale:'scale'};
  for(const [key,id] of Object.entries(mapping)){
    if(cfg[key]!==undefined && !Array.from($(id).options).some(o=>o.value===String(cfg[key]))) throw new Error(`Unsupported ${key}: ${cfg[key]}`);
  }
  stopEditing();A=clone(a);B=clone(b);markCustom();
  for(const [key,id] of Object.entries(mapping)) if(cfg[key]!==undefined) $(id).value=String(cfg[key]);
  for(const [key,id] of Object.entries({dedup:'dedup',prune:'prune',reuse_preparation:'reusePrep',reuse_result:'reuseResult',preview_sums:'previewSums'})) if(typeof cfg[key]==='boolean') $(id).checked=cfg[key];
  $('probe').checked=false;syncEditors();invalidate('Input loaded. Click compute NFP.');fitView();
}
function download(name,text,type){
  const url=URL.createObjectURL(new Blob([text],{type}));
  const link=document.createElement('a');link.href=url;link.download=name;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('importBtn').onclick=()=>$('importFile').click();
$('importFile').onchange=async e=>{
  const file=e.target.files[0];if(!file) return;
  try{if(file.size>5*1024*1024) throw new Error('Imported JSON is limited to 5 MiB.');applyInput(JSON.parse(await file.text()));}
  catch(error){tell(error.message,true);}finally{e.target.value='';}
};
$('exportBtn').onclick=()=>download('nfp-session.json',JSON.stringify({version:'1.1',...readInput(),result:response},null,2),'application/json');
$('saveImage').onclick=()=>{const image=document.createElement('canvas');image.width=cv.width;image.height=cv.height;const context=image.getContext('2d');context.fillStyle='#fcfcfe';context.fillRect(0,0,image.width,image.height);context.drawImage(cv,0,0);const link=document.createElement('a');link.download='nfp-view.png';link.href=image.toDataURL('image/png');link.click();};
$('saveLocal').onclick=()=>{try{localStorage.setItem('nfp-v1-session',JSON.stringify(readInput()));tell('Saved in this browser on this computer.');}catch(e){tell('Browser storage is unavailable. Use export JSON instead.',true);}};
$('loadLocal').onclick=()=>{try{const raw=localStorage.getItem('nfp-v1-session');if(!raw) throw new Error('No saved browser session.');applyInput(JSON.parse(raw));}catch(e){tell(e.message,true);}};
function inRing(p,ring){
  let inside=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const a=ring[i],b=ring[j];
    if((a[1]>p[1])!==(b[1]>p[1]) && p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0]) inside=!inside;
  }return inside;
}
function distanceToSegment(p,a,b){
  const dx=b[0]-a[0],dy=b[1]-a[1],den=dx*dx+dy*dy;
  const t=den?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)):0;
  return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
}
function classifyTranslation(p,regions){
  const eps=2/Number($('scale').value);
  for(const r of regions) for(const ring of [r.shell,...r.holes]){
    for(let i=0;i<ring.length;i++) if(distanceToSegment(p,ring[i],ring[(i+1)%ring.length])<=eps) return 'near NFP boundary / contact tolerance';
  }
  return regions.some(r=>inRing(p,r.shell)&&!r.holes.some(h=>inRing(p,h)))?'inside NFP (forbidden region)':'outside NFP';
}
async function initialize(){
  $('go').disabled=true;$('compareBtn').disabled=true;
  try{
    const [f,p]=await Promise.all([fetch('/api/features').then(r=>{if(!r.ok) throw new Error('Cannot read engine features.');return r.json();}),fetch('/api/instances').then(r=>{if(!r.ok) throw new Error('Cannot read presets.');return r.json();})]);
    capabilities=f;presets=p;
    Array.from($('union').options).forEach(o=>{o.disabled=!f.engines[o.value];if(o.disabled) o.textContent+=' (not installed)';});
    $('union').value=f.engines.clipper2?'clipper2':'geos';
    $('features').textContent=`${f.version} · Python ${f.versions.python} · GEOS via Shapely ${f.versions.shapely}`+(f.engines.clipper2?` · Clipper2 via pyclipr ${f.versions.pyclipr}`:' · Clipper2 wheel not installed');
    p.forEach((preset,i)=>{const o=document.createElement('option');o.value=i;o.textContent=preset.name;$('preset').appendChild(o);});
    const custom=document.createElement('option');custom.value='custom';custom.textContent='custom shapes';custom.disabled=true;$('preset').appendChild(custom);
    $('preset').onchange=()=>{
      if($('preset').value==='custom') return;
      stopEditing();const preset=presets[Number($('preset').value)];A=clone(preset.A);B=clone(preset.B);
      $('probe').checked=false;syncEditors();invalidate('Preset loaded. Choose algorithms, then click compute NFP.');fitView();
    };
    $('preset').onchange();$('go').disabled=false;$('compareBtn').disabled=false;
  }catch(e){tell(`Could not connect to the local server: ${e.message}`,true);}
}
initialize();
