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
// Jugadores (lo mismo que sports/nfl/probabilidad_jugadores.py; una prueba las compara)
function conteos(media,extra){
 const s=[];let p,q=0,r=0;
 if(extra<.001)p=Math.exp(-media);else{r=1/extra;q=media/(media+r);p=Math.pow(1-q,r)}
 for(let k=0;k<80;k++){s.push(p);p*=extra<.001?media/(k+1):q*(k+r)/(k+1)}
 return s;
}
function masEmpate(dist,mercado,mu,linea){ // [probabilidad de pasar, de quedar igual]
 const d=dist[mercado];let mas=0,emp=0;
 if(d.tipo==="yardas"){
  let c=d.cajones[0];for(const x of d.cajones)if(mu>=x[0])c=x;
  for(const x of c[1]){const v=Math.round(x*Math.max(mu,1));if(v>linea)mas++;else if(v===linea)emp++}
  return[mas/c[1].length,emp/c[1].length];
 }
 conteos(Math.max(mu*d.factor,.01),d.extra).forEach((p,k)=>{if(k>linea)mas+=p;else if(k===linea)emp+=p});
 return[Math.min(mas,1),emp];
}
// Mitades y cuartos (lo mismo que cuentas() de sports/nfl/periodos.py; una prueba las compara)
function cuentasPeriodo(P,apuesta,linea){ // [gana, pierde, se devuelve]. Cada distribución: [primer resultado, probabilidades]
 const suma=(d,pasa)=>d[1].reduce((s,p,i)=>pasa(d[0]+i)?s+p:s,0);
 if(apuesta==="empate"){const g=suma(P.margen,k=>k===0);return[g,1-g,0]}
 if(apuesta==="local3"||apuesta==="visita3"){const s=apuesta==="local3"?1:-1,g=suma(P.margen,k=>s*k>0);return[g,1-g,0]}
 if(apuesta==="local"||apuesta==="visita")return delLado(P.margen[1],P.margen[0],linea,apuesta==="local"?1:-1);
 const partes=apuesta.split("_"),d=P[partes.length>1?partes[0]:"total"];
 return partes[partes.length-1]==="mas"?delLado(d[1],d[0],-linea,1):delLado(d[1],d[0],linea,-1);
}
if(typeof module!=="undefined"){module.exports={delLado,cuentas,veredicto,masEmpate,cuentasPeriodo};return}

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

let datos=null,falla="",semana=null,elegido=null,vista="partido";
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
 return (c.esTotal?'<p class="nfl-v mal">Totales: no uses la cuenta de Duela; mira solo la de la línea.</p>':"")+revision(j,c.apuesta,c.linea,m)+'<button data-nf="guardar">Guardar</button> <span class="rango" id="nfl-msg"></span>';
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
const CONTEOS=[["td","Touchdowns"],["fg","Goles de campo"],["perdidas","Pérdidas de balón"],["capturas","Capturas (sacks)"]];
function panelConteos(j){
 const c=j.conteos;if(!c)return "";
 const d=c.duela,l=c.linea;
 return `<div class="panel" id="nfl-conteos"><h3>TDs, goles de campo, pérdidas y capturas</h3><div class="scroll"><table class="tramos"><tr><th>Estimado</th><th>${esc(j.visita)}</th><th>${esc(j.local)}</th><th>Total</th><th>Más de</th></tr>${CONTEOS.map(([k,t])=>`<tr><td>${t}</td><td>${n1(d[k].visita)}</td><td>${n1(d[k].local)}</td><td><b>${n1(d[k].total)}</b>${l&&n1(l[k].total)!==n1(d[k].total)?` <small>línea ${n1(l[k].total)}</small>`:""}</td><td>${d[k].linea}: ${Math.round(100*d[k].mas)}%</td></tr>`).join("")}</table></div>
 <p class="rango">Promedios esperados, con prórroga. «Capturas» son las que hace la defensa de ese equipo; «pérdidas», los balones que ese equipo pierde. «Más de»: probabilidad de que el total del partido pase ese número (momio justo = 100 entre el porcentaje). Goles de campo y pérdidas casi no se pueden adelantar: salen muy cerca del promedio de la liga. Práctica, sin ventaja demostrada.</p></div>`;
}
function tarjeta(j){
 const l=j.linea,d=j.duela,lado=(e,rol,qb)=>`<div>${badge(e,"g")}<div class="nombre">${esc(eq(e)[0])}</div><div class="rango">${rol}</div><div class="rango">QB: <b>${esc(qb||"sin anunciar")}</b></div></div>`;
 const h=l?horas(l.visto):0;
 let s=`<div class="panel hero" style="--ev:${eq(j.visita)[1]};--el:${eq(j.local)[1]}"><div class="meta"><span>${esc(cuando(j.inicio))} CDMX</span><span>${empezo(j)?"Ya empezó":"Estimación"}</span></div><div class="marcador">${lado(j.visita,"Visita",j.qb.visita)}<div class="centro">Duela<b>${fav(d.margen,j)}</b>total ${n1(d.total)}</div>${lado(j.local,"Local",j.qb.local)}</div></div>`;
 s+=`<div class="panel"><h3>Duela y la línea</h3><div class="scroll"><table><tr><th></th><th>Duela</th><th>Línea</th></tr><tr><td>Favorito</td><td>${fav(d.margen,j)}</td><td>${l?fav(-l.spread_local,j):"sin línea"}</td></tr><tr><td>Total</td><td>${n1(d.total)}</td><td>${l?l.total:"sin línea"}</td></tr></table></div>${l?`<p class="rango">Línea guardada ${hace(h)}.${h>datos.vieja_h&&!empezo(j)?" Corre Actualizar.cmd para tener la de ahora.":""}</p>`:""}</div>`;
 s+='<p class="nota"><b>Guíate por la línea:</b> se equivoca menos que Duela. <b>Totales de Duela: no usar</b> (en 2026 acertaron 44% contra la línea).</p>';
 if(j.lejos)s+='<p class="nota">OJO: Duela difiere mucho de la línea; casi seguro hay algo que Duela no sabe.</p>';
 if(j.qb.local||j.qb.visita)s+='<p class="nota">Los quarterbacks de arriba son supuestos. Si juega otro, no confíes en Duela.</p>';
 s+=j.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 s+=panelConteos(j);
 return s+captura(j)+escalera(j);
}
const MER={pases_intentos:"Pases intentados",pases_completos:"Pases completos",yardas_pase:"Yardas de pase",td_pase:"TD de pase",intercepciones:"Intercepciones",acarreos:"Acarreos",yardas_carrera:"Yardas por carrera",recepciones:"Recepciones",yardas_recepcion:"Yardas por recepción",yardas_carrera_recepcion:"Carrera + recepción",anota1:"Anota TD",anota2:"Anota 2 o más TD"};
const sello=ok=>`<em>${ok?"calibrado":"sin calibrar"}</em>`;
// mercados que van claramente abajo de lo prometido: con 20+ casos y 12 puntos o más por debajo
const enObservacion=k=>{const g=(datos.picks_calificados||{mercado:{}}).mercado[k];return !!g&&g.n>=20&&100*g.ganados/g.n<=g.dicho-12};
function tarjetaJugador(c,j){
 return `<article class="pk"><div class="pk-top"><div class="dona" style="--p:${Math.round(c.p*100)}"><b>${Math.round(c.p*100)}%</b></div><div style="flex:1;min-width:0"><div class="nom">${badge(c.equipo)} ${esc(c.jugador)}</div><div class="pk-l">${c.lado==="más"?"▲ Más":"▼ Menos"} de ${c.linea}</div><div class="rango">${esc(MER[c.mercado])}</div></div></div>
 <div class="chips">${sello(c.calibrado)}<em>línea estimada</em>${c.alterna?"<em>línea alterna</em>":""}${c.duda?"<em>en duda</em>":""}<em>calidad ${c.calidad}</em>${enObservacion(c.mercado)?'<em><i class="pt mal"></i>en observación</em>':""}</div>${barras(c.ultimos||[],c)}<p class="rango">Momio mínimo ${c.momio_min.toFixed(2)} · se cumplió en ${c.historial[0]} de sus últimos ${c.historial[1]}</p>${botonTk({texto:`${c.jugador} ${c.lado} de ${c.linea} ${MER[c.mercado].toLowerCase()}`,p:c.p},`${j.visita} @ ${j.local}`,momioAprox({seccion:c.seccion,p:c.p}),j.inicio)}</article>`;
}
const borradorJ={};
function eleccion(j){
 const b=borradorJ[j.id]||{},lista=j.picks.jugadores,i=Math.min(+b.jug||0,lista.length-1),x=lista[i];
 const ops=[...Object.keys(x.m),...(x.td!=null?["anota1","anota2"]:[])];
 const mer=ops.includes(b.mer)?b.mer:ops[0];
 return{i,x,ops,mer,lado:b.lado||"más",linea:b.linea??"",momio:b.momio??""};
}
function resultadoJugador(j){
 const c=eleccion(j),m=momioDe(c.momio),mod=datos.jugadores_modelo,esTD=c.mer.startsWith("anota");
 const linea=String(c.linea).trim().replace(",",".");
 const previsto=esTD?"":`<p class="rango">Duela espera ${n1(c.x.m[c.mer])} ${esc(MER[c.mer].toLowerCase())}.</p>`;
 if(!m||(!esTD&&(linea===""||!(+linea>=0)||(+linea*2)%1)))return previsto+`<p class="rango">${esTD?"Escribe el momio (ejemplo 2.40).":"Escribe la línea (ejemplo 54.5) y el momio (ejemplo 1.91)."}</p>`;
 let g,e=0,ok;
 if(esTD){
  const a=j.picks.anotadores.find(a=>a.jugador===c.x.jugador&&a.equipo===c.x.equipo);
  if(!a)return `<p class="rango">Solo se calculan los 12 anotadores más probables del partido.</p>`;
  g=c.mer==="anota1"?a.p1:a.p2;ok=c.mer==="anota1"?a.cal1:a.cal2;
 }else{
  const[mas,emp]=masEmpate(mod.dist,c.mer,c.x.m[c.mer],+linea);
  e=emp;g=c.lado==="más"?mas:Math.max(0,1-mas-emp);
  const d=(mod.correcciones||{})[c.mer];
  if(d){const aj=p=>{p=Math.min(Math.max(p,1e-4),1-1e-4);return 1/(1+Math.exp(-(Math.log(p/(1-p))+d)))};g=g>=.5?aj(g):1-aj(1-g)}
  ok=(mod.calibrado[c.mer]||[]).includes(String(Math.floor(Math.min(g,.999)*10)*10));
 }
 const retorno=g*m+e-1,justo=g>0?((1-e)/g).toFixed(2):"—";
 const[tono,texto]=Math.abs(g-(1-e)/m)>.2?["mal","Posible error: difiere demasiado del momio. Revisa lesiones y línea."]:retorno<datos.colchon?["mal","NO conviene."]:!ok||c.x.duda?["aviso","DUDOSO: paga en papel, pero este caso no está calibrado o el jugador está en duda."]:["aviso","Ventaja solo en papel (práctica, no comprobada contra casas)."];
 return previsto+`<p><b>${Math.round(100*g)}%</b> de ganar · momio justo ${justo} · retorno ${retorno>0?"+":""}${Math.round(100*retorno)}%</p><p class="nfl-v ${tono}">${texto}</p>`;
}
function revisarJugador(j){
 if(empezo(j)||!j.picks.jugadores.length)return "";
 const c=eleccion(j),esTD=c.mer.startsWith("anota"),op=(v,t,s)=>`<option value="${v}"${v===s?" selected":""}>${esc(t)}</option>`;
 return `<div class="panel"><h3>Revisar mi línea de jugador</h3><p><select data-nj="jug">${j.picks.jugadores.map((x,i)=>op(i,x.jugador+" · "+x.equipo,c.i)).join("")}</select></p><p><select data-nj="mer">${c.ops.map(k=>op(k,MER[k],c.mer)).join("")}</select></p>
 ${esTD?"":`<div class="arriba"><label>Lado<select data-nj="lado">${op("más","Más de",c.lado)}${op("menos","Menos de",c.lado)}</select></label><label>Línea<input data-nj="linea" type="text" inputmode="decimal" autocomplete="off" value="${esc(c.linea)}"></label></div>`}
 <div class="arriba"><label>Momio<input data-nj="momio" type="text" inputmode="decimal" autocomplete="off" value="${esc(c.momio)}"></label></div><div id="nfl-jres">${resultadoJugador(j)}</div></div>`;
}
function panelCalificados(){
 const a=datos.picks_calificados;if(!a)return "";
 const t=a.total,pct=g=>g.n?Math.round(100*g.ganados/g.n):0,filas=Object.entries(a.mercado);
 if(!filas.length)return `<div class="panel"><h3>¿Aciertan los picks?</h3><p>Todavía no hay picks calificados. Después de los partidos corre Cargar_NFL.cmd y luego Actualizar.cmd.</p></div>`;
 const nom=k=>MER[k.replace("_1","1").replace("_2","2")]||k,err=Object.entries(a.errores);
 return `<div class="panel"><h3>¿Aciertan los picks?</h3>${t.n?`<p><b>${t.ganados} de ${t.n}</b> (${pct(t)}%). Duela esperaba ${t.dicho}%.</p>`:""}<div class="scroll"><table class="tramos"><tr><th>Mercado</th><th>Acertó</th><th>Real</th><th>Esperado</th></tr>${filas.map(([k,g])=>`<tr><td>${enObservacion(k)?'<i class="pt mal"></i>':""}${esc(nom(k))}</td><td>${g.ganados}/${g.n}</td><td>${pct(g)}%</td><td>${g.dicho}%</td></tr>`).join("")}</table></div><p class="nota">${a.activas.length?"Probabilidades corregidas en: "+esc(a.activas.map(nom).join(", "))+".":`Aún no corrige nada: cada mercado pide ${a.minimo} casos en ${a.minimo_semanas} semanas y demostrar que mejora.`} Punto rojo: mercado en observación (va muy abajo de lo esperado); sus picks salen al final y marcados. En anotadores se cuentan todos los listados. Las líneas son estimadas, no de una casa.${a.anulados?` Anulados: ${a.anulados}.`:""}</p></div>`
 +(err.length?`<details id="nfl-errores"><summary>Error al proyectar jugadores</summary><div class="scroll"><table class="tramos"><tr><th>Dato</th><th>Falla en promedio</th><th>Sesgo</th></tr>${err.map(([k,x])=>`<tr><td>${esc(nom(k))}</td><td>${x.error}</td><td>${x.sesgo>0?"+":""}${x.sesgo}</td></tr>`).join("")}</table></div><p class="rango">Sesgo positivo: hizo más de lo proyectado.</p></details>`:"")
 +(a.ultimos.length?`<details id="nfl-ultpicks"><summary>Últimos picks calificados (${a.ultimos.length})</summary>${a.ultimos.map(u=>`<p><i class="pt ${u.gano?"ok":"mal"}"></i> ${esc(u.jugador)} ${esc(u.lado)} de ${u.linea} ${esc(nom(u.mercado))}: hizo ${u.real} <span class="rango">${esc(u.partido)}</span></p>`).join("")}</details>`:"");
}
function panelJugadores(j){
 if(empezo(j))return '<div class="panel">El partido ya empezó: no se muestran picks.</div>';
 const x=j.picks;if(!x)return '<div class="panel">Sin picks de jugador para este partido todavía.</div>';
 const bloque=(t,s,nota)=>{const l=x.lista.filter(c=>c.seccion===s).sort((a,b)=>enObservacion(a.mercado)-enObservacion(b.mercado));return `<h3>${t}</h3><p class="rango">${nota}</p>${l.length?`<div class="pks" style="display:grid;gap:10px;margin-bottom:14px">${l.map(c=>tarjetaJugador(c,j)).join("")}</div>`:'<p class="rango">Ninguno en este partido.</p>'}`};
 const td=x.anotadores.length?`<div class="panel"><h3>Anotadores de touchdown</h3><div class="scroll"><table class="tramos"><tr><th>Jugador</th><th>Anota</th><th>Paga bien desde</th><th>2 o más</th></tr>${x.anotadores.map(a=>`<tr><td>${esc(a.jugador)} <small>${esc(a.equipo)}${a.duda?" · en duda":""}</small></td><td>${Math.round(100*a.p1)}%${a.cal1?"":" *"}</td><td>${((1+datos.colchon)/a.p1).toFixed(2)}</td><td>${Math.round(100*a.p2)}%${a.cal2?"":" *"}</td></tr>`).join("")}</table></div><p class="rango">* sin calibrar. Si te ofrecen menos que «Paga bien desde», no conviene. Es normal que casi ninguno llegue: en anotadores las casas suelen cobrar un margen alto. No apostar también es un buen resultado.</p></div>`:"";
 return x.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("")+`<p class="nota">Las líneas son estimadas, no de una casa. Antes de apostar confirma que el jugador juega (inactivos: 90 min antes). Las tarjetas del mismo partido están relacionadas.</p>`+bloque("Alta probabilidad","alta","Muy probables, normalmente con momio bajo.")+bloque("Duela difiere del promedio","difiere","La línea estimada es su promedio central reciente y Duela ve otra cosa.")+td+revisarJugador(j);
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
// ---- puntos por equipo, mitades y cuartos ----
const MERCADO_DE=a=>a==="empate"||a.endsWith("3")?"ganador":a==="local"||a==="visita"?"diferencia":a==="mas"||a==="menos"?"total":"equipo";
const conLinea=a=>a!=="empate"&&!a.endsWith("3");
const nombrePeriodo=(j,a,l)=>a==="empate"?"Empate":a==="local3"?"Gana "+j.local:a==="visita3"?"Gana "+j.visita
 :a==="local"||a==="visita"?(a==="local"?j.local:j.visita)+" "+signo(l):a==="mas"||a==="menos"?(a==="mas"?"Más de ":"Menos de ")+l
 :(a.startsWith("local")?j.local:j.visita)+(a.endsWith("_mas")?" más de ":" menos de ")+l;
function opcionesDe(desde,hasta,paso,actual,texto){
 let s='<option value="">Elige…</option>';
 for(let x=desde;x<=hasta;x+=paso)s+=`<option value="${x}"${String(x)===String(actual)?" selected":""}>${texto(x)}</option>`;
 return s;
}
const borradorP={};
let periodo="m1",fuente="duela";
const PER=[["p","Equipos"],["m1","1ª mitad"],["m2","2ª mitad"],["c1","1C"],["c2","2C"],["c3","3C"],["c4","4C"]];
const TITULO={p:"Puntos por equipo (partido completo)",m1:"Primera mitad",m2:"Segunda mitad",c1:"Primer cuarto",c2:"Segundo cuarto",c3:"Tercer cuarto",c4:"4º cuarto"};
const calibradoEn=(q,mercado)=>!!((datos.periodos_calibrado||{})[q]||{})[mercado];
const fuenteDe=j=>j.periodos[fuente]?fuente:"duela";
const justo=c=>c[0]>0?(1+c[1]/c[0]).toFixed(2):"—";
const pc=x=>Math.round(100*x)+"%";
function puntosPorCuarto(j){
 const f=fuenteDe(j),P=j.periodos[f],qs=["c1","c2","c3","c4"];
 const tope=Math.max(...qs.flatMap(q=>P[q].esp));
 const barra=x=>`<div style="height:${Math.round(100*x/tope)}%"><span>${n1(x)}</span></div>`;
 const tarjetita=(t,e)=>`<div class="mitad"><small>${t}</small><strong><i class="de-v">${n1(e[1])}</i> – <i class="de-l">${n1(e[0])}</i></strong><small>${esc(j.visita)} – ${esc(j.local)} · total ${n1(e[0]+e[1])}</small></div>`;
 const origen=j.periodos.linea?`<div class="filtro chico">${[["duela","Según Duela"],["linea","Según la línea"]].map(([v,t])=>`<button data-np="fuente" data-k="${v}" aria-pressed="${v===f}">${t}</button>`).join("")}</div>`:"";
 return `<div class="panel"><h3>Puntos esperados</h3>${origen}
 <div class="leyenda"><span><i style="background:var(--acento)"></i>${esc(eq(j.visita)[0])}</span><span><i style="background:var(--otro)"></i>${esc(eq(j.local)[0])}</span></div>
 <div class="cols">${qs.map((q,i)=>`<div class="col"><div class="barras">${barra(P[q].esp[1])}${barra(P[q].esp[0])}</div><b>${i+1}C</b></div>`).join("")}</div>
 <div class="mitades">${tarjetita("1ª mitad",P.m1.esp)}${P.m2?tarjetita("2ª mitad",P.m2.esp):""}${tarjetita("Partido",P.p.esp)}</div>
 <p class="rango">Son promedios, por eso llevan decimales. Los cuatro cuartos suman el partido. Estimación.</p></div>`;
}
function quienGana(j,q){
 const P=j.periodos[fuenteDe(j)][q];
 const tres=[["visita3",j.visita,"var(--acento)"],["empate","Empate","var(--suave)"],["local3",j.local,"var(--otro)"]].map(([a,t,color])=>[t,color,cuentasPeriodo(P,a,0)]);
 return `<div class="tres-barra">${tres.map(([,color,c])=>`<i style="flex:${c[0]};background:${color}"></i>`).join("")}</div>
 <div class="tres">${tres.map(([t,color,c])=>`<div style="border-top-color:${color}"><small>${esc(t)}</small><b>${pc(c[0])}</b><small>justo ${justo(c)}</small></div>`).join("")}</div>
 <p class="rango">${calibradoEn(q,"ganador")?"Calibrado":"Sin calibrar"}. Si el empate devuelve tu dinero, el momio justo de ${esc(j.visita)} es ${justo(cuentasPeriodo(P,"visita",0))} y el de ${esc(j.local)} es ${justo(cuentasPeriodo(P,"local",0))}.</p>`;
}
function lineasJustas(j,q){
 const P=j.periodos[fuenteDe(j)][q];
 const centro=dist=>{let suma=0,i=0;while(i<dist[1].length-1&&suma+dist[1][i]<.5)suma+=dist[1][i++];return Math.max(.5,dist[0]+i-.5)};
 // la línea de .5 más pareja alrededor del resultado de en medio
 const pareja=(lado,dist)=>{const m=centro(dist),a=m+1,x=l=>Math.abs(cuentasPeriodo(P,lado+"mas",l)[0]-.5);return x(a)<x(m)?a:m};
 const filas=(q==="p"?[]:[["Total","",P.total]]).concat([[j.visita,"visita_",P.visita],[j.local,"local_",P.local]]).map(([t,lado,dist])=>{
  const l=pareja(lado,dist),mas=cuentasPeriodo(P,lado+"mas",l),menos=cuentasPeriodo(P,lado+"menos",l);
  return `<tr><td>${esc(t)}</td><td>${l}</td><td>${pc(mas[0])} <small>${justo(mas)}</small></td><td>${pc(menos[0])} <small>${justo(menos)}</small></td></tr>`;
 }).join("");
 const sellos=q==="p"?`Puntos por equipo: ${calibradoEn(q,"equipo")?"calibrado":"sin calibrar"}.`:`Total: ${calibradoEn(q,"total")?"calibrado":"sin calibrar"}. Por equipo: ${calibradoEn(q,"equipo")?"calibrado":"sin calibrar"}.`;
 return `<div class="scroll"><table class="tramos"><tr><th>Puntos</th><th>Línea</th><th>Más (justo)</th><th>Menos (justo)</th></tr>${filas}</table></div><p class="rango">${sellos} Estas líneas las calcula Duela; no son de una casa.</p>`;
}
function capturaPeriodo(j){
 const b=borradorP[j.id+periodo]||{};
 const equipos=[["visita_mas",j.visita+": más de"],["visita_menos",j.visita+": menos de"],["local_mas",j.local+": más de"],["local_menos",j.local+": menos de"]];
 const ops=periodo==="p"?equipos:[["visita3","Gana "+j.visita+" (empate pierde)"],["empate","Empate"],["local3","Gana "+j.local+" (empate pierde)"],["visita",j.visita+" con línea (spread)"],["local",j.local+" con línea (spread)"],["mas","Total: más de"],["menos","Total: menos de"],...equipos];
 const apuesta=ops.some(o=>o[0]===b.apuesta)?b.apuesta:ops[0][0];
 return{apuesta,ops,linea:b.linea??"",momio:b.momio??""};
}
function opcionesPeriodo(c){
 if(MERCADO_DE(c.apuesta)==="diferencia")return opcionesDe(-21,21,.5,c.linea,x=>x===0?"0 (empate devuelve)":signo(x));
 return opcionesDe(.5,c.apuesta==="mas"||c.apuesta==="menos"?(periodo[0]==="m"?60:40):(periodo==="p"?55:periodo[0]==="m"?38:28),.5,c.linea,x=>x);
}
function resultadoPeriodo(j){
 const c=capturaPeriodo(j),m=momioDe(c.momio),pide=conLinea(c.apuesta);
 if(pide&&c.linea==="")return '<p class="rango">Elige la línea y escribe el momio.</p>';
 if(!m)return `<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio (ejemplo 1.91)."}</p>`;
 const linea=pide?+c.linea:0,s={};
 for(const f in j.periodos){const[g,p,e]=cuentasPeriodo(j.periodos[f][periodo],c.apuesta,linea);s[f]={g,p,e,retorno:g*m+e-1}}
 let[tono,texto]=veredicto(s,m,datos.colchon);
 const ok=calibradoEn(periodo,MERCADO_DE(c.apuesta));
 if(!ok&&tono==="ok")[tono,texto]=["aviso","DUDOSO: paga en papel, pero este mercado no está calibrado."];
 const fila=(f,t)=>s[f]?`<tr><td>${t}</td><td>${pc(s[f].g)}</td><td>${justo([s[f].g,s[f].p])}</td><td>${s[f].retorno>0?"+":""}${Math.round(100*s[f].retorno)}%</td></tr>`:"";
 const emp=(s.linea||s.duela).e;
 return `<p><b>${esc(nombrePeriodo(j,c.apuesta,linea))}</b> <span class="rango">· ${ok?"calibrado":"sin calibrar"}</span></p><table class="tramos"><tr><th>Según</th><th>Ganas</th><th>Momio justo</th><th>Retorno</th></tr>${fila("linea","la línea")}${fila("duela","Duela")}</table>${emp>=.005?`<p class="rango">Se devuelve ${pc(emp)} de las veces.</p>`:""}<p class="nfl-v ${tono}">${texto}</p>`;
}
function panelPeriodos(j){
 if(!j.periodos)return '<div class="panel">Sin mitades ni cuartos para este partido. Corre Actualizar.cmd.</div>';
 if(!PER.some(x=>x[0]===periodo))periodo="m1";
 let s=puntosPorCuarto(j)+`<div class="filtro">${PER.map(([v,t])=>`<button data-np="periodo" data-k="${v}" aria-pressed="${v===periodo}">${t}</button>`).join("")}</div>`;
 s+=`<div class="panel"><h3>${TITULO[periodo]} <span class="rango">según ${fuenteDe(j)==="linea"?"la línea":"Duela"}</span></h3>${periodo==="p"?"":quienGana(j,periodo)}${lineasJustas(j,periodo)}${periodo==="c4"||periodo==="m2"?'<p class="rango">Este periodo no cuenta el tiempo extra; confirma cómo lo paga tu apuesta.</p>':""}</div>`;
 if(!empezo(j)){
  const c=capturaPeriodo(j);
  s+=`<div class="panel"><h3>Revisar un momio</h3><p><label class="rango">Apuesta<select data-np="apuesta">${c.ops.map(([v,t])=>`<option value="${v}"${v===c.apuesta?" selected":""}>${esc(t)}</option>`).join("")}</select></label></p>
  <div class="arriba dos"><label id="nfl-plinea"${conLinea(c.apuesta)?"":" hidden"}>Línea<select data-np="linea">${conLinea(c.apuesta)?opcionesPeriodo(c):""}</select></label><label>Momio<input data-np="momio" type="text" inputmode="decimal" autocomplete="off" value="${esc(c.momio)}"></label></div>
  <div id="nfl-pres">${resultadoPeriodo(j)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
 }
 return s;
}
const ICONOS={partido:'<ellipse cx="12" cy="12" rx="10" ry="6" transform="rotate(-35 12 12)"/><path d="M9 15l6-6M10 11.5l2.5 2.5M11.5 10l2.5 2.5"/>',
 jugadores:'<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.5-4 3-6 6.5-6s6 2 6.5 6M16 4.8a3.5 3.5 0 010 6.4M18 14.5c2 .8 3.2 2.7 3.5 5.5"/>',
 periodos:'<circle cx="12" cy="12" r="9"/><path d="M12 3v9h9"/>',
 rendimiento:'<path d="M5 20v-6M12 20V5M19 20v-10"/>'};
// cifras fijas de los exámenes 2023-2025 (informes en sports/nfl)
function panelExamen(){
 const tabla=(cab,filas)=>`<div class="scroll"><table class="tramos"><tr>${cab.map(x=>`<th>${x}</th>`).join("")}</tr>${filas.map(f=>`<tr>${f.map(x=>`<td>${x}</td>`).join("")}</tr>`).join("")}</table></div>`;
 return `<div class="panel"><h3>Examen con 2023-2025</h3><p class="rango">Simulación con partidos pasados, no apuestas reales.</p>
 ${tabla(["Falla en puntos","Duela","La línea"],[["Diferencia final","10.08","9.79"],["Total","10.45","10.12"]])}<p class="rango">Menos es mejor: la línea sigue acertando más.</p>
 ${tabla(["Picks de jugador","Decía","Salió"],[["Alta probabilidad","86.2%","85.0%"],["Difiere del promedio","65.9%","63.6%"],["Anota TD (grupo 30-39%)","34%","36%"],["Anota TD (grupo 40-49%)","44%","47%"]])}<p class="rango">Las líneas de jugador de la prueba son estimadas, así que no dicen si se gana dinero.</p></div>`;
}
function resumenNFL(){
 const t=datos.picks_calificados&&datos.picks_calificados.total,v=datos.ventaja;
 return cajaResumen(semAcierto("Picks de jugador: ¿acierta lo que dice?",t?t.n:0,t&&t.n?100*t.ganados/t.n:0,t?t.dicho:0)
  +semLinea(v?v.situaciones.map(x=>x.estado):[])+filaSem("<i class='pt mal'></i>","Totales de Duela","No usarlos: en 2026 acertaron 44%. Guíate por la línea."));
}
function panelRendimiento(){
 return resumenNFL()+detalles("nfl-tecnico",(panelVentaja()+panelCalificados()||'<div class="panel">Sin mediciones todavía. Corre Actualizar.cmd.</div>')+panelExamen()+'<p class="nota">Las mitades y los cuartos todavía no se califican con partidos nuevos.</p>');
}
function pintar(){
 if(!datos){raiz.innerHTML=`<div class="panel">${falla||"Cargando…"}</div>`;return}
 const h=horas(datos.generado),ps=datos.partidos;
 let s=`<h1>NFL</h1><p class="estado"><b class="${h>24?"mal":h>2?"aviso":"ok"}">● ${h>24?"Datos muy viejos":h>2?"Datos vencidos":"Datos al día"}</b> · actualizado ${hace(h)}</p><p class="nota">Práctica: no hay ninguna ventaja demostrada en NFL.</p>`;
 s+=datos.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 if(!ps.length){raiz.innerHTML=s+'<div class="panel">No hay partidos próximos cargados.</div>'+panelCalificados()+panelVentaja();return}
 const semanas=[...new Map(ps.map(j=>[claveSemana(j),j])).values()];
 if(!semanas.some(j=>claveSemana(j)===semana))semana=claveSemana(ps.find(j=>!empezo(j))||ps[0]);
 const lista=ps.filter(j=>claveSemana(j)===semana);
 let j=lista.find(x=>x.id===elegido);
 if(!j){j=lista.find(x=>!empezo(x))||lista[0];elegido=j.id}
 s+=`<div class="filtro">${semanas.map(x=>`<button data-nf="semana" data-k="${esc(claveSemana(x))}" aria-pressed="${claveSemana(x)===semana}">${esc(nombreSemana(x))}</button>`).join("")}</div>`;
 s+=`<div class="tira">${lista.map(x=>`<button data-nf="partido" data-k="${esc(x.id)}" aria-pressed="${x.id===elegido}">${badge(x.visita)}${badge(x.local)}<small>${esc(fecha(x.inicio,{weekday:"short",hour:"2-digit",minute:"2-digit",hour12:false}))}</small></button>`).join("")}</div>`;
 const antes=raiz.querySelector(".tira"),corrido=antes?antes.scrollLeft:0,abiertos=[...raiz.querySelectorAll("details[open]")].map(x=>x.id);
 s+=`<nav aria-label="Secciones de NFL">${[["partido","Partido"],["jugadores","Jugadores"],["periodos","Cuartos"],["rendimiento","Rendimiento"]].map(([v,t])=>`<button data-nf="vista" data-k="${v}" aria-current="${v===vista?"page":"false"}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[v]}</svg>${t}</button>`).join("")}</nav>`;
 raiz.innerHTML=s+(vista==="rendimiento"?panelRendimiento():vista==="jugadores"?panelJugadores(j):vista==="periodos"?panelPeriodos(j):tarjeta(j));
 raiz.querySelector(".tira").scrollLeft=corrido;
 abiertos.forEach(id=>{const x=document.getElementById(id);if(x)x.open=true});
}
const actual=()=>datos&&datos.partidos.find(j=>j.id===elegido);

raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-nf]"),j=actual();if(!b||!j)return;
 const que=b.dataset.nf;
 if(que==="vista"){vista=b.dataset.k;pintar()}
 else if(que==="semana"){semana=b.dataset.k;elegido=null;pintar()}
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
raiz.addEventListener("input",ev=>{
 const k=ev.target.dataset.nj,j=actual();if(!k||!j)return;
 const b=borradorJ[j.id]||(borradorJ[j.id]={});b[k]=ev.target.value;
 if(k==="jug"||k==="mer"){delete b.linea;delete b.momio;const y=scrollY;ev.target.blur();pintar();scrollTo(0,y)}
 else document.getElementById("nfl-jres").innerHTML=resultadoJugador(j);
});

raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-np]");if(!b||!actual())return;
 if(b.dataset.np==="periodo")periodo=b.dataset.k;else fuente=b.dataset.k;
 pintar();
});
raiz.addEventListener("input",ev=>{
 const k=ev.target.dataset.np,j=actual();if(!j||!["apuesta","linea","momio"].includes(k))return;
 const b=borradorP[j.id+periodo]||(borradorP[j.id+periodo]={});
 b[k]=ev.target.value;
 if(k==="apuesta"){ // otra apuesta, otra clase de línea: se vuelve a elegir
  delete b.linea;
  const c=capturaPeriodo(j);
  document.getElementById("nfl-plinea").hidden=!conLinea(c.apuesta);
  raiz.querySelector('select[data-np="linea"]').innerHTML=conLinea(c.apuesta)?opcionesPeriodo(c):"";
 }
 document.getElementById("nfl-pres").innerHTML=resultadoPeriodo(j);
});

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
