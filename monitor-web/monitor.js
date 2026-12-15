'use strict';
const live=new URLSearchParams(location.search).get('live')==='1';
const auxLabel=live?'AUX 4':'AUX 1';
const data=[
 {id:0,name:'Voz principal',group:'Vozes',color:'#35d8cd',db:-4},
 {id:1,name:'Voz de apoio',group:'Vozes',color:'#a38aff',db:-10},
 {id:2,name:'Violão',group:'Banda',color:'#e1b86e',db:-8},
 {id:3,name:'Guitarra',group:'Banda',color:'#e1b86e',db:-14},
 {id:4,name:'Baixo',group:'Banda',color:'#ed8b9c',db:-6},
 {id:5,name:'Teclado',group:'Banda',color:'#79a8f4',db:-12},
 {id:6,name:'Bumbo',group:'Bateria',color:'#ad94ed',db:-10},
 {id:7,name:'Caixa',group:'Bateria',color:'#ad94ed',db:-16},
 {id:8,name:'Over L',group:'Bateria',color:'#ad94ed',db:-20},
 {id:9,name:'Over R',group:'Bateria',color:'#ad94ed',db:-20},
 {id:10,name:'Playback',group:'Digital/FX',color:'#68c8d4',db:-12},
 {id:11,name:'Reverb',group:'Digital/FX',color:'#ce8fc2',db:-24}
];
if(live)data.splice(0,data.length,...Array.from({length:26},(_,id)=>({id,name:id<24?`CH ${String(id+1).padStart(2,'0')}`:id===24?'DIGI L':'DIGI R',group:id<24?'Entradas':'Digital',color:'#35d8cd',db:-120})));
const groups=live?['Todos','Entradas','Digital']:['Todos','Vozes','Banda','Bateria','Digital/FX'];
let group='Todos',page=0,query='';
const ownId=0;
let writeToken='',writableChannels=[];
const $=selector=>document.querySelector(selector);
try{if(!live){const stored=JSON.parse(localStorage.getItem('axios-monitor-demo-v1')||'{}');for(const c of data){const s=stored[c.id];if(s&&Number.isFinite(s.db)&&s.db>=-120&&s.db<=0){c.db=s.db;if(Number.isFinite(s.saved)&&s.saved>=-120&&s.saved<=0)c.saved=s.saved;}}}}catch{}
function persist(){try{localStorage.setItem('axios-monitor-demo-v1',JSON.stringify(Object.fromEntries(data.map(c=>[c.id,{db:c.db,saved:c.saved}]))));}catch{}}
function toNorm(db){return db<=-119?0:db>=-20?35+(db+20)/20*65:(db+120)/100*35;}
function toDb(norm){return norm<=1?-120:Math.round((norm>=35?-20+(norm-35)/65*20:-120+norm/35*100)*10)/10;}
function text(db){return db<=-115?'−∞':`${db>0?'+':''}${db.toFixed(1)}`;}
function paint(c){document.querySelectorAll(`[data-channel="${c.id}"]`).forEach(el=>{const paused=c.db<=-115&&c.saved!==undefined;el.classList.toggle('paused',paused);el.style.setProperty('--fill',`${toNorm(c.db)}%`);const range=el.querySelector('.fader');range.value=String(toNorm(c.db));range.setAttribute('aria-valuetext',`${text(c.db)} décibels no ${auxLabel}`);el.querySelector('output').value=text(c.db);const button=el.querySelector('.pause');button.setAttribute('aria-pressed',String(paused));button.disabled=live||(c.db<=-115&&!paused);el.querySelectorAll('.fader,.minus,.plus').forEach(control=>control.disabled=live&&(!c.fresh||!writableChannels.includes(c.id)||c.pending));if(live)el.querySelector('output').value=c.fresh?text(c.db):'—';el.querySelector('.pause-text').textContent=live?(c.pending?'Confirmando…':writableChannels.includes(c.id)?'Teste CH1 → AUX4':'Somente leitura'):paused?'Retomar envio':c.db<=-115?'Sem envio':'Pausar envio';el.querySelector('.pause-icon').textContent=paused?'▶':'Ⅱ';});}
async function change(c,db){if(live){
 if(!c.fresh||!writableChannels.includes(c.id)||c.pending)return;
 c.pending=true;paint(c);
 try{const response=await fetch('/api/send',{method:'POST',headers:{'Content-Type':'application/json','X-Axios-Token':writeToken},body:JSON.stringify({channel:c.id,aux:4,db:Math.max(-120,Math.min(0,db))}),signal:AbortSignal.timeout(6000)});
 if(!response.ok)throw new Error('Sem confirmação da mesa. Confira o envio antes de tentar novamente.');
 const result=await response.json();if(!result.confirmed||!Number.isFinite(result.db))throw new Error('Resposta inválida');
 c.db=result.db;$('.demo').textContent='VALOR CONFIRMADO';
 }catch(error){c.fresh=false;$('.demo').textContent='SEM CONFIRMAÇÃO';$('#write-status').textContent=error.message;}
 finally{c.pending=false;paint(c);}return;
 }c.db=Math.max(-120,Math.min(0,db));if(c.db>-115)delete c.saved;persist();paint(c);}
function makeCard(c,own=false){const el=$('#channel-template').content.firstElementChild.cloneNode(true);el.dataset.channel=String(c.id);el.style.setProperty('--color',c.color);el.querySelector('.badge').textContent=own?'MEU CANAL':!live&&c.id===10?'DIGI':!live&&c.id===11?'FX 1':`CH ${String(c.id+1).padStart(2,'0')}`;el.querySelector('.source-kind').textContent=own?'FIXO':c.group;el.querySelector('.channel-name').textContent=c.name;el.querySelector('.channel-name').title=c.name;const range=el.querySelector('.fader');range.setAttribute('aria-label',`${c.name} no ${auxLabel}`);range.addEventListener('input',()=>{if(live){c.dragging=true;el.querySelector('output').value=text(toDb(Number(range.value)));}else change(c,toDb(Number(range.value)));});range.addEventListener('change',()=>{if(live){c.dragging=false;change(c,toDb(Number(range.value)));}});range.addEventListener('pointercancel',()=>{c.dragging=false;paint(c);});el.querySelector('.minus').setAttribute('aria-label',`Diminuir ${c.name} em 1 dB`);el.querySelector('.plus').setAttribute('aria-label',`Aumentar ${c.name} em 1 dB`);el.querySelector('.minus').addEventListener('click',()=>{if(c.db>-115)change(c,c.db-1);});el.querySelector('.plus').addEventListener('click',()=>change(c,c.db<=-115?-60:c.db+1));el.querySelector('.pause').setAttribute('aria-label',`Pausar ou retomar ${c.name} somente no ${auxLabel}`);el.querySelector('.pause').addEventListener('click',()=>{if(live)return;if(c.db>-115){c.saved=c.db;c.db=-120;}else if(c.saved!==undefined){c.db=c.saved;delete c.saved;}persist();paint(c);});return el;}
function capacity(){return window.innerWidth>=1151?8:window.innerWidth>700?6:8;}
function render(){const filtered=data.filter(c=>c.id!==ownId&&(group==='Todos'||c.group===group)&&c.name.toLocaleLowerCase('pt-BR').includes(query));const size=capacity();page=Math.max(0,Math.min(page,Math.max(0,Math.ceil(filtered.length/size)-1)));const shown=filtered.slice(page*size,(page+1)*size);$('#channels').replaceChildren(...shown.map(c=>makeCard(c)));$('#empty').hidden=shown.length>0;$('#bank-count').textContent=filtered.length?`${page*size+1}–${page*size+shown.length} de ${filtered.length} fontes · ${auxLabel}`:'0 fontes';$('#prev').disabled=page===0;$('#next').disabled=(page+1)*size>=filtered.length;document.querySelectorAll('[role=tab]').forEach(tab=>tab.setAttribute('aria-selected',String(tab.textContent===group)));for(const c of data)paint(c);}
for(const name of groups){const button=document.createElement('button');button.type='button';button.setAttribute('role','tab');button.textContent=name;button.addEventListener('click',()=>{group=name;page=0;render();});$('.tabs').append(button);}
$('#own').append(makeCard(data[ownId],true));$('#search').addEventListener('input',event=>{query=event.target.value.toLocaleLowerCase('pt-BR');page=0;render();});$('#prev').addEventListener('click',()=>{page--;render();});$('#next').addEventListener('click',()=>{page++;render();});$('#operator').addEventListener('click',()=>$('#operator-dialog').showModal());let last=capacity();window.addEventListener('resize',()=>{if(capacity()!==last){last=capacity();render();}});render();

if(live){
 document.title='Axios · AUX 4 ao vivo';
 $('.assignment strong').replaceChildren(document.createTextNode('AUX 4 · Teste CH1'));
 const status=document.createElement('p');status.id='write-status';status.setAttribute('role','status');status.textContent='Somente CH1 → AUX4 liberado. Solte o fader para enviar; aguarde a confirmação.';$('.intro').after(status);
 $('.own-caption').textContent='CANAL EM DESTAQUE';
 $('.workspace').setAttribute('aria-label','Leitura real do AUX 4');
 $('.footnote').textContent='Leitura real dos envios CH1–24 e DIGI L/R para AUX 4. Escrita liberada somente para CH1 → AUX4. Nomes provisórios por número.';
 $('.demo').textContent='CONECTANDO';
 document.querySelector('#operator-dialog p:not(.eyebrow)').textContent='Ponte local de teste: apenas CH1 → AUX4 liberado. Sem acesso de músicos pela rede.';
 async function refresh(){
  try{
   const response=await fetch('/api/state',{cache:'no-store',signal:AbortSignal.timeout(2500)});
   if(!response.ok)throw new Error('Leitura indisponível');
   const state=await response.json();
   if(state.aux!==4||!Array.isArray(state.channels))throw new Error('Resposta incompatível');
   const fresh=state.connected===true;writeToken=state.writeToken||'';writableChannels=Array.isArray(state.writableChannels)?state.writableChannels:[];
   for(const c of data){const source=state.channels.find(x=>x.id===c.id);c.fresh=fresh&&source&&Number.isFinite(source.db);if(c.fresh&&!c.pending&&!c.dragging)c.db=source.db;if(!c.pending&&!c.dragging)paint(c);}
   $('.demo').textContent=fresh?'MESA CONECTADA':'SEM RESPOSTA';
  }catch{for(const c of data){c.fresh=false;paint(c);}$('.demo').textContent='SEM CONEXÃO';}
  setTimeout(refresh,1000);
 }
 refresh();
}
