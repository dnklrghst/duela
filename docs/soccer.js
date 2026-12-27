/* Pestaña Soccer. Lee soccer.json (lo escribe sports/soccer/pagina.py). No toca NBA, NFL ni NHL. */
(function(){
"use strict";

// ---- cuentas (hay pruebas que las revisan) ----
// dist = probabilidad de 0, 1, 2...; línea entera o con medio
function deLinea(dist,linea,lado){
 let mas=0,igual=0,menos=0;
 dist.forEach((p,k)=>{if(k<linea)menos+=p;else if(k===linea)igual+=p});
 mas=Math.max(0,1-menos-igual);
 return{p:lado==="mas"?mas:menos,empate:igual};
}
// activo = el mercado pasó el examen; aviso = la liga se está saliendo del modelo; otra = lo que dice la línea
function veredicto(x,momio,activo,aviso,otra){
 if(!activo)return["aviso","APAGADO: en esta línea Duela no ha demostrado ganarle a un promedio. Sin veredicto."];
 const p=x.p/(1-x.empate);
 if(Math.abs(p-1/momio)>.2)return["mal","Posible error: difiere demasiado del momio. Revisa la línea y el momio."];
 const retorno=x.p*momio+x.empate-1;
 if(retorno<=0)return["mal","NO conviene: paga menos de lo justo."];
 if(retorno<.05)return["aviso","NO conviene: paga apenas lo justo."];
 if(aviso)return["aviso","DUDOSO: en esta liga Duela se está equivocando de nivel en las esquinas."];
 if(otra!=null&&otra*momio-1<=0)return["aviso","DUDOSO: Duela dice que paga bien y la línea no."];
 return["ok","Paga más de lo justo según Duela. Ventaja NO comprobada: tómalo como práctica."];
}
if(typeof module!=="undefined"){module.exports={deLinea,veredicto};return}

// ---- página ----
const raiz=document.getElementById("soccer"),main=document.querySelector("main");
const inicio=location.hash; // nfl.js borra el # al cargar; se guarda antes
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const COLORES=["#0064b1","#c8102e","#007a5e","#5a2d81","#b85a00","#1d428a","#8c1d40","#00788c","#3d5a2a","#444c55"];
const color=e=>COLORES[[...e].reduce((s,c)=>(s*31+c.charCodeAt(0))>>>0,7)%COLORES.length];
const siglas=e=>{const p=e.replace(/^(FC|CF|CD|AC|AS|SC|SV|RC|CA|Club)\s+/i,"").split(/[\s.-]+/).filter(Boolean);return(p.length>2?p.map(x=>x[0]).join(""):p[0]||e).slice(0,3).toUpperCase()};
const badge=(e,c)=>`<span class="eq ${c||""}" style="--eq:${color(e)}">${esc(siglas(e))}</span>`;
const n1=x=>(+x).toFixed(1),n2=x=>(+x).toFixed(2);
const pc=x=>Math.round(100*x)+"%";
const justo=p=>p>0?(1/p).toFixed(2):"—";
const fecha=(t,o)=>new Intl.DateTimeFormat("es-MX",Object.assign({timeZone:"America/Mexico_City"},o)).format(new Date(t));
const horas=t=>(Date.now()-new Date(t))/36e5;
const hace=h=>h<1?"hace menos de 1 h":h<48?"hace "+Math.round(h)+" h":"hace "+Math.round(h/24)+" días";
const empezo=j=>Date.now()>=new Date(j.inicio);
const momioDe=t=>{const m=Number(String(t??"").trim().replace(",","."));return m>1&&isFinite(m)?m:null};
const LINEAS={goles:{total:[1.5,2.5,3.5,4.5],equipo:[.5,1.5,2.5]},esq:{total:[7.5,8.5,9.5,10.5,11.5,12.5],equipo:[2.5,3.5,4.5,5.5,6.5]}};
const MITAD={goles:{total:2.5,equipo:1.5},esq:{total:9.5,equipo:4.5}};

let datos=null,falla="",liga=null,elegido=null,vista="partido";
const borrador={};

// Lo que se muestra de una línea: Duela si el mercado está activo; si no, el promedio de la liga
function mercado(j,que,quien,linea){
 const tipo=quien==="total"?"total":"equipo",activo=datos.ligas[j.liga][que].includes(tipo+" "+linea.toFixed(1));
 const d=que==="goles"?(activo?j.dg:j.lg):(activo?j.de:j.le);
 return{dist:d[quien],activo};
}
const nombre=(j,quien)=>quien==="total"?"Total del partido":j[quien];
function tabla(j,que){
 const filas=["total","local","visita"].map(quien=>{
  const tipo=quien==="total"?"total":"equipo";
  return `<tr><th colspan="4">${esc(nombre(j,quien))}</th></tr>`+LINEAS[que][tipo].map(l=>{
   const m=mercado(j,que,quien,l),mas=deLinea(m.dist,l,"mas").p,cel=p=>`${pc(p)}${m.activo?` <small>(${justo(p)})</small>`:""}`;
   return `<tr class="${m.activo?"":"apagado"}"><td>${l}</td><td>${cel(mas)}</td><td>${cel(1-mas)}</td><td>${m.activo?"activo":"apagado"}</td></tr>`}).join("");
 }).join("");
 return `<div class="scroll"><table class="tramos"><tr><th>Línea</th><th>Más de</th><th>Menos de</th><th></th></tr>${filas}</table></div><p class="rango">Entre paréntesis, el momio justo. «Apagado»: Duela no le ganó a los promedios; el porcentaje en gris es el promedio de la liga.</p>`;
}
function eleccion(j,que){
 const b=borrador[j.id+"|"+que]||{},quien=b.quien||"total",tipo=quien==="total"?"total":"equipo";
 return{quien,lado:b.lado||"mas",linea:b.linea??String(MITAD[que][tipo]),momio:b.momio??""};
}
function resultado(j,que){
 const c=eleccion(j,que),t=String(c.linea).trim().replace(",","."),l=Number(t);
 if(!t||!(l>=0)||(2*l)%1)return '<p class="rango">Escribe la línea (ejemplo 9.5).</p>';
 const m=mercado(j,que,c.quien,l),x=deLinea(m.dist,l,c.lado),momio=momioDe(c.momio);
 let s=m.activo?`<p><b>${pc(x.p)}</b> de ganar${x.empate>.0005?` · ${pc(x.empate)} de empate (se devuelve)`:""} · momio justo ${justo(x.p/(1-x.empate))}</p>`:`<p class="rango">Promedio de la liga: ${pc(x.p)}.</p>`;
 if(!momio)return s+`<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio para ver si conviene."}</p>`;
 const lin=j.linea,otra=que==="goles"&&c.quien==="total"&&lin&&lin.total===l&&lin.mas!=null?(c.lado==="mas"?lin.mas:1-lin.mas):null;
 const v=veredicto(x,momio,m.activo,que==="esq"&&!!datos.ligas[j.liga].aviso,otra);
 return s+`<p class="nfl-v ${v[0]}">${v[1]}</p>`;
}
function captura(j,que){
 if(empezo(j))return '<div class="panel"><h3>Revisar mi línea</h3><p>El partido ya empezó.</p></div>';
 const c=eleccion(j,que),sel=(k,ops,v)=>`<select data-so="${k}" data-q="${que}">${ops.map(([a,t])=>`<option value="${a}"${a===v?" selected":""}>${esc(t)}</option>`).join("")}</select>`;
 const caja=(k,v,ej)=>`<input data-so="${k}" data-q="${que}" type="text" inputmode="decimal" autocomplete="off" placeholder="${ej}" value="${esc(v)}">`;
 return `<div class="panel"><h3>Revisar mi línea de ${que==="esq"?"esquinas":"goles"}</h3><div class="arriba dos"><label>De quién${sel("quien",[["total","Total del partido"],["local",j.local],["visita",j.visita]],c.quien)}</label><label>Lado${sel("lado",[["mas","Más de"],["menos","Menos de"]],c.lado)}</label><label>Línea${caja("linea",c.linea,"9.5")}</label><label>Momio${caja("momio",c.momio,"1.91")}</label></div><div id="so-res-${que}">${resultado(j,que)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
}
function encabezado(j,esq){
 const par=esq?j.esq:j.goles,lado=(e,rol,x)=>`<div>${badge(e,"g")}<div class="nombre">${esc(e)}</div><span class="pts">${n1(x)}</span><div class="rango">${rol}</div></div>`;
 return `<div class="panel hero" style="--ev:${color(j.visita)};--el:${color(j.local)}"><div class="meta"><span>${esc(fecha(j.inicio,{weekday:"short",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",hour12:false}))} CDMX</span><span>${empezo(j)?"Ya empezó":"Estimación"}</span></div><div class="marcador">${lado(j.local,"Local",par[0])}<div class="centro">TOTAL<b>${n1(par[0]+par[1])}</b>${esq?"esquinas esperadas":"goles esperados"}</div>${lado(j.visita,"Visita",par[1])}</div></div>`
 +j.nuevos.map(e=>`<p class="nota">Casi sin historial de ${esc(e)}: Duela lo trata como equipo nuevo.</p>`).join("");
}
function vistaPartido(j){
 const l=j.linea;
 const linea=l&&l.total!=null?`<div class="panel"><h3>Línea publicada</h3><p>Total de goles <b>${l.total}</b>${l.mas!=null?` · la línea le da ${pc(l.mas)} al «más de»`:""}</p><p class="rango">Guardada ${hace(horas(l.visto))}.</p></div>`:"";
 return encabezado(j)+linea+captura(j,"goles")+`<div class="panel"><h3>Goles</h3>${tabla(j,"goles")}</div>`;
}
function vistaEsquinas(j){
 if(!j.esq)return '<div class="panel">Sin datos de esquinas para esta liga.</div>';
 const a=datos.ligas[j.liga].aviso;
 return (a?`<p class="nota">${esc(a)}</p>`:"")+encabezado(j,true)+captura(j,"esq")+`<div class="panel"><h3>Esquinas</h3>${tabla(j,"esq")}</div>`;
}
function vistaRendimiento(){
 const g=datos.ligas[liga],bloque=(titulo,activos,ex)=>{
  const filas=Object.entries(ex&&ex[liga]||{}).map(([k,[dijo,paso]])=>`<tr class="${activos.includes(k)?"":"apagado"}"><td>${esc(k)}</td><td>${n1(dijo)}%</td><td>${n1(paso)}%</td><td>${activos.includes(k)?"activo":"apagado"}</td></tr>`).join("");
  return `<div class="panel"><h3>${titulo}: ${activos.length} activos</h3>${filas?`<div class="scroll"><table class="tramos"><tr><th>Más de</th><th>Dijo</th><th>Pasó</th><th></th></tr>${filas}</table></div>`:`<p>${activos.length?esc(activos.join(", ")):"Ninguno."}</p>`}</div>`};
 const n=g.nivel;
 return (n?`<div class="panel"><h3>Esquinas recientes en ${esc(g.nombre)}</h3><p>Últimos ${n.n} partidos (hasta ${esc(n.hasta)}): pasaron <b>${n1(n.real)}</b> por partido; Duela esperaba <b>${n1(n.modelo)}</b>.</p></div>`:"")
 +bloque("Goles",g.goles,datos.examen_goles)+bloque("Esquinas",g.esq,datos.examen_esq)
 +'<p class="rango">Examen con partidos de 2023 a 2026 que no se usaron para ajustar. «Equipo»: el mercado de un solo equipo. No se ha comprobado ventaja contra las casas.</p>';
}
const ICONOS={partido:'<circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 5h-5L8 10z"/>',esquinas:'<path d="M6 21V3l11 4-11 4M3 21h9"/>',rendimiento:'<path d="M5 20v-6M12 20V5M19 20v-10"/>'};
const CREDITO='<p class="rango">Datos: open-matchday (uso no comercial), Club-Football-Match-Data de xgabora, openfootball y ESPN.</p>';
function pintar(){
 if(!datos){raiz.innerHTML=`<h1>Soccer</h1><div class="panel">${falla||"Cargando…"}</div>`;return}
 const h=horas(datos.generado),claves=Object.keys(datos.ligas),de=k=>datos.partidos.filter(j=>j.liga===k);
 if(!liga)liga=(datos.partidos.find(j=>!empezo(j))||{}).liga||claves[0];
 let s=`<h1>Soccer</h1><p class="estado"><b class="${h>24?"mal":h>2?"aviso":"ok"}">● ${h>24?"Datos muy viejos":h>2?"Datos vencidos":"Datos al día"}</b> · actualizado ${hace(h)}</p><p class="nota">Práctica: no hay ninguna ventaja demostrada en soccer.</p>`;
 s+=datos.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 s+=`<div class="ligas">${claves.map(k=>`<button data-so="liga" data-k="${k}" aria-pressed="${k===liga}">${esc(datos.ligas[k].nombre)} · ${de(k).length}</button>`).join("")}</div>`;
 const nav=`<nav aria-label="Secciones de soccer">${[["partido","Partido"],["esquinas","Esquinas"],["rendimiento","Rendimiento"]].map(([v,t])=>`<button data-so="vista" data-k="${v}" aria-current="${v===vista?"page":"false"}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[v]}</svg>${t}</button>`).join("")}</nav>`;
 const lista=de(liga);let j=lista.find(x=>x.id===elegido);
 if(!j){j=lista.find(x=>!empezo(x))||lista[0];elegido=j?j.id:null}
 if(j)s+=`<div class="tira">${lista.map(x=>`<button data-so="partido" data-k="${esc(x.id)}" aria-pressed="${x.id===elegido}"><span>${esc(x.local)}</span><span>${esc(x.visita)}</span><small>${esc(fecha(x.inicio,{weekday:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false}))}</small></button>`).join("")}</div>`;
 const antes=raiz.querySelector(".tira"),corrido=antes?antes.scrollLeft:0,ligas=raiz.querySelector(".ligas"),lx=ligas?ligas.scrollLeft:0;
 raiz.innerHTML=s+nav+(vista==="rendimiento"?vistaRendimiento():!j?'<div class="panel">No hay partidos de esta liga en los próximos 7 días.</div>':vista==="esquinas"?vistaEsquinas(j):vistaPartido(j))+CREDITO;
 raiz.querySelector(".ligas").scrollLeft=lx;
 const tira=raiz.querySelector(".tira"),activo=tira&&tira.querySelector("[aria-pressed=true]");
 if(activo){tira.scrollLeft=corrido;const a=activo.getBoundingClientRect(),t=tira.getBoundingClientRect();if(a.width&&(a.left<t.left||a.right>t.right))tira.scrollLeft+=a.left-t.left-(t.width-a.width)/2}
}
const actual=()=>datos&&datos.partidos.find(j=>j.id===elegido);
raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-so]");if(!b||!datos)return;
 const que=b.dataset.so;
 if(que==="vista")vista=b.dataset.k;else if(que==="liga"){liga=b.dataset.k;elegido=null}else if(que==="partido")elegido=b.dataset.k;else return;
 pintar();
});
raiz.addEventListener("input",ev=>{
 const k=ev.target.dataset.so,que=ev.target.dataset.q,j=actual();if(!k||!que||!j)return;
 const id=j.id+"|"+que;borrador[id]=Object.assign({},borrador[id],{[k]:ev.target.value});
 if(k==="quien"){delete borrador[id].linea;const y=scrollY;pintar();scrollTo(0,y)}
 else document.getElementById("so-res-"+que).innerHTML=resultado(j,que);
});
async function cargar(){
 try{
  const r=await fetch("soccer.json?x="+Date.now(),{cache:"no-store"});if(!r.ok)throw new Error(r.status);
  datos=await r.json();falla="";
 }catch(e){if(!datos)falla="Todavía no hay datos de soccer. Corre Cargar_SOCCER.cmd y luego Actualizar.cmd."}
 if(!document.activeElement?.matches?.("#soccer input,#soccer select"))pintar();
}
function deporte(d){
 const soc=d==="soc";
 main.classList.toggle("en-soc",soc);raiz.hidden=!soc;
 if(soc){try{history.replaceState(null,"","#soccer")}catch(e){}pintar()}
}
// nfl.js y nhl.js ponen sus botones al cargar; aquí se agrega soccer encima sin cambiarlos
document.addEventListener("DOMContentLoaded",()=>{
 document.querySelectorAll(".deportes button[data-d]").forEach(b=>{const antes=b.onclick;b.onclick=e=>{if(antes)antes.call(b,e);deporte(b.dataset.d)}});
 if(inicio==="#soccer")document.querySelector('.deportes button[data-d="soc"]').click();
});
cargar();setInterval(cargar,300000);
})();
