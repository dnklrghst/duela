/* Pestaña Soccer. Lee soccer.json (lo escribe sports/soccer/pagina.py). No toca NBA, NFL ni NHL. */
(function(){
"use strict";

// ---- cuentas (hay pruebas que las revisan) ----
const pc=x=>Math.round(100*x)+"%";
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
 if(aviso)return["aviso","DUDOSO: en esta liga Duela se está equivocando de nivel en los córners."];
 if(otra!=null&&otra*momio-1<=0)return["aviso","DUDOSO: Duela dice que paga bien y la línea no."];
 return["ok","Paga más de lo justo según Duela. Ventaja NO comprobada: tómalo como práctica."];
}
// Apuestas de resultado y de goles. d = distribuciones de Duela, l = promedio de la liga; activos = mercados que
// pasaron el examen; pre = "" (partido), "1t " o "2t ". Devuelve null si falta una línea válida.
function apuesta(d,l,activos,pre,clave,linea){
 const usa=m=>{const activo=m!==null&&activos.includes(pre+m);return{activo,x:activo?d:l}};
 const suma=(x,f)=>x.margen.reduce((s,p,i)=>s+(f(i-10)?p:0),0);
 const sale=(u,p,empate)=>({p,empate:empate||0,activo:u.activo});
 const simple={gl:["tres",k=>k>0],ge:["tres",k=>k===0],gv:["tres",k=>k<0],"1x":["doble",k=>k>=0],x2:["doble",k=>k<=0],"12":["doble",k=>k!==0]}[clave];
 if(simple){const u=usa(simple[0]);return sale(u,suma(u.x,simple[1]))}
 if(clave==="bs"||clave==="bn"){const u=usa("ambos");return sale(u,clave==="bs"?u.x.ambos:1-u.x.ambos)}
 if(clave==="dl"||clave==="dv"){const u=usa("sin empate"),g=clave==="dl"?1:-1;return sale(u,suma(u.x,k=>k*g>0),suma(u.x,k=>k===0))}
 if(linea===null||!isFinite(linea)||(2*linea)%1)return null;
 if(clave==="hl"||clave==="hv"){
  const g=clave==="hl"?1:-1,a=Math.abs(linea);
  const u=usa(linea===-.5?"tres":linea===.5?"doble":linea===0?"sin empate":a===1||a===1.5?"handicap":null);
  return sale(u,suma(u.x,k=>k*g+linea>0),suma(u.x,k=>k*g+linea===0));
 }
 if(linea<0)return null;
 const quien={t:"total",l:"local",v:"visita"}[clave[0]],u=usa((quien==="total"?"total ":"equipo ")+linea.toFixed(1));
 const x=deLinea(u.x[quien],linea,clave[1]==="m"?"mas":"menos");return sale(u,x.p,x.empate);
}
// Corrección aprendida de los partidos ya calificados (solo existe si demostró mejorar)
function corregir(p,d){return d&&p>0&&p<1?1/(1+Math.exp(-(Math.log(p/(1-p))+d))):p}
// p = probabilidades calibradas del jugador; activos = mercados que pasaron el examen
function deJugador(p,activos,stat,linea,lado){
 const k=stat+" "+linea.toFixed(1);
 if(!activos.includes(k))return{estado:(2*linea)%2===1?"apagado":"sin calibrar"};
 if(!(k in p))return{estado:"sin calibrar"};
 return{estado:"calibrada",p:lado==="mas"?p[k]:1-p[k]};
}
// Más o menos en una línea. p = probabilidad de "más de" según Duela. Siempre escoge un lado.
// desde = momio mínimo para que valga (mismo margen de 5% que los candidatos)
function lectura(p){
 const lado=p>=.5?"mas":"menos",q=Math.max(p,1-p);
 return{lado,q,texto:(lado==="mas"?"MÁS ":"MENOS ")+pc(q),fuerza:q>=.6?"Fuerte":q>=.55?"Media":"Volado",desde:Math.ceil(105/q)/100};
}
// Cuántos de los partidos recientes pasaron la línea. cual: "total", "propio" o "rival"
function pasaron(filas,linea,cual){
 const v=filas.map(f=>cual==="total"?f[0]+f[1]:cual==="propio"?f[0]:f[1]);
 return[v.filter(x=>x>linea).length,v.length];
}
if(typeof module!=="undefined"){module.exports={deLinea,veredicto,apuesta,corregir,deJugador,lectura,pasaron};return}

// ---- página ----
const raiz=document.getElementById("soccer"),main=document.querySelector("main");
const inicio=location.hash; // nfl.js borra el # al cargar; se guarda antes
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const COLORES=["#0064b1","#c8102e","#007a5e","#5a2d81","#b85a00","#1d428a","#8c1d40","#00788c","#3d5a2a","#444c55"];
const color=e=>COLORES[[...e].reduce((s,c)=>(s*31+c.charCodeAt(0))>>>0,7)%COLORES.length];
const siglas=e=>{const p=e.replace(/^(FC|CF|CD|AC|AS|SC|SV|RC|CA|Club)\s+/i,"").split(/[\s.-]+/).filter(Boolean);return(p.length>2?p.map(x=>x[0]).join(""):p[0]||e).slice(0,3).toUpperCase()};
const badge=(e,c)=>`<span class="eq ${c||""}" style="--eq:${color(e)}">${esc(siglas(e))}</span>`;
const n1=x=>(+x).toFixed(1),n2=x=>(+x).toFixed(2);
const justo=p=>p>0?(1/p).toFixed(2):"—";
const fecha=(t,o)=>new Intl.DateTimeFormat("es-MX",Object.assign({timeZone:"America/Mexico_City"},o)).format(new Date(t));
const horas=t=>(Date.now()-new Date(t))/36e5;
const hace=h=>h<1?"hace menos de 1 h":h<48?"hace "+Math.round(h)+" h":"hace "+Math.round(h/24)+" días";
const empezo=j=>Date.now()>=new Date(j.inicio);
const momioDe=t=>{const m=Number(String(t??"").trim().replace(",","."));return m>1&&isFinite(m)?m:null};
const LINEAS={goles:{total:[1.5,2.5,3.5,4.5],equipo:[.5,1.5,2.5]},esq:{total:[7.5,8.5,9.5,10.5,11.5,12.5],equipo:[2.5,3.5,4.5,5.5,6.5]},tj:{total:[2.5,3.5,4.5,5.5,6.5],equipo:[.5,1.5,2.5,3.5]}};
const MITAD={goles:{total:2.5,equipo:1.5},esq:{total:9.5,equipo:4.5},tj:{total:4.5,equipo:1.5}};
const NOMBRES={tres:"Ganador local (3 vías)",doble:"Local o empate (doble)","sin empate":"Empate no apuesta",handicap:"Hándicap ±1 y ±1.5",ambos:"Ambos anotan"};
const COSA={goles:"goles",esq:"córners",tj:"tarjetas"},EJEMPLO={goles:"2.5",esq:"9.5",tj:"4.5"};

let datos=null,falla="",liga=null,elegido=null,vista="mejor",seccion="goles";
const SECCIONES=[["goles","Goles"],["esq","Córners"],["res","Resultado"],["mitades","Mitades"],["tarjetas","Tarjetas"]];
const plegada=(que,titulo)=>`<details id="so-t-${que}"><summary>Todas las líneas de ${COSA[que]}</summary>${titulo}${botonApagados}</details>`;
const borrador={};

// Lo que se muestra de una línea: Duela si el mercado está activo; si no, el promedio de la liga
function mercado(j,que,quien,linea){
 const tipo=quien==="total"?"total":"equipo",g=datos.ligas[j.liga];
 const activo=(que==="tj"?g.mk:g[que]).includes((que==="tj"?"tj ":"")+tipo+" "+linea.toFixed(1));
 const ajuste=activo&&datos.ventaja&&datos.ventaja.correcciones[({goles:"",esq:"esq ",tj:"tj "})[que]+tipo+" "+linea.toFixed(1)]||0;
 if(que==="tj")return{dist:(activo?j.tj.d:j.tj.l)[quien],activo,ajuste};
 const d=que==="goles"?(activo?j.dg:j.lg):(activo?j.de:j.le);
 return{dist:d[quien],activo,ajuste};
}
const nombre=(j,quien)=>quien==="total"?"Total del partido":j[quien];
const SIN_ACTIVOS='<p class="rango todo-ap">Aquí todo está apagado: Duela no tiene nada que aportar.</p>';
function tabla(j,que){
 let algo=false;
 const filas=["total","local","visita"].map(quien=>{
  const tipo=quien==="total"?"total":"equipo";
  const hay=LINEAS[que][tipo].some(l=>mercado(j,que,quien,l).activo);algo=algo||hay;
  return `<tr class="${hay?"":"apagado"}"><th colspan="4">${esc(nombre(j,quien))}</th></tr>`+LINEAS[que][tipo].map(l=>{
   const m=mercado(j,que,quien,l),mas=corregir(deLinea(m.dist,l,"mas").p,m.ajuste),cel=p=>`${pc(p)}${m.activo?` <small>(${justo(p)})</small>`:""}`;
   return `<tr class="${m.activo?"":"apagado"}"><td>${l}</td><td>${cel(mas)}</td><td>${cel(1-mas)}</td><td>${m.activo?"activo":"apagado"}</td></tr>`}).join("");
 }).join("");
 return (algo?"":SIN_ACTIVOS)+`<div class="scroll"><table class="tramos"><tr><th>Línea</th><th>Más de</th><th>Menos de</th><th></th></tr>${filas}</table></div><p class="rango">Entre paréntesis, el momio justo. «Apagado»: Duela no le ganó a los promedios; el porcentaje en gris es el promedio de la liga.</p>`;
}
function eleccion(j,que){
 const b=borrador[j.id+"|"+que]||{},quien=b.quien||"total",tipo=quien==="total"?"total":"equipo";
 return{quien,lado:b.lado||"mas",linea:b.linea??String(MITAD[que][tipo]),momio:b.momio??""};
}
function resultado(j,que){
 const c=eleccion(j,que),t=String(c.linea).trim().replace(",","."),l=Number(t);
 if(!t||!(l>=0)||(2*l)%1)return `<p class="rango">Escribe la línea (ejemplo ${EJEMPLO[que]}).</p>`;
 const m=mercado(j,que,c.quien,l),x=deLinea(m.dist,l,c.lado),momio=momioDe(c.momio);
 if(m.ajuste)x.p=corregir(x.p,c.lado==="mas"?m.ajuste:-m.ajuste);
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
 return `<div class="panel"><h3>Revisar mi línea de ${COSA[que]}</h3><div class="arriba dos"><label>De quién${sel("quien",[["total","Total del partido"],["local",j.local],["visita",j.visita]],c.quien)}</label><label>Lado${sel("lado",[["mas","Más de"],["menos","Menos de"]],c.lado)}</label><label>Línea${caja("linea",c.linea,EJEMPLO[que])}</label><label>Momio${caja("momio",c.momio,"1.91")}</label></div><div id="so-res-${que}">${resultado(j,que)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
}
function encabezado(j,esq){
 const par=esq?j.esq:j.goles,lado=(e,rol,x)=>`<div>${badge(e,"g")}<div class="nombre">${esc(e)}</div><span class="pts">${n1(x)}</span><div class="rango">${rol}</div></div>`;
 return `<div class="panel hero" style="--ev:${color(j.visita)};--el:${color(j.local)}"><div class="meta"><span>${esc(fecha(j.inicio,{weekday:"short",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",hour12:false}))} CDMX</span><span>${empezo(j)?"Ya empezó":"Estimación"}</span></div><div class="marcador">${lado(j.local,"Local",par[0])}<div class="centro">TOTAL<b>${n1(par[0]+par[1])}</b>${esq?"córners esperados":"goles esperados"}</div>${lado(j.visita,"Visita",par[1])}</div></div>`
 +j.nuevos.map(e=>`<p class="nota">Casi sin historial de ${esc(e)}: Duela lo trata como equipo nuevo.</p>`).join("");
}
// ---- ganador, hándicap, ambos anotan y mitades ----
const fuentes=(j,pre)=>{const g=datos.ligas[j.liga];return pre?{d:j[pre].d,l:j[pre].l,act:g.mk,pre:pre+" "}:{d:j.dg,l:j.lg,act:g.goles.concat(g.mk),pre:""}};
const APUESTAS=j=>[["gl","Gana "+j.local],["ge","Empate"],["gv","Gana "+j.visita],["1x",j.local+" o empate"],["x2",j.visita+" o empate"],["12","Cualquiera gana (sin empate final)"],["dl",j.local+", empate no apuesta"],["dv",j.visita+", empate no apuesta"],["hl","Hándicap "+j.local],["hv","Hándicap "+j.visita],["bs","Ambos anotan: sí"],["bn","Ambos anotan: no"]];
const GOLES_MITAD=j=>[["tm","Total: más de"],["tn","Total: menos de"],["lm",j.local+": más de"],["ln",j.local+": menos de"],["vm",j.visita+": más de"],["vn",j.visita+": menos de"]];
const conLinea=c=>/^(h|t|l|v)/.test(c);
const numero=t=>{const s=String(t??"").trim().replace(",",".");return s&&isFinite(Number(s))?Number(s):null};
function tablaApuestas(j,pre,filas){
 const f=fuentes(j,pre);
 const cuerpo=filas.map(([clave,linea,texto])=>{const x=apuesta(f.d,f.l,f.act,f.pre,clave,linea);
  return `<tr class="${x.activo?"":"apagado"}"><td>${esc(texto)}</td><td>${pc(x.p)}${x.empate>.0005?` <small>+${pc(x.empate)} devuelto</small>`:""}</td><td>${x.activo?justo(x.p/(1-x.empate)):"—"}</td><td>${x.activo?"activo":"apagado"}</td></tr>`}).join("");
 return `<div class="scroll"><table class="tramos ap"><tr><th>Apuesta</th><th>Sale</th><th>Momio justo</th><th></th></tr>${cuerpo}</table></div>`;
}
function filasResultado(j){
 const con=[];APUESTAS(j).forEach(([k,t])=>{if(k[0]==="h")[-1.5,-1,1,1.5].forEach(l=>con.push([k,l,`${t} ${l>0?"+":""}${l}`]));else con.push([k,null,t])});
 return con;
}
const filasGoles=j=>[["tm",.5],["tm",1.5],["tm",2.5],["lm",.5],["lm",1.5],["vm",.5],["vm",1.5]].map(([k,l])=>[k,l,`${k==="tm"?"Total":k==="lm"?j.local:j.visita}: más de ${l}`]);
const GRUPOS_AP=[["Ganador",k=>!/^(h|bs|bn|tm|lm|vm)/.test(k)],["Hándicap",k=>k[0]==="h"],["Ambos anotan",k=>k==="bs"||k==="bn"],["Goles",k=>/^(tm|lm|vm)$/.test(k)]];
function apuestasPorGrupo(j,pre,filas){
 const f=fuentes(j,pre);
 return GRUPOS_AP.map(([titulo,es])=>{
  const mias=filas.filter(x=>es(x[0]));if(!mias.length)return"";
  const hay=mias.some(([k,l])=>apuesta(f.d,f.l,f.act,f.pre,k,l).activo);
  return `<h4>${titulo}</h4>`+(hay?"":SIN_ACTIVOS)+`<div class="${hay?"":"nada"}">${tablaApuestas(j,pre,mias)}</div>`;
 }).join("");
}
function eleccionAp(j,q){const b=borrador[j.id+"|"+q]||{};return{apuesta:b.apuesta||"gl",linea:b.linea??"",momio:b.momio??""}}
function resultadoAp(j,q){
 const c=eleccionAp(j,q),f=fuentes(j,q==="res"?"":q),x=apuesta(f.d,f.l,f.act,f.pre,c.apuesta,conLinea(c.apuesta)?numero(c.linea):null),momio=momioDe(c.momio);
 if(!x)return '<p class="rango">Escribe la línea (entera o con .5; en hándicap con signo, ejemplo -1.5). Las líneas de cuarto no se calculan.</p>';
 let s=x.activo?`<p><b>${pc(x.p)}</b> de ganar${x.empate>.0005?` · ${pc(x.empate)} de que se devuelva`:""} · momio justo ${justo(x.p/(1-x.empate))}</p>`:`<p class="rango">Promedio de la liga: ${pc(x.p)}.</p>`;
 if(!momio)return s+`<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio para ver si conviene."}</p>`;
 const v=veredicto(x,momio,x.activo,false,null);
 return s+`<p class="nfl-v ${v[0]}">${v[1]}</p>`;
}
function capturaAp(j,q){
 const titulo=q==="res"?"Revisar mi apuesta de resultado":`Revisar mi apuesta de la ${q==="1t"?"1ª":"2ª"} mitad`;
 if(empezo(j))return `<div class="panel"><h3>${titulo}</h3><p>El partido ya empezó.</p></div>`;
 const c=eleccionAp(j,q),ops=q==="res"?APUESTAS(j):APUESTAS(j).concat(GOLES_MITAD(j));
 const caja=(k,v,ej,modo)=>`<input data-so="${k}" data-q="${q}" type="text" inputmode="${modo}" autocomplete="off" placeholder="${ej}" value="${esc(v)}">`;
 return `<div class="panel"><h3>${titulo}</h3><div class="arriba dos"><label>Apuesta<select data-so="apuesta" data-q="${q}">${ops.map(([a,t])=>`<option value="${a}"${a===c.apuesta?" selected":""}>${esc(t)}</option>`).join("")}</select></label>${conLinea(c.apuesta)?`<label>Línea${caja("linea",c.linea,c.apuesta[0]==="h"?"-1.5":"1.5","text")}</label>`:""}<label>Momio${caja("momio",c.momio,"1.91","decimal")}</label></div><div id="so-res-${q}">${resultadoAp(j,q)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
}
const APAGADO='<p class="rango">«Apagado»: Duela no le ganó a las comparaciones simples; el porcentaje en gris es el promedio de la liga.</p>';
function vistaMitades(j){
 return [["1t","1ª mitad"],["2t","2ª mitad"]].map(([q,t])=>{
  if(!j[q])return `<div class="panel"><h3>${t}</h3><p>Esta liga no tiene marcadores al descanso suficientes.</p></div>`;
  const g=j[q].goles;
  return capturaAp(j,q)+`<div class="panel"><h3>${t}</h3><p class="rango">Goles esperados: ${esc(j.local)} ${n2(g[0])} · ${esc(j.visita)} ${n2(g[1])}.</p>${apuestasPorGrupo(j,q,filasResultado(j).concat(filasGoles(j)))}${APAGADO}</div>`}).join("");
}
function vistaTarjetas(j){
 if(!j.tj)return '<div class="panel">Sin datos de tarjetas para esta liga.</div>';
 const [a,b]=j.tj.esperadas;
 return `<div class="panel"><h3>Tarjetas esperadas</h3><p>${esc(j.local)} <b>${n1(a)}</b> · ${esc(j.visita)} <b>${n1(b)}</b> · total <b>${n1(a+b)}</b></p><p class="rango">Cada amarilla y cada roja cuentan 1. Revisa cómo las cuenta tu casa. No hay datos del árbitro.</p></div>`+captura(j,"tj")+plegada("tj",tabla(j,"tj"));
}
const JSTAT=[["goles","Gol"],["asistencias","Asis"],["tiros","Tiros"],["puerta","A puerta"],["faltas","Faltas"]];
const POS={POR:"Portero",DEF:"Defensa",MED:"Medio",DEL:"Delantero"};
// ---- quién no juega: lo marca la persona, porque la fuente casi nunca trae bajas ----
const leerFuera=()=>{try{const x=JSON.parse(localStorage.getItem("duela_soc_fuera"));return x&&typeof x==="object"?x:{}}catch(e){return{}}};
let fueraMio=leerFuera();
const juega=(j,id)=>!(fueraMio[j.id]||[]).includes(String(id));
function marcar(j,id,fuera){
 const lista=(fueraMio[j.id]||[]).filter(x=>x!==String(id));if(fuera)lista.push(String(id));
 if(lista.length)fueraMio[j.id]=lista;else delete fueraMio[j.id];
 Object.keys(fueraMio).slice(0,Math.max(0,Object.keys(fueraMio).length-60)).forEach(k=>delete fueraMio[k]);
 try{localStorage.setItem("duela_soc_fuera",JSON.stringify(fueraMio))}catch(e){}
}
function quienNoJuega(j){
 if(empezo(j))return"";
 const todos=["local","visita"].flatMap(l=>j.jug[l].j.map(x=>({x,equipo:j[l]})));
 const ops=todos.filter(o=>juega(j,o.x.id)).map(o=>`<option value="${esc(o.x.id)}">${esc(o.equipo+" · "+o.x.n)}</option>`).join("");
 const fuera=todos.filter(o=>!juega(j,o.x.id)).map(o=>`<button class="ficha out" data-so="volver" data-k="${esc(o.x.id)}">${esc(o.x.n)} ✕</button>`).join("");
 return `<div class="panel"><h3>¿Quién no juega?</h3><div class="arriba dos"><label>Marcar baja<select data-so="fuera" data-q="jug"><option value="">Elige jugador…</option>${ops}</select></label></div>${fuera}<p class="rango">La fuente casi nunca avisa lesiones: revísalo tú. Se quita de candidatos y tablas y se recuerda en este navegador. No reparte sus minutos entre los demás.</p></div>`;
}
// ---- candidatos (S8) ----
const ESTAD={goles:"Goles",asistencias:"Asistencias",gol_asis:"Gol o asistencia",tiros:"Tiros",puerta:"Tiros a puerta",faltas:"Faltas cometidas",recibidas:"Faltas recibidas",tarjeta:"Tarjetas",atajadas:"Atajadas"};
const SIN_LINEA='<p class="rango">No son picks: no hay línea ni momio real. Solo convendría si tu línea es igual y paga al menos lo de «Desde».</p>';
const filasCand=(cab,filas)=>`<div class="scroll"><table class="tramos ap"><tr>${cab.map(c=>`<th>${c}</th>`).join("")}</tr>${filas.map(f=>`<tr>${f.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</table></div>`;
function candidatos(j,solo){
 if(empezo(j))return"";
 const lista=(j.cand||[]).filter(c=>!solo||c.que===solo);
 const motivos=(j.bloqueo||[]).filter(t=>!solo||t.includes(solo==="esq"?"esquinas":COSA[solo])||t.includes("historial")).map(t=>`<p class="nota">${esc(t)}</p>`).join("");
 const filas=lista.map(c=>[`${esc(nombre(j,c.quien))}<small>${c.lado==="mas"?"Más de":"Menos de"} ${c.linea} ${COSA[c.que]}</small>`,pc(c.p),c.desde.toFixed(2)]);
 return `<div class="panel"><h3>Candidatos</h3>${motivos}${filas.length?filasCand(["Apuesta","Duela","Desde"],filas)+SIN_LINEA:'<p class="rango">Ningún candidato cumple en este partido.</p>'}</div>`;
}
function candidatosJugador(j){
 if(empezo(j))return"";
 const quien=c=>`${esc(c.n)}<small>${esc(j[c.lado_equipo])}</small>`;
 const a=(j.cand_jug||[]).filter(c=>juega(j,c.id)).map(c=>[quien(c)+`<small>Más de ${c.linea} · ${ESTAD[c.stat]}</small>`,pc(c.p),c.desde.toFixed(2)]);
 const g=(j.anotan||[]).filter(c=>juega(j,c.id)).map(c=>[quien(c),pc(c.p),justo(c.p),c.desde.toFixed(2)]);
 return `<div class="panel"><h3>Candidatos de jugador</h3>${a.length?filasCand(["Jugador","Duela","Desde"],a)+SIN_LINEA:'<p class="rango">Ningún candidato cumple en este partido.</p>'}</div><div class="panel"><h3>Anotadores</h3>${g.length?filasCand(["Jugador","Anota","Justo","Desde"],g):'<p class="rango">Sin porcentajes calibrados en este partido.</p>'}</div>`;
}
function eleccionJug(j){
 const todos=["local","visita"].flatMap(l=>j.jug[l].j.filter(x=>juega(j,x.id)).map(x=>({x,lado:l}))),b=borrador[j.id+"|jug"]||{};
 const t=todos.find(o=>o.x.id===b.jugador)||todos.find(o=>o.x.g!=="POR")||todos[0];
 if(!t)return null;
 const stats=Object.keys(ESTAD).filter(s=>(s==="atajadas")===(t.x.g==="POR"));
 return{todos,x:t.x,modo:t.x.t===null?"sin":"con",stats,stat:stats.includes(b.stat)?b.stat:stats[0],lado:b.lado||"mas",linea:b.linea??"0.5",momio:b.momio??""};
}
function resultadoJug(j){
 const c=eleccionJug(j),l=numero(c.linea);
 if(l===null||l<0||(2*l)%1)return'<p class="rango">Escribe la línea (ejemplo 0.5 o 1.5).</p>';
 const r=deJugador(c.x.p||{},datos.jug_mercados[c.modo],c.stat,l,c.lado),momio=momioDe(c.momio);
 if(r.estado!=="calibrada")return`<p class="nfl-v aviso">${r.estado==="apagado"?"APAGADO: esta línea no se examinó o no pasó el examen.":"SIN CALIBRAR: para este jugador y línea no hay un porcentaje confiable."} Sin veredicto.</p>`;
 const s=`<p><b>${pc(r.p)}</b> de ganar <b>si juega</b> · momio justo ${justo(r.p)}</p>`;
 if(!momio)return s+`<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio para ver si conviene."}</p>`;
 const v=veredicto({p:r.p,empate:0},momio,true,false,null);
 return s+`<p class="nfl-v ${v[0]}">${v[1]}</p>`+(c.x.duda?'<p class="nota">Está en duda: confirma que juegue.</p>':"");
}
function capturaJug(j){
 if(empezo(j)||!datos.jug_mercados)return"";
 const c=eleccionJug(j);if(!c)return"";
 const sel=(k,ops,v)=>`<select data-so="${k}" data-q="jug">${ops.map(([a,t])=>`<option value="${esc(a)}"${a===v?" selected":""}>${esc(t)}</option>`).join("")}</select>`;
 const caja=(k,v,ej)=>`<input data-so="${k}" data-q="jug" type="text" inputmode="decimal" autocomplete="off" placeholder="${ej}" value="${esc(v)}">`;
 return `<div class="panel"><h3>Revisar mi línea de jugador</h3><div class="arriba dos"><label>Jugador${sel("jugador",c.todos.map(o=>[o.x.id,j[o.lado]+" · "+o.x.n+(o.x.duda?" (en duda)":"")]),c.x.id)}</label><label>Estadística${sel("stat",c.stats.map(s=>[s,ESTAD[s]]),c.stat)}</label><label>Lado${sel("lado",[["mas","Más de"],["menos","Menos de"]],c.lado)}</label><label>Línea${caja("linea",c.linea,"0.5")}</label><label>Momio${caja("momio",c.momio,"1.91")}</label></div><div id="so-res-jug">${resultadoJug(j)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
}
function vistaJugadores(j){
 if(!j.jug)return '<div class="panel">Sin datos de jugadores para este partido.</div>';
 const act=datos.jug_activos,clase=s=>act.includes(s)?"":' class="apagado"';
 const celda=(x,s)=>`<td${clase(s)}>${x.s[s]==null?"—":n2(x.s[s])}</td>`;
 const equipo=(lado)=>{
  const e=j.jug[lado],nombre=j[lado],quien=x=>`<td>${esc(x.n)}<small>${POS[x.g]||""} · ${x.m} min${x.t===true?" · titular":x.t===false?" · banca":""}${x.pj<8?" · pocos partidos":""}</small></td>`;
  const porteros=e.j.filter(x=>x.g==="POR"&&juega(j,x.id)),campo=e.j.filter(x=>x.g!=="POR"&&juega(j,x.id));
  const aviso=e.conf?'<p class="rango">Con la alineación publicada.</p>':'<p class="nota">Sin alineación confirmada: no se sabe quién es titular.</p>';
  if(!e.j.length)return `<div class="panel"><h3>${esc(nombre)}</h3><p>Sin partidos suficientes de sus jugadores.</p></div>`;
  return `<div class="panel"><h3>${esc(nombre)}</h3>${aviso}${e.fuera.length?`<p class="rango">Fuera según la fuente: ${esc(e.fuera.join(", "))}.</p>`:""}<div class="scroll"><table class="tramos ap jug"><tr><th>Jugador</th>${JSTAT.map(([,t])=>`<th>${t}</th>`).join("")}</tr>${campo.map(x=>`<tr>${quien(x)}${JSTAT.map(([s])=>celda(x,s)).join("")}</tr>`).join("")}</table></div>${porteros.length?`<div class="scroll"><table class="tramos ap"><tr><th>Portero</th><th>Atajadas</th></tr>${porteros.map(x=>`<tr>${quien(x)}${celda(x,"atajadas")}</tr>`).join("")}</table></div>`:""}</div>`};
 return `<p class="rango">Lo que se espera de cada jugador <b>si juega</b>: un promedio, no una probabilidad. ${act.length?"":"Nada pasó el examen: se muestra su promedio reciente. "}No hay líneas de jugador para comparar.</p>`+quienNoJuega(j)+candidatosJugador(j)+capturaJug(j)+equipo("local")+equipo("visita");
}
function vistaGoles(j){
 const l=j.linea;
 const linea=l&&l.total!=null?`<div class="panel"><h3>Línea publicada</h3><p>Total de goles <b>${l.total}</b>${l.mas!=null?` · la línea le da ${pc(l.mas)} al «más de»`:""}</p><p class="rango">Guardada ${hace(horas(l.visto))}.</p></div>`:"";
 return linea+avisoBajas(j)+panelLectura(j,"goles")+candidatos(j,"goles")+captura(j,"goles")+plegada("goles",tabla(j,"goles"));
}
const vistaResultado=j=>capturaAp(j,"res")+`<div class="panel"><h3>Resultado</h3>${apuestasPorGrupo(j,"",filasResultado(j))}${APAGADO}<p class="rango">A 90 minutos más reposición.</p></div>`+botonApagados;
// Todo lo de un partido en un solo lugar, separado por secciones
function vistaPartido(j){
 const cuerpo={goles:vistaGoles,esq:vistaEsquinas,res:vistaResultado,mitades:j=>vistaMitades(j)+botonApagados,tarjetas:vistaTarjetas}[seccion];
 return encabezado(j,seccion==="esq"&&!!j.esq)+`<div class="seg sub" role="group" aria-label="Qué ver del partido">${SECCIONES.map(([k,t])=>`<button data-so="sec" data-k="${k}" aria-pressed="${k===seccion}">${t}</button>`).join("")}</div>`+cuerpo(j);
}
// La línea pareja (la que suele poner la casa): la más cercana a 50/50
function lineaDe(j,que,quien){
 const b=borrador[j.id+"|lec|"+que+quien];
 return b!==undefined?b:lineaPareja(j,que,quien);
}
function lineaPareja(j,que,quien){
 const tipo=quien==="total"?"total":"equipo",ops=LINEAS[que][tipo];
 const pub=que==="goles"&&quien==="total"&&j.linea?j.linea.total:null;
 if(ops.includes(pub))return pub;
 const d=(que==="goles"?j.dg:j.de)[quien],lejos=l=>Math.abs(deLinea(d,l,"mas").p-.5);
 return ops.reduce((a,l)=>lejos(l)<lejos(a)?l:a);
}
// bajas que reporta la fuente: es un aviso, no mueve los porcentajes
function avisoBajas(j){
 const l=["local","visita"].map(x=>[j[x],((j.jugadores||{})[x]||{}).fuera||[]]).filter(([,f])=>f.length);
 return l.length?`<p class="nota">${l.map(([e,f])=>`<b>No juegan en ${esc(e)}:</b> ${f.slice(0,5).map(esc).join(", ")}${f.length>5?` y ${f.length-5} más`:""}.`).join("<br>")} Los porcentajes no lo toman en cuenta.</p>`:"";
}
function panelLectura(j,que){
 if(empezo(j)||(que==="esq"&&!j.esq))return"";
 const aviso=que==="esq"&&!!datos.ligas[j.liga].aviso,cosa=COSA[que];
 const bloques=["total","local","visita"].map(quien=>{
  const l=lineaDe(j,que,quien),m=mercado(j,que,quien,l),propia=(que==="goles"?j.dg:j.de)[quien];
  const r=lectura(corregir(deLinea(propia,l,"mas").p,m.ajuste));
  const esperado=quien==="total"?j[que][0]+j[que][1]:j[que][quien==="local"?0:1];
  const favor=[],contra=[],ult=lado=>(j.ult&&j.ult[lado][que])||[];
  // un dato apoya el "más" si pasó la línea 6 de 10 o más, y el "menos" si pasó 4 o menos
  const dato=(texto,[si,n])=>{if(!n)return;const hacia=si/n>=.6?"mas":si/n<=.4?"menos":null;if(!hacia)return;
   (hacia===r.lado?favor:contra).push(`${esc(texto)} más de ${l} en ${si} de ${n}`)};
  if(quien==="total")["local","visita"].forEach(x=>dato("Partidos de "+j[x]+":",pasaron(ult(x),l,"total")));
  else{dato(j[quien]+(que==="esq"?" sacó":" anotó"),pasaron(ult(quien),l,"propio"));
   const rival=quien==="local"?"visita":"local";dato(j[rival]+" permitió",pasaron(ult(rival),l,"rival"))}
  const botones=LINEAS[que][quien==="total"?"total":"equipo"].map(x=>`<button data-so="lec" data-k="${que}${quien}" data-l="${x}" aria-pressed="${x===l}">${x}</button>`).join("");
  return `<div class="lec"><div class="lec-cab"><span>${esc(nombre(j,quien))}<small>Espera ${n1(esperado)} ${cosa}</small></span><span class="lec-lado"><b class="l-${r.lado}">${r.texto}</b><small>${r.fuerza}</small></span></div><div class="seg chico">${botones}</div><p class="rango">Vale si paga ${r.desde.toFixed(2)} o más${m.activo?"":" · línea sin comprobar en esta liga"}${favor.length?`<br><b>A favor:</b> ${favor.join(" · ")}`:""}${contra.length?`<br><b>En contra:</b> ${contra.join(" · ")}`:""}</p></div>`;
 }).join("");
 return `<div class="panel"><h3>¿Más o menos? ${cosa[0].toUpperCase()+cosa.slice(1)}</h3><p class="rango">Sale marcada la línea más pareja. Si tu casa pone otra, tócala.</p>${aviso?'<p class="nota">En esta liga Duela se está equivocando de nivel: tómalo con reserva.</p>':""}${bloques}<p class="rango">Volado: casi 50/50. El porcentaje sale del modelo; lo reciente se muestra para que lo veas y no lo cambia.</p></div>`;
}
// Las inclinaciones más fuertes del siguiente día con partidos, de todas las ligas, en la línea más pareja
function mejorDelDia(){
 const dia=t=>fecha(t,{year:"numeric",month:"2-digit",day:"2-digit"}),libres=datos.partidos.filter(j=>!empezo(j)).sort((a,b)=>new Date(a.inicio)-new Date(b.inicio));
 if(!libres.length)return '<div class="panel"><h3>Lo mejor del día</h3><p class="rango">No quedan partidos por empezar.</p></div>';
 const hoy=dia(libres[0].inicio),salida={goles:[],esq:[]};
 libres.filter(j=>dia(j.inicio)===hoy&&!j.nuevos.length).forEach(j=>["goles","esq"].forEach(que=>{
  if(que==="esq"&&(!j.esq||datos.ligas[j.liga].aviso))return;
  const mejor=["total","local","visita"].map(quien=>{
   const l=lineaPareja(j,que,quien),m=mercado(j,que,quien,l);
   return m.activo?Object.assign(lectura(corregir(deLinea(m.dist,l,"mas").p,m.ajuste)),{j,que,quien,l}):null;
  }).filter(x=>x&&x.q>=.55).sort((a,b)=>b.q-a.q)[0];
  if(mejor)salida[que].push(mejor);
 }));
 const bloque=(que,titulo)=>{
  const lista=salida[que].sort((a,b)=>b.q-a.q).slice(0,6);
  return `<div class="panel"><h3>${titulo}</h3>${lista.length?lista.map(x=>`<button class="mejor" data-so="ver" data-k="${esc(x.j.id)}" data-v="${que}"><span><b>${esc(x.quien==="total"?"Total":x.j[x.quien])} ${x.lado==="mas"?"más":"menos"} de ${x.l} ${COSA[que]}</b><small>${esc(x.j.local)} vs ${esc(x.j.visita)} · ${esc(fecha(x.j.inicio,{hour:"2-digit",minute:"2-digit",hour12:false}))} · vale si paga ${x.desde.toFixed(2)}</small></span><b>${pc(x.q)}</b></button>`).join(""):'<p class="rango">Nada con ventaja clara: todo está casi 50/50.</p>'}</div>`;
 };
 return `<h3>Lo mejor del ${esc(fecha(libres[0].inicio,{weekday:"long",day:"numeric",month:"long"}))}</h3>`+bloque("goles","Goles")+bloque("esq","Córners")+'<p class="rango">La línea es la más pareja según Duela; la de tu casa puede ser otra. Toca un pick para ver el partido.</p>';
}
function vistaEsquinas(j){
 if(!j.esq)return '<div class="panel">Sin datos de córners para esta liga.</div>';
 const a=datos.ligas[j.liga].aviso;
 return (a?`<p class="nota">${esc(a)}</p>`:"")+panelLectura(j,"esq")+candidatos(j,"esq")+captura(j,"esq")+plegada("esq",tabla(j,"esq"));
}
function nombreCalificado(k){
 const p=/^(1t|2t|tj|esq) (.*)$/.exec(k),x=p?p[2]:k,antes={"1t":"1ª mitad","2t":"2ª mitad",tj:"Tarjetas",esq:"Córners"};
 const t=x==="tres"?"Ganador (opción más probable)":x==="ambos"?"Ambos anotan":"Más de "+x.split(" ")[1]+(x.startsWith("equipo")?" (un equipo)":" (total)");
 return (p?antes[p[1]]:"Goles")+" · "+t;
}
function calificados(){
 const v=datos.ventaja,titulo='<div class="panel"><h3>Cómo le ha ido de verdad</h3>';
 if(!v)return titulo+"<p>No se pudo calificar.</p></div>";
 if(!v.partidos)return titulo+`<p>Todavía no hay partidos calificados. Pronósticos guardados antes del partido: ${v.fotografiados}. Se califican cuando Actualizar.cmd trae el resultado.</p></div>`;
 const tabla=(cab,filas)=>`<div class="scroll"><table class="tramos ap"><tr>${cab.map(c=>`<th>${c}</th>`).join("")}</tr>${filas.map(f=>`<tr>${f.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</table></div>`;
 const g=v.ligas[liga]||{},de=(q,t)=>{const x=g[q];if(!x)return"";
  return `<p><b>${t} en ${esc(datos.ligas[liga].nombre)}</b> (${x.n} partidos): Duela esperaba ${n1(x.esperado)} por partido y hubo ${n1(x.real)}.</p>`+(x.altos?`<p class="rango">Cuando esperaba más (${n1(x.altos[0])}) hubo ${n1(x.altos[1])}; cuando esperaba menos (${n1(x.bajos[0])}) hubo ${n1(x.bajos[1])}.</p>`:'<p class="rango">Aún son pocos para saber si distingue unos partidos de otros.</p>')};
 let s=titulo+`<p class="rango">${v.partidos} partidos calificados de ${v.fotografiados} pronósticos guardados.</p>${de("goles","Goles")}${de("esquinas","Córners")}</div>`;
 const ap=Object.entries(v.apuestas),validas=ap.filter(([,x])=>x.estado==="validada").map(([k])=>k),signo=x=>x==null?"—":(x>0?"+":"")+x;
 s+=`<div class="panel"><h3>¿Hay ventaja?</h3><p><b>${validas.length?"Validada solo en: "+validas.map(esc).join(", "):"No hay ninguna ventaja comprobada."}</b></p>`;
 s+=ap.length?tabla(["Apuesta simulada","Casos","Retorno %","Hacia Duela","Estado"],ap.map(([k,x])=>[esc(k),x.n,signo(x.retorno),signo(x.cierre),x.estado])):'<p class="rango">Ninguna apuesta simulada todavía.</p>';
 s+=`<p class="rango">1 unidad donde Duela decía que la línea publicada pagaba de más, en todas las ligas. Se valida con ${v.minimo} casos y ganancia demostrada. De córners y tarjetas no hay líneas guardadas: ahí no se puede medir.</p></div>`;
 const n=Object.keys(v.correcciones).length;
 return s+`<div class="panel"><h3>Todas las ligas: dijo y pasó</h3><details><summary>Ver por mercado</summary>${tabla(["Mercado","Casos","Dijo","Pasó"],Object.entries(v.mercados).map(([k,x])=>[esc(nombreCalificado(k)),x.n,n1(x.dicho)+"%",n1(x.paso)+"%"]))}</details><p class="rango">${n?n+" mercados con corrección aprendida.":`Sin correcciones aprendidas: hacen falta ${v.casos_min} casos en ${v.fechas_min} fechas y que la corrección demuestre mejorar.`}</p></div>`;
}
function aciertosCandidatos(){
 const c=datos.ventaja&&datos.ventaja.candidatos,titulo='<div class="panel"><h3>¿Aciertan los candidatos?</h3>';
 if(!c)return"";
 const de=k=>k==="esquinas"?"Córners":k==="goles"?"Goles":k==="anotador"?"Anotadores":"Jugador · "+ESTAD[k.split(" ")[1]];
 const filas=Object.entries(c.grupos).map(([k,x])=>[esc(de(k))+(x.n<200?"<small>pocos casos</small>":""),x.n,n1(x.dicho)+"%",n1(x.paso)+"%"]);
 return titulo+(filas.length?filasCand(["Grupo","Casos","Dijo","Pasó"],filas):"<p>Todavía no hay candidatos calificados.</p>")
  +`<p class="rango">Todas las ligas. Partidos calificados: ${c.partidos} de ${c.fotografiados} con candidatos guardados. Quien no jugó no cuenta (${c.anulados}).${c.sin_jugadores?` Faltan datos de jugadores en ${c.sin_jugadores} partidos.`:""} Acertar mucho no es ganar dinero: no se sabe cuánto pagaban.</p></div>`;
}
function resumenSoccer(){
 const v=datos.ventaja,c=v&&v.candidatos,g=c?Object.values(c.grupos):[],n=g.reduce((s,x)=>s+x.n,0);
 const media=k=>n?g.reduce((s,x)=>s+x.n*x[k],0)/n:0;
 return cajaResumen(semAcierto("Candidatos: ¿acierta lo que dice?",n,media("paso"),media("dicho"))+semLinea(v&&v.apuestas?Object.values(v.apuestas).map(x=>x.estado):[]));
}
function vistaRendimiento(){
 const g=datos.ligas[liga],bloque=(titulo,activos,ex,claves=activos)=>{
  const filas=Object.entries(ex&&ex[liga]||{}).map(([k,[dijo,paso]])=>`<tr class="${claves.includes(k)?"":"apagado"}"><td>${esc(NOMBRES[k]||k)}</td><td>${n1(dijo)}%</td><td>${n1(paso)}%</td><td>${claves.includes(k)?"activo":"apagado"}</td></tr>`).join("");
  return `<div class="panel"><h3>${titulo}: ${activos.length} activos</h3>${filas?`<div class="scroll"><table class="tramos"><tr><th>Mercado</th><th>Dijo</th><th>Pasó</th><th></th></tr>${filas}</table></div>`:`<p>${activos.length?esc(activos.map(k=>NOMBRES[k.replace(/^(1t|2t|tj) /,"")]||k).join(", ")):"Ninguno."}</p>`}</div>`};
 const n=g.nivel,otros=()=>{
  const ex=(datos.examen_mk||{})[liga]||{};
  return [["Resultado",k=>!/^(1t|2t|tj) /.test(k)],["1ª mitad",k=>k.startsWith("1t ")],["2ª mitad",k=>k.startsWith("2t ")],["Tarjetas",k=>k.startsWith("tj ")]].map(([t,es])=>bloque(t,g.mk.filter(es),{[liga]:Object.fromEntries(Object.entries(ex).filter(([k])=>es(k)).map(([k,v])=>[k.replace(/^(1t|2t|tj) /,""),v]))},g.mk.filter(es).map(k=>k.replace(/^(1t|2t|tj) /,"")))).join("");
 };
 return parlayRend(datos.parlays_historial)+resumenSoccer()+detalles("so-tecnico",botonApagados+aciertosCandidatos()+calificados()+(n?`<div class="panel"><h3>Córners recientes en ${esc(g.nombre)}</h3><p>Últimos ${n.n} partidos (hasta ${esc(n.hasta)}): pasaron <b>${n1(n.real)}</b> por partido; Duela esperaba <b>${n1(n.modelo)}</b>.</p></div>`:"")
 +bloque("Goles",g.goles,datos.examen_goles)+bloque("Córners",g.esq,datos.examen_esq)+otros()
 +'<p class="rango">Examen con partidos de 2023 a 2026 que no se usaron para ajustar. «Equipo»: el mercado de un solo equipo. No se ha comprobado ventaja contra las casas.</p>');
}
const ICONOS={mejor:'<path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8 6.6 19.7l1.1-6.1L3.2 9.4l6.1-.8z"/>',jugadores:'<circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/>',partido:'<circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 5h-5L8 10z"/>',rendimiento:'<path d="M5 20v-6M12 20V5M19 20v-10"/>'};
const CREDITO='<p class="rango">Datos: open-matchday (uso no comercial), Club-Football-Match-Data de xgabora, openfootball y ESPN.</p>';
function pintar(){
 if(!datos){raiz.innerHTML=`<h1>Fútbol</h1><div class="panel">${falla||"Cargando…"}</div>`;return}
 const h=horas(datos.generado),de=k=>datos.partidos.filter(j=>j.liga===k),claves=Object.keys(datos.ligas).sort((a,b)=>!de(a).length-!de(b).length);
 if(!liga)liga=(datos.partidos.find(j=>!empezo(j))||{}).liga||claves[0];
 let s=`<h1>Fútbol</h1><p class="estado"><b class="${h>24?"mal":h>2?"aviso":"ok"}">● ${h>24?"Datos muy viejos":h>2?"Datos vencidos":"Datos al día"}</b> · actualizado ${hace(h)}</p><p class="nota">Práctica: no hay ninguna ventaja demostrada en soccer.</p>`;
 s+=datos.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 const global=vista==="mejor";
 if(!global)s+=`<div class="ligas">${claves.map(k=>`<button data-so="liga" data-k="${k}" aria-pressed="${k===liga}">${esc(datos.ligas[k].nombre)} · ${de(k).length}</button>`).join("")}</div>`;
 const nav=`<nav aria-label="Secciones de soccer">${[["mejor","Lo mejor"],["partido","Partido"],["jugadores","Jugadores"],["rendimiento","Rendimiento"]].map(([v,t])=>`<button data-so="vista" data-k="${v}" aria-current="${v===vista?"page":"false"}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[v]}</svg>${t}</button>`).join("")}</nav>`;
 const lista=de(liga);let j=lista.find(x=>x.id===elegido);
 if(!j){j=lista.find(x=>!empezo(x))||lista[0];elegido=j?j.id:null}
 if(j&&!global)s+=`<div class="tira">${lista.map(x=>`<button data-so="partido" class="${falta(x.inicio)==="ya empezó"?"ya":""}" data-k="${esc(x.id)}" aria-pressed="${x.id===elegido}"><span>${esc(x.local)}</span><span>${esc(x.visita)}</span><small>${esc(fecha(x.inicio,{weekday:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false}))}</small>${chipHora(x.inicio)}</button>`).join("")}</div>`;
 const antes=raiz.querySelector(".tira"),corrido=antes?antes.scrollLeft:0,ligas=raiz.querySelector(".ligas"),lx=ligas?ligas.scrollLeft:0;
 const abiertos=[...raiz.querySelectorAll("details[open]")].map(x=>x.id);
 raiz.innerHTML=s+nav+(global?parlayHoy(datos.parlay,null,c=>datos.partidos.some(x=>x.id===c.pid)?`data-so="ver" data-k="${esc(c.pid)}" data-v="${esc(c.que)}"`:"")+mejorDelDia():vista==="rendimiento"?vistaRendimiento():!j?'<div class="panel">No hay partidos de esta liga en los próximos 7 días.</div>':vista==="jugadores"?vistaJugadores(j):vistaPartido(j))+CREDITO;
 if(!global)raiz.querySelector(".ligas").scrollLeft=lx;
 abiertos.forEach(id=>{const x=id&&document.getElementById(id);if(x)x.open=true});
 const tira=raiz.querySelector(".tira"),activo=tira&&tira.querySelector("[aria-pressed=true]");
 if(activo){tira.scrollLeft=corrido;const a=activo.getBoundingClientRect(),t=tira.getBoundingClientRect();if(a.width&&(a.left<t.left||a.right>t.right))tira.scrollLeft+=a.left-t.left-(t.width-a.width)/2}
}
const actual=()=>datos&&datos.partidos.find(j=>j.id===elegido);
raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-so]");if(!b||!datos)return;
 const que=b.dataset.so;
 if(que==="volver"){const j=actual();if(j){marcar(j,b.dataset.k,false);const y=scrollY;pintar();scrollTo(0,y)}return}
 if(que==="lec"){const j=actual();if(j){borrador[j.id+"|lec|"+b.dataset.k]=Number(b.dataset.l);const y=scrollY;pintar();scrollTo(0,y)}return}
 if(que==="ver"){const j=datos.partidos.find(x=>x.id===b.dataset.k);if(j){liga=j.liga;elegido=j.id;vista="partido";seccion=b.dataset.v;pintar();scrollTo(0,0)}return}
 if(que==="sec"){seccion=b.dataset.k;const y=scrollY;pintar();scrollTo(0,y);return}
 if(que==="vista")vista=b.dataset.k;else if(que==="liga"){liga=b.dataset.k;elegido=null}else if(que==="partido")elegido=b.dataset.k;else return;
 pintar();
});
raiz.addEventListener("input",ev=>{
 const k=ev.target.dataset.so,que=ev.target.dataset.q,j=actual();if(!k||!que||!j)return;
 if(k==="fuera"){if(ev.target.value){marcar(j,ev.target.value,true);ev.target.blur();const y=scrollY;pintar();scrollTo(0,y)}return}
 const id=j.id+"|"+que;borrador[id]=Object.assign({},borrador[id],{[k]:ev.target.value});
 if(k==="quien"||k==="apuesta"||k==="jugador"||k==="stat"){if(que!=="jug")delete borrador[id].linea;const y=scrollY;pintar();scrollTo(0,y)}
 else document.getElementById("so-res-"+que).innerHTML=que==="jug"?resultadoJug(j):COSA[que]?resultado(j,que):resultadoAp(j,que);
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
