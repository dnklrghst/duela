/* Pestaña NFL. Lee nfl.json (lo escribe sports/nfl/pagina.py). No recalcula el modelo y no toca la NBA. */
(function(){
"use strict";

// ---- cuentas (las mismas de sports/nfl/lineas.py; hay una prueba que las compara) ----
function delLado(dist,desde,linea,sentido){ // [gana, pierde, se devuelve]
 let gana=0,empate=0;
 dist.forEach((p,i)=>{const x=sentido*(desde+i)+linea;if(x>1e-9)gana+=p;else if(Math.abs(x)<=1e-9)empate+=p});
 return[gana,Math.max(0,1-gana-empate),empate];
}
function cuentas(j,d,apuesta,linea,momio){
 const s={};
 for(const f in j.dist){
  const esTotal=apuesta==="mas"||apuesta==="menos";
  const c=esTotal?(apuesta==="mas"?delLado(j.dist[f].total,d.desde_total,-linea,1):delLado(j.dist[f].total,d.desde_total,linea,-1))
   :delLado(j.dist[f].margen,d.desde_margen,linea,apuesta==="local"?1:-1);
  s[f]={g:c[0],p:c[1],e:c[2],retorno:c[0]*momio+c[2]-1};
 }
 return s;
}
function veredicto(c,momio,colchon){
 if(!c.linea)return["aviso","Sin línea guardada: solo con la cuenta de Duela no alcanza para decidir."];
 const{g,e,retorno}=c.linea;
 if(Math.abs(g-(1-e)/momio)>.2)return["mal","Posible error: revisa la línea y el momio."];
 if(retorno<=0)return["mal","NO conviene: paga menos de lo justo según la línea."+(c.duela.retorno>=colchon?" Solo Duela lo ve bien, y la línea acierta más.":"")];
 if(retorno<colchon)return["aviso","NO conviene: paga apenas lo justo."];
 if(c.duela.retorno>=colchon)return["ok","Paga más de lo justo en las dos cuentas. Ventaja NO comprobada: tómalo como práctica."];
 return["aviso","DUDOSO: la línea dice que paga bien y Duela no."];
}
if(typeof module!=="undefined"){module.exports={delLado,cuentas,veredicto};return}

// ---- página ----
const EQ={ARI:["Cardinals","#97233f"],ATL:["Falcons","#a71930"],BAL:["Ravens","#241773"],BUF:["Bills","#00338d"],CAR:["Panthers","#0085ca"],CHI:["Bears","#0b162a"],CIN:["Bengals","#fb4f14"],CLE:["Browns","#6b3a1e"],DAL:["Cowboys","#003594"],DEN:["Broncos","#fb4f14"],DET:["Lions","#0076b6"],GB:["Packers","#203731"],HOU:["Texans","#03202f"],IND:["Colts","#002c5f"],JAX:["Jaguars","#006778"],KC:["Chiefs","#e31837"],LV:["Raiders","#3a3a3a"],LAC:["Chargers","#0080c6"],LAR:["Rams","#003594"],MIA:["Dolphins","#008e97"],MIN:["Vikings","#4f2683"],NE:["Patriots","#002244"],NO:["Saints","#85714d"],NYG:["Giants","#0b2265"],NYJ:["Jets","#125740"],PHI:["Eagles","#004c54"],PIT:["Steelers","#b88a00"],SF:["49ers","#aa0000"],SEA:["Seahawks","#2a6a2f"],TB:["Buccaneers","#d50a0a"],TEN:["Titans","#4b92db"],WSH:["Commanders","#5a1414"]};
const raiz=document.getElementById("nfl"),main=document.querySelector("main");
const botones=document.querySelectorAll(".deportes button[data-d]");
const eq=e=>EQ[e]||[e,"#587570"];
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const badge=(e,c)=>`<span class="eq ${c||""}" style="--eq:${eq(e)[1]}">${esc(e)}</span>`;
const n1=x=>(+x).toFixed(1);
const signo=x=>x>0?"+"+x:x===0?"0":""+x;
const fav=(m,j)=>Math.abs(m)<.05?"Parejo":esc(m>0?j.local:j.visita)+" -"+n1(Math.abs(m));
const fecha=(t,o)=>new Intl.DateTimeFormat("es-MX",Object.assign({timeZone:"America/Mexico_City"},o)).format(new Date(t));
const cuando=t=>fecha(t,{weekday:"short",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",hour12:false});
const hace=h=>h<1?"hace menos de 1 h":h<48?"hace "+Math.round(h)+" h":"hace "+Math.round(h/24)+" días";
const horas=t=>(Date.now()-new Date(t))/36e5;
const empezo=j=>Date.now()>=new Date(j.inicio);
const claveSemana=j=>j.tipo+"|"+j.semana;
const nombreSemana=j=>j.semana==null?"Próximos":j.tipo==="POST"?"Playoffs "+j.semana:"Semana "+j.semana;

let datos=null,falla="",semana=null,elegido=null;
const borrador={}; // lo que se está escribiendo, por partido

const leer=()=>{try{const x=JSON.parse(localStorage.getItem("duela_nfl"));return x&&typeof x==="object"?x:{}}catch(e){return{}}};
function escribir(id,lista){
 const t=leer();if(lista.length)t[id]=lista;else delete t[id];
 Object.keys(t).sort().slice(0,Math.max(0,Object.keys(t).length-60)).forEach(k=>delete t[k]);
 try{localStorage.setItem("duela_nfl",JSON.stringify(t));return true}catch(e){return false}
}

const nombreApuesta=(j,a,l)=>a==="mas"?"Más de "+l:a==="menos"?"Menos de "+l:(a==="local"?j.local:j.visita)+(l===0?" gana":" "+signo(l));
const momioDe=t=>{const m=Number(String(t??"").trim().replace(",","."));return m>1&&isFinite(m)?m:null};

function capturado(j){
 const b=borrador[j.id]||{};
 const apuesta=b.apuesta||"local",esTotal=apuesta==="mas"||apuesta==="menos";
 let linea=b.linea;
 if(linea===undefined)linea=!j.linea?"":esTotal?j.linea.total:(apuesta==="local"?1:-1)*j.linea.spread_local+0;
 return{apuesta,esTotal,linea:linea===""?null:+linea,momio:b.momio??""};
}
function opcionesLinea(c){
 const desde=c.esTotal?20:-28,hasta=c.esTotal?75:28,l=[];
 for(let x=desde;x<=hasta;x+=.5)l.push(x);
 if(c.linea!=null&&!l.includes(c.linea))l.push(c.linea),l.sort((a,b)=>a-b);
 return `<option value="">Elige…</option>`+l.map(x=>`<option value="${x}"${x===c.linea?" selected":""}>${c.esTotal?x:x===0?"0 (solo ganar)":signo(x)}</option>`).join("");
}
function revision(j,apuesta,linea,momio){
 const c=cuentas(j,datos,apuesta,linea,momio),[tono,texto]=veredicto(c,momio,datos.colchon);
 const fila=(f,titulo)=>{const x=c[f];if(!x)return "";
  const justo=x.g>0?(1+x.p/x.g).toFixed(2):"—";
  return `<tr><td>${titulo}</td><td>${Math.round(100*x.g)}%</td><td>${justo}</td><td>${x.retorno>0?"+":""}${Math.round(100*x.retorno)}%</td></tr>`};
 const emp=(c.linea||c.duela).e;
 return `<table class="tramos"><tr><th>Según</th><th>Ganas</th><th>Momio justo</th><th>Retorno</th></tr>${fila("linea","la línea")}${fila("duela","Duela")}</table>${emp>=.005?`<p class="rango">Se devuelve ${Math.round(100*emp)}% de las veces.</p>`:""}<p class="nfl-v ${tono}">${texto}</p>`;
}
function resultado(j){
 const c=capturado(j),m=momioDe(c.momio);
 if(c.linea==null)return '<p class="rango">Elige la línea y escribe el momio.</p>';
 if(!m)return `<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio (ejemplo 1.91)."}</p>`;
 return revision(j,c.apuesta,c.linea,m)+'<button data-nf="guardar">Guardar</button> <span class="rango" id="nfl-msg"></span>';
}
function guardadas(j){
 const l=leer()[j.id]||[];if(!l.length)return "";
 return `<h3 style="margin-top:14px">Guardadas</h3>`+l.map((a,i)=>{
  const c=cuentas(j,datos,a.apuesta,a.linea,a.momio),[tono,texto]=veredicto(c,a.momio,datos.colchon);
  return `<div class="lin"><div class="cab"><b>${esc(nombreApuesta(j,a.apuesta,a.linea))}</b><span>momio ${a.momio.toFixed(2)}</span></div><p class="nfl-v ${tono}">${texto}</p><button data-nf="quitar" data-i="${i}">Quitar</button></div>`}).join("");
}
function captura(j){
 if(empezo(j))return '<div class="panel"><h3>Revisar un momio</h3><p>El partido ya empezó.</p></div>';
 const c=capturado(j),op=(v,t)=>`<option value="${v}"${v===c.apuesta?" selected":""}>${esc(t)}</option>`;
 return `<div class="panel"><h3>Revisar un momio</h3><div class="arriba"><label>Apuesta<select data-nf="apuesta">${op("visita",j.visita)}${op("local",j.local)}${op("mas","Más de")}${op("menos","Menos de")}</select></label><label>Línea<select data-nf="linea">${opcionesLinea(c)}</select></label><label>Momio<input data-nf="momio" type="text" inputmode="decimal" autocomplete="off" value="${esc(c.momio)}"></label></div>
 <div id="nfl-res">${resultado(j)}</div><div id="nfl-guardadas">${guardadas(j)}</div><p class="rango">Se guarda solo en este navegador. No hay ventaja demostrada.</p></div>`;
}
function escalera(j){
 const e=j.escalera,j2=x=>x==null?"—":x.toFixed(2);
 return `<details id="nfl-lineas"><summary>Líneas y momio justo</summary><p class="rango">Según ${e.base==="linea"?"la línea":"Duela"}. Un momio solo paga bien si es mayor que el justo.</p>
 <div class="scroll"><table class="tramos"><tr><th>${esc(j.visita)}</th><th>Justo</th><th style="text-align:right">${esc(j.local)}</th><th>Justo</th></tr>${e.margen.map(([l,a,b])=>`<tr><td>${signo(0-l+0)}</td><td>${j2(b)}</td><td>${signo(l)}</td><td>${j2(a)}</td></tr>`).join("")}</table>
 <table class="tramos" style="margin-top:12px"><tr><th>Puntos</th><th>Más de</th><th>Menos de</th></tr>${e.total.map(([l,a,b])=>`<tr><td>${l}</td><td>${j2(a)}</td><td>${j2(b)}</td></tr>`).join("")}</table></div></details>`;
}
function tarjeta(j){
 const l=j.linea,d=j.duela,lado=(e,rol,qb)=>`<div>${badge(e,"g")}<div class="nombre">${esc(eq(e)[0])}</div><div class="rango">${rol}</div><div class="rango">QB: <b>${esc(qb||"sin anunciar")}</b></div></div>`;
 const h=l?horas(l.visto):0;
 let s=`<div class="panel hero" style="--ev:${eq(j.visita)[1]};--el:${eq(j.local)[1]}"><div class="meta"><span>${esc(cuando(j.inicio))} CDMX</span><span>${empezo(j)?"Ya empezó":"Estimación"}</span></div><div class="marcador">${lado(j.visita,"Visita",j.qb.visita)}<div class="centro">Duela<b>${fav(d.margen,j)}</b>total ${n1(d.total)}</div>${lado(j.local,"Local",j.qb.local)}</div></div>`;
 s+=`<div class="panel"><h3>Duela y la línea</h3><div class="scroll"><table><tr><th></th><th>Duela</th><th>Línea</th></tr><tr><td>Favorito</td><td>${fav(d.margen,j)}</td><td>${l?fav(-l.spread_local,j):"sin línea"}</td></tr><tr><td>Total</td><td>${n1(d.total)}</td><td>${l?l.total:"sin línea"}</td></tr></table></div>${l?`<p class="rango">Línea guardada ${hace(h)}.${h>datos.vieja_h&&!empezo(j)?" Corre Actualizar.cmd para tener la de ahora.":""}</p>`:""}</div>`;
 if(j.lejos)s+='<p class="nota">OJO: Duela difiere mucho de la línea; casi seguro hay algo que Duela no sabe.</p>';
 if(j.qb.local||j.qb.visita)s+='<p class="nota">Los quarterbacks de arriba son supuestos. Si juega otro, no confíes en Duela.</p>';
 s+=j.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 return s+captura(j)+escalera(j);
}
function panelVentaja(){
 const m=datos.ventaja;if(!m)return "";
 const mv=m.movimiento,n=mv.hacia+mv.contra+mv.igual,g=m.ganador,cl={"validada":"ok","en sombra":"aviso","no pasa":"mal"};
 const tabla=m.situaciones.length?`<div class="scroll"><table class="vent"><tr><th>Situación</th><th>Acertó</th><th>Estado</th></tr>${m.situaciones.map(s=>`<tr><td>${esc(s.mercado)} · ${esc(s.grupo)}</td><td>${s.ganadas}/${s.n}</td><td><b class="nfl-v ${cl[s.estado]}">${esc(s.estado)}</b></td></tr>`).join("")}</table></div>`:"<p>Todavía no hay partidos terminados con pronóstico y línea guardados.</p>";
 let s=`<div class="panel"><h3>¿Hay ventaja?</h3><p>${m.situaciones.some(x=>x.estado==="validada")?"Hay al menos una situación validada (marcada abajo).":"<b>Todavía no hay ninguna ventaja comprobada.</b>"}</p><p class="rango">Pronósticos guardados: ${m.fotografiados} partidos. Ya terminados y contados: ${m.terminados}.</p>${tabla}`;
 if(g.n)s+=`<p>Ganador: Duela acertó ${g.duela} de ${g.n}; el favorito de la línea, ${g.linea} de ${g.n}.</p>`;
 if(n)s+=`<p>La línea se movió hacia Duela ${mv.hacia} veces, en contra ${mv.contra} y no se movió ${mv.igual}.</p>`;
 if(m.sin_cierre)s+=`<p class="rango">${m.sin_cierre} partido(s) sin línea de cierre: corre Actualizar.cmd en las 3 horas antes del partido.</p>`;
 if(m.sin_contar)s+=`<p class="rango">${m.sin_contar} partido(s) no cuentan: faltaba la línea o el historial estaba atrasado (Cargar_NFL.cmd).</p>`;
 s+=`<p class="nota">Una situación solo se valida con ${m.minimo} casos o más y si aguanta en partidos fuera de muestra. “En sombra” significa que aún no se sabe: no apuestes por eso.</p></div>`;
 if(!m.ultimos.length)return s;
 return s+`<details id="nfl-ultimos"><summary>Últimos resultados (${m.ultimos.length})</summary>${m.ultimos.map(x=>`<div class="lin"><div class="cab"><b>${esc(x.visita)} ${x.marcador[0]} – ${x.marcador[1]} ${esc(x.local)}</b><span>${esc(fecha(x.dia,{day:"numeric",month:"short"}))}</span></div><p class="rango">Duela: ${fav(x.duela[0],x)}, total ${x.duela[1]}. Línea: ${fav(-x.linea[0],x)}, total ${x.linea[1]}.<br>Spread: ${esc(x.spread||"sin lado")} · Total: ${esc(x.total||"sin lado")}</p></div>`).join("")}</details>`;
}
function pintar(){
 if(!datos){raiz.innerHTML=`<div class="panel">${falla||"Cargando…"}</div>`;return}
 const h=horas(datos.generado),ps=datos.partidos;
 let s=`<h1>NFL</h1><p class="estado"><b class="${h>24?"mal":h>2?"aviso":"ok"}">● ${h>24?"Datos muy viejos":h>2?"Datos vencidos":"Datos al día"}</b> · actualizado ${hace(h)}</p><p class="nota">Práctica: no hay ninguna ventaja demostrada en NFL.</p>`;
 s+=datos.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 if(!ps.length){raiz.innerHTML=s+'<div class="panel">No hay partidos próximos cargados.</div>'+panelVentaja();return}
 const semanas=[...new Map(ps.map(j=>[claveSemana(j),j])).values()];
 if(!semanas.some(j=>claveSemana(j)===semana))semana=claveSemana(ps.find(j=>!empezo(j))||ps[0]);
 const lista=ps.filter(j=>claveSemana(j)===semana);
 let j=lista.find(x=>x.id===elegido);
 if(!j){j=lista.find(x=>!empezo(x))||lista[0];elegido=j.id}
 s+=`<div class="filtro">${semanas.map(x=>`<button data-nf="semana" data-k="${esc(claveSemana(x))}" aria-pressed="${claveSemana(x)===semana}">${esc(nombreSemana(x))}</button>`).join("")}</div>`;
 s+=`<div class="tira">${lista.map(x=>`<button data-nf="partido" data-k="${esc(x.id)}" aria-pressed="${x.id===elegido}">${badge(x.visita)}${badge(x.local)}<small>${esc(fecha(x.inicio,{weekday:"short",hour:"2-digit",minute:"2-digit",hour12:false}))}</small></button>`).join("")}</div>`;
 const antes=raiz.querySelector(".tira"),corrido=antes?antes.scrollLeft:0,abiertos=[...raiz.querySelectorAll("details[open]")].map(x=>x.id);
 raiz.innerHTML=s+tarjeta(j)+panelVentaja();
 raiz.querySelector(".tira").scrollLeft=corrido;
 abiertos.forEach(id=>{const x=document.getElementById(id);if(x)x.open=true});
}
const actual=()=>datos&&datos.partidos.find(j=>j.id===elegido);

raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-nf]"),j=actual();if(!b||!j)return;
 const que=b.dataset.nf;
 if(que==="semana"){semana=b.dataset.k;elegido=null;pintar()}
 else if(que==="partido"){elegido=b.dataset.k;pintar()}
 else if(que==="guardar"){
  const c=capturado(j),m=momioDe(c.momio);if(c.linea==null||!m||empezo(j))return;
  const ok=escribir(j.id,[...(leer()[j.id]||[]),{apuesta:c.apuesta,linea:c.linea,momio:m}]);
  document.getElementById("nfl-guardadas").innerHTML=guardadas(j);
  document.getElementById("nfl-msg").textContent=ok?"Guardado ✓":"Este navegador no permite guardar.";
 }else if(que==="quitar"){
  escribir(j.id,(leer()[j.id]||[]).filter((_,i)=>i!==+b.dataset.i));
  document.getElementById("nfl-guardadas").innerHTML=guardadas(j);
 }
});
function cambio(ev){
 const k=ev.target.dataset.nf,j=actual();if(!j||!["apuesta","linea","momio"].includes(k))return;
 const b=borrador[j.id]||(borrador[j.id]={});
 b[k]=ev.target.value;
 if(k==="apuesta"){ // al cambiar de apuesta se vuelve a poner la línea guardada de ese lado
  delete b.linea;
  raiz.querySelector('select[data-nf="linea"]').innerHTML=opcionesLinea(capturado(j));
 }
 document.getElementById("nfl-res").innerHTML=resultado(j);
}
raiz.addEventListener("input",cambio); // solo "input": con "change" se redibujaba al tocar Guardar y se perdía el toque

async function cargar(){
 try{
  const r=await fetch("nfl.json?x="+Date.now(),{cache:"no-store"});if(!r.ok)throw new Error(r.status);
  datos=await r.json();falla="";
 }catch(e){if(!datos)falla="Todavía no hay datos de NFL. Corre Actualizar.cmd."}
 if(!document.activeElement?.matches?.("#nfl input,#nfl select"))pintar();
}
function deporte(d){
 const nfl=d==="nfl";
 main.classList.toggle("en-nfl",nfl);raiz.hidden=!nfl;
 botones.forEach(b=>b.dataset.d===d?b.setAttribute("aria-current","page"):b.removeAttribute("aria-current"));
 try{history.replaceState(null,"",nfl?"#nfl":location.pathname+location.search)}catch(e){}
 if(nfl)pintar();
}
botones.forEach(b=>b.onclick=()=>deporte(b.dataset.d));
deporte(location.hash==="#nfl"?"nfl":"nba");
cargar();setInterval(cargar,300000);
})();
