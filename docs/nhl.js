/* Pestaña NHL. Lee nhl.json (lo escribe sports/nhl/pagina.py). No recalcula el modelo y no toca NBA ni NFL. */
(function(){
"use strict";

// ---- cuentas (hay pruebas que las revisan) ----
// Lo que la línea publicada dice de un mercado, sin su margen. Solo si la línea es la misma.
function deLaLinea(linea,mercado){
 if(!linea)return null;
 const par=p=>p==null?null:[p,1-p];
 if(mercado==="moneyline")return par(linea.prob.ml);
 if(mercado==="puck_local_-1.5")return linea.puck===-1.5?par(linea.prob.puck):null;
 if(mercado==="puck_visita_-1.5")return linea.puck===1.5&&linea.prob.puck!=null?par(1-linea.prob.puck):null;
 const t=/^total_([\d.]+)$/.exec(mercado);
 return t&&linea.total===+t[1]?par(linea.prob.total):null;
}
function probabilidad(datos,combo,mercado){
 const i=datos.activos.indexOf(mercado),x=i<0?datos.liga[mercado]:combo.p[i];
 return{p:Array.isArray(x)?x:[x,1-x],activo:i>=0};
}
// p = Duela, momio decimal, linea = probabilidad según la línea (o null)
function veredicto(p,momio,linea,activo,vigilado,ajustes){
 if(!activo)return["aviso","APAGADO: en este mercado Duela no le gana al promedio de la liga. Sin veredicto."];
 if(Math.abs(p-1/momio)>ajustes.dif_error)return["mal","Posible error: difiere demasiado del momio. Revisa el momio, el portero y las bajas."];
 const retorno=p*momio-1;
 if(retorno<=0)return["mal","NO conviene: paga menos de lo justo."];
 if(retorno<ajustes.margen_momio)return["aviso","NO conviene: paga apenas lo justo."];
 if(linea!=null&&linea*momio-1<=0)return["aviso","DUDOSO: Duela dice que paga bien y la línea no."];
 if(vigilado)return["aviso","DUDOSO: este mercado está fallando en partidos nuevos."];
 return["ok","Paga más de lo justo según Duela. Ventaja NO comprobada: tómalo como práctica."];
}
// escalera = [prob. de más de 0, de más de 1, ...]; sirve para líneas enteras y con medio
function deJugador(escalera,linea,lado){
 const s=k=>k<0?1:escalera[k]??0,k=Math.floor(linea),mas=s(k),empate=linea===k?Math.max(0,s(k-1)-mas):0;
 return{p:lado==="mas"?mas:Math.max(0,1-mas-empate),empate,mas};
}
// calibradas = bandas confiables de ese mercado (la banda es la del lado más probable)
function juicioJugador(x,momio,calibradas,ajustes){
 if(!calibradas)return["aviso","SIN CALIBRAR: esta línea no se ha probado. Sin veredicto."];
 const q=Math.max(x.mas,1-x.mas),b=String(Math.floor(Math.min(q,.999)*10)*10);
 if(!calibradas.includes(b))return["aviso","SIN CALIBRAR en este rango de probabilidad. Sin veredicto."];
 return veredicto(x.p/(1-x.empate),momio,null,true,false,ajustes);
}
if(typeof module!=="undefined"){module.exports={deLaLinea,probabilidad,veredicto,deJugador,juicioJugador};return}

// ---- página ----
const EQ={ANA:["Ducks","#b85a12"],BOS:["Bruins","#8a6d00"],BUF:["Sabres","#003087"],CAR:["Hurricanes","#ce1126"],CBJ:["Blue Jackets","#002654"],CGY:["Flames","#c8102e"],CHI:["Blackhawks","#cf0a2c"],COL:["Avalanche","#6f263d"],DAL:["Stars","#006847"],DET:["Red Wings","#ce1126"],EDM:["Oilers","#cf4520"],FLA:["Panthers","#c8102e"],LAK:["Kings","#444c55"],MIN:["Wild","#154734"],MTL:["Canadiens","#af1e2d"],NJD:["Devils","#ce1126"],NSH:["Predators","#a57a00"],NYI:["Islanders","#00539b"],NYR:["Rangers","#0038a8"],OTT:["Senators","#c52032"],PHI:["Flyers","#d24303"],PIT:["Penguins","#8c6d1f"],SEA:["Kraken","#355464"],SJS:["Sharks","#006d75"],STL:["Blues","#002f87"],TBL:["Lightning","#002868"],TOR:["Maple Leafs","#00205b"],UTA:["Mammoth","#3c7fb1"],VAN:["Canucks","#00205b"],VGK:["Golden Knights","#85714d"],WPG:["Jets","#041e42"],WSH:["Capitals","#c8102e"]};
const raiz=document.getElementById("nhl"),main=document.querySelector("main");
const inicio=location.hash; // nfl.js borra el # al cargar; se guarda antes
const eq=e=>EQ[e]||[e,"#587570"];
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const badge=(e,c)=>`<span class="eq ${c||""}" style="--eq:${eq(e)[1]}">${esc(e)}</span>`;
const n1=x=>(+x).toFixed(1),n2=x=>x==null?"—":(+x).toFixed(2);
const pc=x=>Math.round(100*x)+"%";
const justo=p=>p>0?(1/p).toFixed(2):"—";
const fecha=(t,o)=>new Intl.DateTimeFormat("es-MX",Object.assign({timeZone:"America/Mexico_City"},o)).format(new Date(t));
const hace=h=>h<1?"hace menos de 1 h":h<48?"hace "+Math.round(h)+" h":"hace "+Math.round(h/24)+" días";
const horas=t=>(Date.now()-new Date(t))/36e5;
const empezo=j=>Date.now()>=new Date(j.inicio);
const diaDe=j=>fecha(j.inicio,{weekday:"short",day:"numeric",month:"short"});
const momioDe=t=>{const m=Number(String(t??"").trim().replace(",","."));return m>1&&isFinite(m)?m:null};

let datos=null,falla="",dia=null,elegido=null,vista="partido",periodo=1;
const borrador={};

const leer=k=>{try{const x=JSON.parse(localStorage.getItem(k));return x&&typeof x==="object"?x:{}}catch(e){return{}}};
function escribir(k,id,valor){
 const t=leer(k);if(valor==null)delete t[id];else t[id]=valor;
 Object.keys(t).sort().slice(0,Math.max(0,Object.keys(t).length-60)).forEach(x=>delete t[x]);
 try{localStorage.setItem(k,JSON.stringify(t));return true}catch(e){return false}
}

// ---- porteros ----
function indice(j,lado){
 const p=j.porteros[lado],mio=(leer("duela_nhl_porteros")[j.id]||{})[lado];
 if(mio===undefined)return p.elegido;
 const i=p.opciones.findIndex(o=>String(o.id)===mio);return i<0?p.elegido:i;
}
const combo=j=>j.combos[indice(j,"local")][indice(j,"visita")];
function notaPortero(j,lado){
 const p=j.porteros[lado],a=p.anunciado,i=indice(j,lado),o=p.opciones[i];
 let t=!a?"Sin portero anunciado":`${a.confirmado?"Confirmado":"Probable, sin confirmar"}: ${a.nombre}`;
 if(o.id==null)t+=". Duela supone al habitual";
 const det=o.id==null?"":`<br>${o.atajadas==null?"sin tiros esta temporada":(100*o.atajadas).toFixed(1)+"% atajadas"} · ${o.aperturas} aperturas`;
 return esc(t)+det+(o.baja?'<br><b class="nfl-v mal">Aparece en la lista de lesionados</b>':"");
}
function selectores(j){
 const uno=lado=>`<label>Portero ${esc(j[lado])}<select data-nh="portero" data-lado="${lado}">${j.porteros[lado].opciones.map((o,i)=>`<option value="${i}"${i===indice(j,lado)?" selected":""}>${esc(o.nombre)}</option>`).join("")}</select><span class="rango">${notaPortero(j,lado)}</span></label>`;
 return `<div class="panel"><h3>Porteros</h3><div class="arriba dos">${uno("visita")}${uno("local")}</div><p class="rango">Puedes cambiarlos a mano; se recuerda en este navegador. En este modelo el portero pesa muy poco (centésimas de gol) y no mueve el ganador, que sale de un Elo de equipos.</p></div>`;
}

// ---- mercados ----
function mercados(j,n){ // n = 0 partido completo; 1, 2, 3 = periodo
 const l=j.local,v=j.visita,pre=n?"p"+n+"_":"";
 const dos=(k,titulo,a,b)=>({k:pre+k,titulo,op:[a,b]});
 const lista=n?[]:[dos("moneyline","Ganador (con prórroga y penales)",l,v)];
 lista.push({k:pre+"tres_vias",titulo:n?"Ganador del periodo (3 vías)":"Tiempo regular (3 vías)",op:[l,"Empate",v]});
 lista.push(dos("puck_local_-1.5","Puck line: "+l+" -1.5",l+" -1.5",v+" +1.5"));
 lista.push(dos("puck_visita_-1.5","Puck line: "+v+" -1.5",v+" -1.5",l+" +1.5"));
 for(const x of n?["0.5","1.5","2.5"]:["5.5","6.5"])lista.push(dos("total_"+x,"Total de goles "+x,"Más de "+x,"Menos de "+x));
 for(const[lado,e]of[["visita",v],["local",l]])for(const x of n?["0.5","1.5"]:["2.5","3.5"])
  lista.push(dos(lado+"_"+x,"Goles de "+e+" "+x,e+" más de "+x,e+" menos de "+x));
 return lista;
}
const sello=(k,activo)=>!activo?'<em class="ficha">apagado</em>':datos.vigilar.includes(k)?'<em class="ficha duda">vigilar</em>':"";
const GRUPOS=[["Ganador",k=>/moneyline|tres_vias/.test(k)],["Puck line",k=>k.includes("puck_")],["Goles",k=>/(total|local|visita)_[\d.]+$/.test(k)&&!k.includes("puck_")]];
function tablaMercados(j,n){
 return GRUPOS.map(([titulo,es])=>{
  const suyos=mercados(j,n).filter(m=>es(m.k.replace(/^p\d_/,""))),hay=suyos.some(m=>datos.activos.includes(m.k));
  return `<h4>${titulo}</h4>`+(hay?"":'<p class="rango todo-ap">Aquí todo está apagado: Duela no tiene nada que aportar.</p>')+`<div class="${hay?"":"nada"}">${unaTabla(j,suyos)}</div>`;
 }).join("")+'<p class="rango">«Apagado»: Duela no le ganó al promedio de la liga o no salió calibrado.</p>';
}
function loMasClaro(j){
 const c=combo(j),lista=mercados(j,0).filter(m=>datos.activos.includes(m.k)&&!datos.vigilar.includes(m.k)).map(m=>{
  const p=probabilidad(datos,c,m.k).p,i=p.indexOf(Math.max(...p));return{t:(m.k==="moneyline"?"Gana ":m.k==="tres_vias"?"60 min: ":"")+m.op[i],p:p[i]};
 }).sort((a,b)=>b.p-a.p).slice(0,3),partido=`${j.visita} @ ${j.local}`;
 return `<div class="panel"><h3>Lo más claro según Duela</h3>${lista.length?`<div class="rg">${lista.map(x=>`<article class="rc"><div class="op"><div class="op-t">${esc(x.t)}</div><div class="op-p">${pc(x.p)}</div><div class="riel"><i style="width:${pc(x.p)};background:var(--ok)"></i></div><small>Momio justo ${justo(x.p)}</small></div></article>`).join("")}</div>`:"<p>En este partido no hay mercados activos.</p>"}<p class="rango">No es recomendación: que algo sea probable no dice que lo paguen bien.</p></div>`;
}
// Parlay del día: goles por equipo, uno por partido. Solo mercados activos y sin "vigilar". El total del partido
// está apagado (no le ganó al promedio de la liga). Momio estimado, sin techo; con piso para que la línea exista.
const PARLAY={piso:1.25,pmin:.58,max:4};
const momioAprox=p=>.94/p;
function parlayDelDia(lista){
 const piernas=lista.filter(j=>!empezo(j)).map(j=>{
  const c=combo(j),ops=[];
  for(const[lado,e]of[["visita",j.visita],["local",j.local]])for(const x of["2.5","3.5"]){
   const k=lado+"_"+x;if(!datos.activos.includes(k)||datos.vigilar.includes(k))continue;
   probabilidad(datos,c,k).p.forEach((p,i)=>{if(p>=PARLAY.pmin&&momioAprox(p)>=PARLAY.piso)ops.push({p,texto:`${e} ${i?"menos":"más"} de ${x} goles`,partido:`${j.visita} @ ${j.local}`})});
  }
  return ops.sort((a,b)=>b.p-a.p)[0];
 }).filter(Boolean).sort((a,b)=>b.p-a.p).slice(0,PARLAY.max);
 if(!lista.some(j=>!empezo(j)))return "";
 if(piernas.length<2)return '<div class="panel"><h3>Parlay de goles</h3><p class="rango">Hoy no salen al menos 2 picks que valgan la pena.</p></div>';
 const p=piernas.reduce((s,x)=>s*x.p,1),m=piernas.reduce((s,x)=>s*momioAprox(x.p),1);
 return `<div class="boleto"><h3>Parlay de goles por equipo</h3>${piernas.map(x=>`<div class="pata"><div><b>${esc(x.texto)}</b><small>${esc(x.partido)} · momio aprox. ${momioAprox(x.p).toFixed(2)}</small></div><b>${pc(x.p)}</b></div>`).join("")}<div class="totales"><div><b>${pc(p)}</b><small>pegan las ${piernas.length}</small></div><div><b>${m.toFixed(2)}</b><small>momio aprox.</small></div></div><p class="rango">Incluye prórroga. Uno por partido. Momios estimados: confirma la línea en tu casa.</p></div>`;
}
function unaTabla(j,lista){
 const c=combo(j);
 const bloques=lista.map(m=>{
  const x=probabilidad(datos,c,m.k),linea=deLaLinea(j.linea,m.k);
  return `<tr class="${x.activo?"":"apagado"}"><th colspan="4">${esc(m.titulo)} ${sello(m.k,x.activo)}</th></tr>`+m.op.map((t,i)=>
   `<tr class="${x.activo?"":"apagado"}"><td>${esc(t)}</td><td>${pc(x.p[i])}</td><td>${x.activo?justo(x.p[i]):"—"}</td><td>${linea?pc(linea[i]):"—"}</td></tr>`).join("");
 }).join("");
 return `<div class="scroll"><table class="tramos"><tr><th>Apuesta</th><th>Duela</th><th>Momio justo</th><th>Línea</th></tr>${bloques}</table></div>`;
}

// ---- revisar un momio propio ----
function eleccion(j,n){
 const lista=mercados(j,n),b=borrador[j.id+"|"+n]||{};
 const ops=lista.flatMap(m=>m.op.map((t,i)=>({v:m.k+"|"+i,t:(m.k.includes("tres_vias")?(i===1?"Empate":"Gana "+t+" en "+(n?"el periodo":"60 min")):m.k==="moneyline"?"Gana "+t:t),k:m.k,i})));
 const x=ops.find(o=>o.v===b.apuesta)||ops[0];
 return{ops,x,momio:b.momio??""};
}
function juicio(j,k,i,momio){
 const x=probabilidad(datos,combo(j),k),linea=deLaLinea(j.linea,k);
 return{p:x.p[i],activo:x.activo,linea:linea&&linea[i],v:veredicto(x.p[i],momio,linea&&linea[i],x.activo,datos.vigilar.includes(k),datos.ajustes)};
}
function resultado(j,n){
 const c=eleccion(j,n),m=momioDe(c.momio);
 if(!m)return `<p class="rango">${c.momio?"El momio debe ser mayor que 1 (ejemplo 1.91).":"Escribe el momio (ejemplo 1.91)."}</p>`;
 const r=juicio(j,c.x.k,c.x.i,m),fila=(t,p)=>`<tr><td>${t}</td><td>${pc(p)}</td><td>${justo(p)}</td><td>${p*m>1?"+":""}${Math.round(100*(p*m-1))}%</td></tr>`;
 const tabla=r.activo||r.linea!=null?`<table class="tramos"><tr><th>Según</th><th>Ganas</th><th>Momio justo</th><th>Retorno</th></tr>${r.linea!=null?fila("la línea",r.linea):""}${r.activo?fila("Duela",r.p):""}</table>`:"";
 return tabla+`<p class="nfl-v ${r.v[0]}">${r.v[1]}</p><button data-nh="guardar">Guardar</button> <span class="rango" id="nhl-msg"></span>`;
}
function guardadas(j){
 const l=leer("duela_nhl")[j.id]||[];if(!l.length)return "";
 const todas=[0,1,2,3].flatMap(n=>mercados(j,n).map(m=>({m,n})));
 return `<h3 style="margin-top:14px">Guardadas de este partido</h3>`+l.map((a,i)=>{
  const hallado=todas.find(x=>x.m.k===a.k);if(!hallado)return "";
  const r=juicio(j,a.k,a.i,a.momio),nombre=(hallado.n?hallado.n+"º periodo · ":"")+hallado.m.titulo+": "+hallado.m.op[a.i];
  return `<div class="lin"><div class="cab"><b>${esc(nombre)}</b><span>momio ${a.momio.toFixed(2)}</span></div><p class="nfl-v ${r.v[0]}">${r.v[1]}</p><button data-nh="quitar" data-i="${i}">Quitar</button></div>`}).join("");
}
function captura(j,n){
 if(empezo(j))return '<div class="panel"><h3>Revisar un momio</h3><p>El partido ya empezó.</p></div>';
 const c=eleccion(j,n);
 return `<div class="panel"><h3>Revisar un momio</h3><p><label class="rango">Apuesta<select data-nh="apuesta">${c.ops.map(o=>`<option value="${o.v}"${o.v===c.x.v?" selected":""}>${esc(o.t)}</option>`).join("")}</select></label></p>
 <div class="arriba dos"><label>Momio<input data-nh="momio" type="text" inputmode="decimal" autocomplete="off" value="${esc(c.momio)}"></label></div><div id="nhl-res">${resultado(j,n)}</div><div id="nhl-guardadas">${guardadas(j)}</div><p class="rango">Se guarda solo en este navegador. No hay ventaja demostrada.</p></div>`;
}

// ---- vistas ----
function encabezado(j){
 const c=combo(j),ml=probabilidad(datos,c,"moneyline");
 const lado=(e,rol,g)=>`<div>${badge(e,"g")}<div class="nombre">${esc(eq(e)[0])}</div><span class="pts">${n1(g)}</span><div class="rango">${rol}${j.seguidos.includes(e)?" · jugó ayer":""}</div></div>`;
 let s=`<div class="panel hero" style="--ev:${eq(j.visita)[1]};--el:${eq(j.local)[1]}"><div class="meta"><span>${esc(fecha(j.inicio,{weekday:"short",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",hour12:false}))} CDMX</span><span>${empezo(j)?"Ya empezó":"Estimación"}</span></div><div class="marcador">${lado(j.visita,"Visita",c.goles[1])}<div class="centro">TOTAL<b>${n1(c.goles[0]+c.goles[1])}</b>goles esperados</div>${lado(j.local,"Local",c.goles[0])}</div>`;
 if(ml.activo){const h=Math.round(100*ml.p[0]);s+=`<div class="gana"><span style="width:${100-h}%">${100-h}%</span><span style="width:${h}%">${h}%</span></div><div class="sub"><span>${esc(j.visita)}</span><span>probabilidad de ganar</span><span>${esc(j.local)}</span></div>`}
 return s+"</div>";
}
function contraLinea(j){
 const c=combo(j),base=j.combos[0][0],l=j.linea;
 const g=x=>probabilidad(datos,x,"moneyline").p[0],tot=x=>x.goles[0]+x.goles[1];
 const dif=(a,b,por,dec,u)=>{const d=(a-b)*por;return Math.abs(d)<.5/10**dec?"nada":(d>0?"+":"")+d.toFixed(dec)+u};
 return `<div class="panel"><h3>Duela y la línea</h3><div class="scroll"><table class="tramos"><tr><th></th><th>Línea</th><th>Base</th><th>Final</th><th>Portero</th></tr>
 <tr><td>Gana ${esc(j.local)}</td><td>${l&&l.prob.ml!=null?pc(l.prob.ml):"—"}</td><td>${pc(g(base))}</td><td><b>${pc(g(c))}</b></td><td>${dif(g(c),g(base),100,1," pts")}</td></tr>
 <tr><td>Total</td><td>${l&&l.total!=null?l.total:"—"}</td><td>${n2(tot(base))}</td><td><b>${n2(tot(c))}</b></td><td>${dif(tot(c),tot(base),1,2,"")}</td></tr>
 <tr><td>Goles ${esc(j.local)}</td><td>—</td><td>${n2(base.goles[0])}</td><td><b>${n2(c.goles[0])}</b></td><td>${dif(c.goles[0],base.goles[0],1,2,"")}</td></tr>
 <tr><td>Goles ${esc(j.visita)}</td><td>—</td><td>${n2(base.goles[1])}</td><td><b>${n2(c.goles[1])}</b></td><td>${dif(c.goles[1],base.goles[1],1,2,"")}</td></tr></table></div>
 <p class="rango">«Base»: Duela con el portero habitual. «Final»: con los porteros elegidos. «Portero»: cuánto cambia por elegirlos. ${l?"Línea guardada "+hace(horas(l.visto))+".":"Todavía no hay línea guardada de este partido."} Las bajas de jugadores todavía no cambian el pronóstico.</p></div>`;
}
function bajas(j){
 const filas=Object.entries(j.bajas);
 return `<details id="nhl-bajas"><summary>Lesionados (${filas.reduce((s,[,x])=>s+x.length,0)})</summary><p class="rango">No cambian el pronóstico del partido. En Jugadores se quitan los que no juegan.</p>${filas.map(([e,x])=>`<p>${badge(e)}<br>${x.map(b=>`<span class="ficha ${/day/i.test(b[2])?"duda":"out"}">${esc(b[0])} · ${esc(b[2])}</span>`).join("")||"sin bajas reportadas"}</p>`).join("")||"<p>Sin datos de lesionados para este partido.</p>"}</details>`;
}
const avisos=j=>j.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
function vistaPartido(j){
 return encabezado(j)+avisos(j)+loMasClaro(j)+botonApagados+selectores(j)+contraLinea(j)+captura(j,0)+`<div class="panel"><h3>Mercados del partido</h3><p class="rango">Puck line, total y goles por equipo incluyen prórroga y penales.</p>${tablaMercados(j,0)}</div>`+bajas(j);
}
function vistaPeriodos(j){
 const c=combo(j),qs=c.periodos,tope=Math.max(...qs.flat()),n=periodo;
 const barra=x=>`<div style="height:${Math.round(100*x/tope)}%"><span>${n2(x)}</span></div>`;
 const tres=probabilidad(datos,c,"p"+n+"_tres_vias"),color=["var(--otro)","var(--suave)","var(--acento)"],nom=[j.local,"Empate",j.visita];
 const cajas=[2,1,0].map(i=>`<div style="border-top-color:${color[i]}"><small>${esc(nom[i])}</small><b>${pc(tres.p[i])}</b><small>${tres.activo?"justo "+justo(tres.p[i]):"promedio de liga"}</small></div>`).join("");
 return encabezado(j)+avisos(j)+`<div class="panel"><h3 style="margin-bottom:24px">Goles esperados por periodo</h3><div class="cols tresc">${qs.map((q,i)=>`<div class="col"><div class="barras">${barra(q[1])}${barra(q[0])}</div><b>${i+1}º</b></div>`).join("")}</div>
 <div class="leyenda" style="justify-content:center"><span><i style="background:var(--acento)"></i>${esc(j.visita)}</span><span><i style="background:var(--otro)"></i>${esc(j.local)}</span></div><p class="rango">Solo tiempo regular. Los porteros se eligen en la sección Partido.</p></div>
 <div class="filtro">${[1,2,3].map(x=>`<button data-nh="periodo" data-k="${x}" aria-pressed="${x===n}">${x}º periodo</button>`).join("")}</div>
 <div class="panel"><h3>Quién gana el ${n}º periodo</h3><div class="tres${tres.activo?"":" apagado"}">${cajas}</div>${tres.activo?"":'<p class="rango">Apagado: aquí Duela no le gana al promedio de la liga.</p>'}</div>`
 +captura(j,n)+`<div class="panel"><h3>Mercados del ${n}º periodo</h3>${botonApagados}${tablaMercados(j,n)}</div>`;
}
const STAT={tiros:"Tiros a puerta",goles:"Goles",asistencias:"Asistencias",puntos:"Puntos",bloqueos:"Tiros bloqueados",hits:"Hits",atajadas:"Atajadas"};
const quien=(d,id)=>d.porteros[id]||d.lista.find(x=>x.id===id);
const desde=p=>((1+datos.ajustes.margen_momio)/p).toFixed(2);
const cabeza=(x,extra)=>`${badge(x.e)} <b>${esc(x.n)}</b>${x.duda?' <em class="ficha duda">día a día</em>':""}${extra||""}`;
function tarjetas(d){
 if(!d.candidatos.length)return '<p class="rango">Ningún candidato cumple en este partido.</p>';
 return d.candidatos.map(c=>{const x=quien(d,c.id),mu=c.stat==="atajadas"?x.mu:x.mu[c.stat];
  return `<div class="lin"><div class="cab"><span>${cabeza(x)}</span><b>${pc(c.p)}</b></div><p>${c.lado==="mas"?"Más":"Menos"} de ${c.linea} · ${STAT[c.stat].toLowerCase()}</p><p class="rango">Proyección ${n2(mu)}${x.prom?` · últimos 10: ${n2(x.prom[c.stat])}`:""} · momio justo ${justo(c.p)} · <b>paga bien desde ${desde(c.p)}</b></p></div>`}).join("");
}
function anotadores(d){
 return `<div class="scroll"><table class="tramos"><tr><th>Jugador</th><th>Anota</th><th>Justo</th><th>Desde</th></tr>${d.anotadores.map(id=>{const x=quien(d,id),p=x.s.goles[0];return `<tr><td>${cabeza(x)}</td><td>${pc(p)}</td><td>${justo(p)}</td><td>${desde(p)}</td></tr>`}).join("")}</table></div>`;
}
function contraPromedio(d){
 if(!d.diferencias.length)return '<p class="rango">Nadie se aleja mucho de su promedio.</p>';
 return d.diferencias.map(c=>{const x=quien(d,c.id),sube=x.mu[c.stat]>x.prom[c.stat];
  return `<div class="lin"><div class="cab"><span>${cabeza(x)}</span><b>${sube?"▲":"▼"}</b></div><p>${STAT[c.stat]}: Duela ${n2(x.mu[c.stat])} · últimos 10: ${n2(x.prom[c.stat])}</p><p class="rango">Minutos esperados ${n1(x.min)} (últimos 10: ${n1(x.min10)})</p></div>`}).join("");
}
function miLinea(j,d){
 const b=borrador[j.id+"|jug"]||{};
 const todos=[...d.lista.map(x=>[x.id,x]),...Object.entries(d.porteros)].sort((a,c)=>(a[1].e+a[1].n).localeCompare(c[1].e+c[1].n));
 if(!todos.length)return null;
 const[id,x]=todos.find(a=>a[0]===b.jugador)||todos[0],stats=Object.keys(x.s);
 const stat=stats.includes(b.stat)?b.stat:stats[0],lado=b.lado==="menos"?"menos":"mas";
 return{id,x,stat,lado,todos,stats,linea:b.linea??"",momio:b.momio??""};
}
function resLinea(j){
 const c=miLinea(j,j.jugadores),t=String(c.linea).trim().replace(",","."),l=Number(t);
 if(!t||!(l>=0)||(2*l)%1)return '<p class="rango">Escribe la línea (ejemplo 2.5).</p>';
 const r=deJugador(c.x.s[c.stat],l,c.lado),efectiva=r.p/(1-r.empate),m=momioDe(c.momio),mu=c.stat==="atajadas"?c.x.mu:c.x.mu[c.stat];
 let s=`<p><b>${pc(r.p)}</b> de ganar${r.empate?` · ${pc(r.empate)} de empate (se devuelve)`:""}</p><p class="rango">Proyección ${n2(mu)} · momio justo ${justo(efectiva)}${efectiva>0?" · paga bien desde "+((r.empate?1+datos.ajustes.margen_momio-r.empate:1+datos.ajustes.margen_momio)/r.p).toFixed(2):""}</p>`;
 if(!m)return s+`<p class="rango">${c.momio?"El momio debe ser mayor que 1.":"Escribe el momio para ver si conviene."}</p>`;
 const v=juicioJugador(r,m,datos.calibradas[c.stat+" "+l],datos.ajustes);
 return s+`<p class="nfl-v ${v[0]}">${v[1]}</p>`;
}
function revisarLinea(j){
 const c=miLinea(j,j.jugadores);if(!c)return "";
 const sel=(k,ops,v)=>`<select data-nh="j-${k}">${ops.map(([a,t])=>`<option value="${esc(a)}"${a===v?" selected":""}>${esc(t)}</option>`).join("")}</select>`;
 const caja=(k,v,ej)=>`<input data-nh="j-${k}" type="text" inputmode="decimal" autocomplete="off" placeholder="${ej}" value="${esc(v)}">`;
 return `<div class="panel"><h3>Revisar mi línea</h3><div class="arriba dos"><label>Jugador${sel("jugador",c.todos.map(([id,x])=>[id,x.e+" · "+x.n+(x.duda?" (día a día)":"")]),c.id)}</label><label>Estadística${sel("stat",c.stats.map(k=>[k,STAT[k]]),c.stat)}</label><label>Lado${sel("lado",[["mas","Más de"],["menos","Menos de"]],c.lado)}</label><label>Línea${caja("linea",c.linea,"2.5")}</label><label>Momio${caja("momio",c.momio,"1.91")}</label></div><div id="nhl-jres">${resLinea(j)}</div><p class="rango">No se guarda. No hay ventaja demostrada.</p></div>`;
}
function vistaJugadores(j){
 const d=j.jugadores,filas=lado=>j.porteros[lado].opciones.filter(o=>o.id!=null).map(o=>`<tr><td>${badge(j[lado])} ${esc(o.nombre)}${o.baja?" · lesionado":""}</td><td>${o.aperturas}</td><td>${o.atajadas==null?"—":(100*o.atajadas).toFixed(1)+"%"}</td></tr>`).join("");
 const porteros=`<div class="panel"><h3>Porteros esta temporada</h3><div class="scroll"><table class="tramos"><tr><th>Portero</th><th>Aperturas</th><th>Atajadas</th></tr>${filas("visita")}${filas("local")}</table></div></div>`;
 if(!d)return avisos(j)+'<p class="nota">No hay datos de jugadores. Corre Actualizar.cmd.</p>'+porteros;
 let s=avisos(j);
 if(!(j.visita in j.bajas&&j.local in j.bajas))s+='<p class="nota">Falta la lista de lesionados de algún equipo: confirma que el jugador juega.</p>';
 if(d.confusos.length)s+=`<p class="nota">No pude distinguir a estos lesionados (no se quitaron): ${esc(d.confusos.join(", "))}.</p>`;
 if(empezo(j))s+='<p class="nota">El partido ya empezó.</p>';
 else s+=`<div class="panel"><h3>Candidatos de alta probabilidad</h3><p class="rango">No son picks: no hay línea ni momio real. Compara con tu casa y apuesta solo si la línea es igual y paga al menos lo indicado.</p>${tarjetas(d)}</div><div class="panel"><h3>Anotadores</h3>${anotadores(d)}<p class="rango">«Desde»: momio a partir del cual convendría según Duela.</p></div><div class="panel"><h3>Distinto a su promedio</h3>${contraPromedio(d)}</div>`+revisarLinea(j);
 s+=porteros+`<p class="rango">Se quitaron ${d.fuera.length} lesionados. Duela no sabe quién quedará fuera de la alineación ni reparte los minutos de los ausentes.</p>`;
 return s+bajas(j);
}
function nombreMercado(k){
 const p=/^p(\d)_(.*)$/.exec(k),x=p?p[2]:k;
 const t=x==="moneyline"?"Ganador":x==="tres_vias"?"3 vías":x.startsWith("puck_")?"PL "+x.split("_")[1]:x.replace("total_","Total ").replace("local_","Local ").replace("visita_","Visita ");
 return (p?p[1]+"º · ":"")+t;
}
function medicion(){
 const v=datos.ventaja,titulo='<div class="panel"><h3>¿Hay ventaja?</h3>';
 if(!v)return titulo+"<p>No se pudo calificar. Corre Cargar_NHL.cmd y luego Actualizar.cmd.</p></div>";
 const tabla=(cab,filas)=>`<div class="scroll"><table class="tramos chica"><tr>${cab.map(c=>`<th>${c}</th>`).join("")}</tr>${filas.map(f=>`<tr>${f.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</table></div>`;
 const signo=x=>x==null?"—":(x>0?"+":"")+x;
 const ap=Object.entries(v.apuestas),validas=ap.filter(([,x])=>x.estado==="validada").map(([k])=>k);
 let s=titulo+`<p><b>${validas.length?"Validada solo en: "+validas.join(", "):"No hay ninguna ventaja comprobada."}</b></p><p class="rango">Partidos calificados: ${v.partidos} (pronósticos guardados: ${datos.fotografiados}).</p>`;
 if(ap.length)s+=tabla(["Apuesta simulada","Casos","Retorno %","Hacia Duela","Estado"],ap.map(([k,x])=>[esc(k),x.n,signo(x.retorno),signo(x.cierre),x.estado]));
 s+=`<p class="rango">Simulación: 1 unidad donde Duela decía que la línea publicada pagaba de más. Se valida con ${v.minimo} casos y ganancia demostrada. «Hacia Duela»: puntos que se movió la línea antes del cierre.</p></div>`;
 const t=v.total_candidatos;
 s+=`<div class="panel"><h3>¿Aciertan los candidatos?</h3>${t?`<p>Dijo ${t.dicho}% · pasó ${t.paso}% (${t.n} casos)</p>`+tabla(["Estadística","Casos","Dijo %","Pasó %"],Object.entries(v.candidatos).map(([k,x])=>[STAT[k],x.n,x.dicho,x.paso])):"<p>Todavía no hay candidatos calificados.</p>"}<p class="rango">Quien no jugó no cuenta (${v.anulados}). Acertar mucho no significa ganar dinero: falta saber cuánto pagaban.</p></div>`;
 const m=Object.entries(v.mercados);
 if(m.length)s+=`<div class="panel"><h3>Partidos nuevos calificados</h3>${tabla(["Mercado","Casos","Dijo %","Pasó %"],m.map(([k,x])=>[esc(nombreMercado(k)),x.n,x.dicho,x.paso]))}<p class="rango">El lado que Duela veía más probable.</p></div>`;
 const c=Object.keys(v.correcciones);
 return s+`<div class="panel"><h3>Lo que ha aprendido</h3><p>${c.length?"Corrige: "+esc(c.map(k=>nombreMercado(k)).join(", ")):"Todavía no corrige nada."}</p><p class="rango">Solo corrige con ${v.casos_min} casos en ${v.fechas_min} fechas y mejora comprobada en partidos que no usó para ajustar.</p></div>`;
}
function resumenNHL(){
 const v=datos.ventaja,t=v&&v.total_candidatos;
 return cajaResumen(semAcierto("Candidatos de jugador: ¿acierta lo que dice?",t?t.n:0,t?t.paso:0,t?t.dicho:0)+semLinea(v?Object.values(v.apuestas).map(x=>x.estado):[]));
}
function vistaRendimiento(){
 const e=datos.examen.examen,nuevos=datos.examen.nuevos,todos=Object.keys(datos.liga);
 const fila=k=>{const a=e[k],b=nuevos[k],act=datos.activos.includes(k),par=x=>x?`${n1(x.dijo)} / ${n1(x.paso)}${x.calibrado?"":" *"}`:"—";
  return `<tr class="${act?"":"apagado"}"><td>${esc(nombreMercado(k))}</td><td>${par(a)}</td><td>${par(b)}</td><td>${!act?"apagado":datos.vigilar.includes(k)?"vigilar":"activo"}</td></tr>`};
 return resumenNHL()+detalles("nhl-tecnico",botonApagados+medicion()+`<div class="panel"><h3>Examen 2023-2026 (4,192 partidos)</h3><div class="scroll"><table class="tramos"><tr><th>Falla en</th><th>Liga</th><th>Equipo</th><th>Elo</th><th>Modelo</th></tr><tr><td>Goles equipo</td><td>3.015</td><td>2.953</td><td>—</td><td><b>2.927</b></td></tr><tr><td>Total</td><td>5.326</td><td><b>5.325</b></td><td>—</td><td>5.305</td></tr><tr><td>Diferencia</td><td>6.805</td><td>6.542</td><td>6.507</td><td><b>6.458</b></td></tr><tr><td>Ganador</td><td>0.6903</td><td>0.6743</td><td><b>0.6729</b></td><td>0.6703</td></tr></table></div><p class="rango">Menos es mejor. En negritas, lo que usa la página (donde la mejora del modelo no quedó demostrada se usa lo simple). Simulación con partidos pasados, no apuestas reales.</p></div>
 <div class="panel"><h3>Mercados: dijo / pasó (%)</h3><p class="rango">${datos.activos.length} de ${todos.length} activos.</p><div class="scroll"><table class="tramos chica"><tr><th>Mercado</th><th>2023-2026</th><th>2026-27</th><th>Estado</th></tr>${todos.map(fila).join("")}</table></div><p class="rango">* sin calibrar. «PL»: puck line -1.5. «Local» y «Visita»: goles de ese equipo. «Vigilar»: activo, pero en 2026-27 (600 partidos) no le gana a la liga o no sale calibrado.</p></div>`);
}
const ICONOS={partido:'<ellipse cx="12" cy="9" rx="8" ry="3.5"/><path d="M4 9v6c0 2 3.6 3.5 8 3.5s8-1.5 8-3.5V9"/>',
 jugadores:'<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.5-4 3-6 6.5-6s6 2 6.5 6M16 4.8a3.5 3.5 0 010 6.4M18 14.5c2 .8 3.2 2.7 3.5 5.5"/>',
 periodos:'<circle cx="12" cy="12" r="9"/><path d="M12 3v9h9"/>',
 rendimiento:'<path d="M5 20v-6M12 20V5M19 20v-10"/>'};
function pintar(){
 if(!datos){raiz.innerHTML=`<h1>NHL</h1><div class="panel">${falla||"Cargando…"}</div>`;return}
 const h=horas(datos.generado),ps=datos.partidos;
 let s=`<h1>NHL</h1><p class="estado"><b class="${h>24?"mal":h>2?"aviso":"ok"}">● ${h>24?"Datos muy viejos":h>2?"Datos vencidos":"Datos al día"}</b> · actualizado ${hace(h)}</p><p class="nota">Práctica: no hay ninguna ventaja demostrada en NHL.</p>`;
 s+=datos.avisos.map(a=>`<p class="nota">${esc(a)}</p>`).join("");
 const nav=`<nav aria-label="Secciones de NHL">${[["partido","Partido"],["jugadores","Jugadores"],["periodos","Periodos"],["rendimiento","Rendimiento"]].map(([v,t])=>`<button data-nh="vista" data-k="${v}" aria-current="${v===vista?"page":"false"}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[v]}</svg>${t}</button>`).join("")}</nav>`;
 if(!ps.length){raiz.innerHTML=s+nav+(vista==="rendimiento"?vistaRendimiento():'<div class="panel">No hay partidos próximos cargados. Corre Actualizar.cmd.</div>');return}
 const dias=[...new Set(ps.map(diaDe))];
 if(!dias.includes(dia))dia=diaDe(ps.find(j=>!empezo(j))||ps[0]);
 const lista=ps.filter(j=>diaDe(j)===dia);
 let j=lista.find(x=>x.id===elegido);
 if(!j){j=lista.find(x=>!empezo(x))||lista[0];elegido=j.id}
 s+=`<div class="filtro">${dias.map(d=>`<button data-nh="dia" data-k="${esc(d)}" aria-pressed="${d===dia}">${esc(d)}</button>`).join("")}</div>`;
 s+=`<div class="tira">${lista.map(x=>`<button data-nh="partido" class="${falta(x.inicio)==="ya empezó"?"ya":""}" data-k="${esc(x.id)}" aria-pressed="${x.id===elegido}">${badge(x.visita)}${badge(x.local)}<small>${esc(fecha(x.inicio,{hour:"2-digit",minute:"2-digit",hour12:false}))}</small>${chipHora(x.inicio)}</button>`).join("")}</div>`;
 const antes=raiz.querySelector(".tira"),corrido=antes?antes.scrollLeft:0,abiertos=[...raiz.querySelectorAll("details[open]")].map(x=>x.id);
 raiz.innerHTML=s+nav+(vista==="rendimiento"?vistaRendimiento():vista==="jugadores"?vistaJugadores(j):vista==="periodos"?vistaPeriodos(j):parlayDelDia(lista)+vistaPartido(j));
 const tira=raiz.querySelector(".tira"),activo=tira.querySelector("[aria-pressed=true]");
 tira.scrollLeft=corrido;
 if(activo){const a=activo.getBoundingClientRect(),t=tira.getBoundingClientRect();if(a.width&&(a.left<t.left||a.right>t.right))tira.scrollLeft+=a.left-t.left-(t.width-a.width)/2}
 abiertos.forEach(id=>{const x=document.getElementById(id);if(x)x.open=true});
}
const actual=()=>datos&&datos.partidos.find(j=>j.id===elegido);
const seccion=()=>vista==="periodos"?periodo:0;

raiz.addEventListener("click",ev=>{
 const b=ev.target.closest("button[data-nh]");if(!b||!datos)return;
 const que=b.dataset.nh,j=actual();
 if(que==="vista"){vista=b.dataset.k;pintar()}
 else if(que==="dia"){dia=b.dataset.k;elegido=null;pintar()}
 else if(que==="partido"){elegido=b.dataset.k;pintar()}
 else if(que==="periodo"){periodo=+b.dataset.k;pintar()}
 else if(que==="guardar"&&j){
  const c=eleccion(j,seccion()),m=momioDe(c.momio);if(!m||empezo(j))return;
  const ok=escribir("duela_nhl",j.id,[...(leer("duela_nhl")[j.id]||[]),{k:c.x.k,i:c.x.i,momio:m}]);
  document.getElementById("nhl-guardadas").innerHTML=guardadas(j);
  document.getElementById("nhl-msg").textContent=ok?"Guardado ✓":"Este navegador no permite guardar.";
 }else if(que==="quitar"&&j){
  const resto=(leer("duela_nhl")[j.id]||[]).filter((_,i)=>i!==+b.dataset.i);
  escribir("duela_nhl",j.id,resto.length?resto:null);
  document.getElementById("nhl-guardadas").innerHTML=guardadas(j);
 }
});
raiz.addEventListener("input",ev=>{
 const k=ev.target.dataset.nh,j=actual();if(!j)return;
 if(k==="portero"){
  const lado=ev.target.dataset.lado,o=j.porteros[lado].opciones[+ev.target.value];
  escribir("duela_nhl_porteros",j.id,Object.assign({},leer("duela_nhl_porteros")[j.id],{[lado]:String(o.id)}));
  const y=scrollY;pintar();scrollTo(0,y);
 }else if(k&&k.startsWith("j-")&&j.jugadores){
  const id=j.id+"|jug",campo=k.slice(2);borrador[id]=Object.assign({},borrador[id],{[campo]:ev.target.value});
  if(campo==="jugador"||campo==="stat"){const y=scrollY;pintar();scrollTo(0,y)}
  else document.getElementById("nhl-jres").innerHTML=resLinea(j);
 }else if(k==="apuesta"||k==="momio"){
  const id=j.id+"|"+seccion();borrador[id]=Object.assign({},borrador[id],{[k]:ev.target.value});
  document.getElementById("nhl-res").innerHTML=resultado(j,seccion());
 }
});

async function cargar(){
 try{
  const r=await fetch("nhl.json?x="+Date.now(),{cache:"no-store"});if(!r.ok)throw new Error(r.status);
  datos=await r.json();falla="";
 }catch(e){if(!datos)falla="Todavía no hay datos de NHL. Corre Cargar_NHL.cmd y luego Actualizar.cmd."}
 if(!document.activeElement?.matches?.("#nhl input,#nhl select"))pintar();
}
function deporte(d){
 const nhl=d==="nhl";
 main.classList.toggle("en-nhl",nhl);raiz.hidden=!nhl;
 if(nhl){try{history.replaceState(null,"","#nhl")}catch(e){}pintar()}
}
// nfl.js pone sus botones al cargar; aquí se agrega la NHL encima sin cambiarlo
document.addEventListener("DOMContentLoaded",()=>{
 const botones=document.querySelectorAll(".deportes button[data-d]");
 botones.forEach(b=>{const antes=b.onclick;b.onclick=e=>{if(antes)antes.call(b,e);deporte(b.dataset.d)}});
 if(inicio==="#nhl")document.querySelector('.deportes button[data-d="nhl"]').click();
});
cargar();setInterval(cargar,300000);
})();
