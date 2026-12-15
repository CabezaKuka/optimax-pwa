import { especiales, texturaAcabado } from "./texturas3d.js";
export const colores = {
  ...Object.fromEntries(Object.entries(especiales).map(([k,v])=>[k,v[0]])),
  Negro:"#202124", Blanco:"#f2f2ee", Grafito:"#41454a", Aluminio:"#a8adb2", Chocolate:"#50352a",
  Bronce:"#8a613b", Colonial:"#244b38", Azul:"#203953", Cobre:"#b87333", Dorado:"#c5a253"
};
const capas = {MARCO:"Marco", BARRA:"Barrotes", CHAPA:"Chapa", TRAVESANO:"Travesaños"};
const brillo = {Mate:[.86,.12], Satinado:[.45,.28], Brillante:[.19,.48]};
export function normalizar(a = {}) {
  const r = { derecha: a?.derecha === true, fuera: a?.fuera === true };
  for (const k of Object.keys(capas)) {
    const v = a?.[k];
    if (Array.isArray(v) && typeof v[0] === "string" && Object.hasOwn(colores,v[0]) &&
        typeof v[1] === "string" && Object.hasOwn(brillo,v[1])) r[k] = v.slice(0,2);
  }
  return r;
}
export function acabado(a) {
  return Object.keys(capas).filter(k=>a[k]).map(k=>capas[k]+" "+(especiales[a[k][0]] ? a[k][0] : a[k].join(" "))).join(", ") || "Acero original";
}
export function posicion(tipo, h, i, a, t, vano) {
  const [x,,w] = h;
  if (tipo === "corredizo") return [0, (a.derecha ? vano-x : -x-w)*t, 0];
  if (tipo === "reja_ventana") return [0,0,0];
  const der = tipo === "batiente_2" ? i === 1 : a.derecha;
  return [der ? x+w : x, 0, (der ? -1 : 1)*(a.fuera ? -1 : 1)*t*Math.PI/2];
}
export function controles({T, basura, grupo, R, tipo, mats, originales, a, guardar, cotizar}) {
  const hojas = R.hojas.map(() => new T.Group());
  for (const g of hojas) grupo.add(g);
  const bases = hojas.map(g=>{ const b=new T.Group(); g.add(b); return b; });
  const keys = () => Object.keys(capas).filter(k=>mats[k]);
  let t=0, sentido=0, anterior=0;
  function mover() {
    hojas.forEach((g,i)=>{
      const [eje,dx,angulo]=posicion(tipo,R.hojas[i],i,a,t,R.vano[0]);
      bases[i].position.x=-eje;
      g.position.x=eje+dx;
      g.rotation.y=angulo;
    });
  }
  const mapas=new Map();
  function pintar() {
    for (const k of keys()) {
      const v=a[k], m=mats[k];
      const especial=v && especiales[v[0]];
      if(especial && !mapas.has(v[0])){
        const mapa=texturaAcabado(T,v[0]);
        mapas.set(v[0],mapa);
        basura.push(mapa);
      }
      const mapa=especial ? mapas.get(v[0]) : null;
      if(m.map!==mapa){ m.map=mapa; m.needsUpdate=true; }
      m.color.set(especial ? "#ffffff" : v ? colores[v[0]] : originales[k]);
      [m.roughness,m.metalness]=especial ? especial.slice(1) : v ? brillo[v[1]] : [.42,.25];
    }
  }
  function montar(capa,capturar,filmar) {
    pintar();
    if (!guardar) return;
    const div=document.createElement("div");
    div.className="presenta";
    const opciones = arr=>arr.map(k=>"<option>"+k+"</option>").join("");
    div.innerHTML=`<div class="pr-fila">
      <select aria-label="Componente"><option value="">Todo</option>${keys().map(k=>'<option value="'+k+'">'+capas[k]+'</option>').join("")}</select>
      <select aria-label="Color o material"><option value="">Original</option>${opciones(Object.keys(colores))}</select>
      <select aria-label="Acabado">${opciones(Object.keys(brillo))}</select>
      <button type="button" data-reset>Restablecer</button></div>
      <small></small>
      ${tipo==="reja_ventana" ? "" : `<div class="pr-fila"><button data-dir="1">Abrir</button><button data-dir="0">Pausa</button><button data-dir="-1">Cerrar hoja</button>
      <input type="range" min="0" max="100" value="0" aria-label="Apertura"><output>0%</output></div>
      <div class="pr-fila">${tipo!=="batiente_2" ? '<label><input type="checkbox" data-lado> '+(tipo==="corredizo"?"Corre a la derecha":"Bisagra derecha")+'</label>' : ""}
      ${tipo!=="corredizo" ? '<label><input type="checkbox" data-fuera> Hacia fuera</label>' : ""}</div>`}
      ${cotizar ? '<div class="pr-fila"><button data-cotizar>Presupuesto PDF</button><button data-video>Generar video MP4</button></div>' : ""}`;
    capa.querySelector(".p-3d-ayuda").hidden=true;
    capa.append(div);
    const $=s=>div.querySelector(s);
    const color=$('[aria-label="Color o material"]'), acabadoSel=$('[aria-label="Acabado"]'), parte=$('[aria-label="Componente"]');
    function mostrar(){
      if(acabadoSel) acabadoSel.disabled=!color.value || !!especiales[color.value];
      $("small").textContent=acabado(a)+" · Color aproximado";

    }
    function leer(){
      const v=a[parte?.value || keys()[0]];
      color.value=v?.[0] || "";
      if(acabadoSel) acabadoSel.value=v?.[1] || "Mate";
      mostrar();
    }
    leer();
    if(parte) parte.onchange=leer;
    function aplicar(){
      for(const k of parte?.value ? [parte.value] : keys()){
        if(color.value) a[k]=[color.value,acabadoSel?.value || original[k]?.[1] || "Mate"];
        else delete a[k];
      }
      pintar(); mostrar(); guardar?.(a);
    }
    color.onchange=aplicar;
    if(acabadoSel) acabadoSel.onchange=aplicar;
    $("[data-reset]").onclick=()=>{color.value=""; if(parte) parte.value=""; aplicar(); leer();};
    for(const [sel,k] of [["[data-lado]","derecha"],["[data-fuera]","fuera"]]){
      const e=$(sel);
      if(e){ e.checked=a[k]; e.onchange=()=>{a[k]=e.checked; mover(); guardar?.(a);}; }
    }
    const slider=$("input[type=range]");
    function actualizar(){ mover(); slider.value=Math.round(100*t); $("output").value=slider.value+"%"; }
    for(const btn of div.querySelectorAll("[data-dir]")) btn.onclick=()=>{sentido=Number(btn.dataset.dir);};
    if(slider) slider.oninput=()=>{sentido=0;t=slider.value/100; actualizar();};
    if(cotizar) $("[data-video]").onclick=async()=>{
      sentido=0;
      const anterior=t;
      $("[data-video]").disabled=true;
      try{
        await filmar(tipo,R.vano,a,v=>{ t=v; mover(); });
      }finally{t=anterior;mover();$("[data-video]").disabled=false;}
    };
    if(cotizar) $("[data-cotizar]").onclick=()=>{
      sentido=0; t=0; if(slider) actualizar(); cotizar(capturar(),a);
    };
    return ms=>{
      if(sentido){
        t=Math.max(0,Math.min(1,t+sentido*Math.min(80,ms-anterior)/2300));
        if(t===0 || t===1) sentido=0;
        actualizar();
      }
      anterior=ms;
    };
  }
  return {bases,montar};
}

export function elevacion(R,a) {
  const c=document.createElement("canvas"), g=c.getContext("2d");
  c.width=1200; c.height=660;
  g.fillStyle="#eef1f4"; g.fillRect(0,0,c.width,c.height);
  const [w,h]=R.vano, s=Math.min(1100/w,580/h);
  g.translate(600,330); g.scale(s,-s); g.translate(-w/2,-h/2);
  for(const [k,pts] of R.formas){
    g.fillStyle=colores[a[k]?.[0]] || "#525b64";
    g.beginPath();
    for(const [x,y] of pts) g.lineTo(x,y);
    g.closePath(); g.fill();
  }
  return c.toDataURL("image/jpeg",.9);
}
