import { abrirSalida } from "../salida.js";
import { detalle, totales } from "./propuesta.js";
import { generar } from "./presupuesto-pdf.js";

const perfil="optimax.taller", borrador="optimax.partidas";
const leer=(key,inicial)=>{try{return JSON.parse(localStorage.getItem(key)) ?? inicial;}catch{return inicial;}};
const guardar=(k,v)=>localStorage.setItem(k,JSON.stringify(v));
// Solo los datos comerciales configurados para este dispositivo.
export function marcaTaller(){
  const datos=leer(perfil,{});
  const numero=String(datos.telefono || "").replace(/[ +()-]/g,"");
  return {
    telefono:/^\d{7,15}$/.test(numero) ? "+"+numero : "",
    logo:typeof datos.logo==="string" && datos.logo.startsWith("data:image/jpeg;base64,") ? datos.logo : ""
  };
}
const campos={taller:"Taller",responsable:"Responsable",telefono:"WhatsApp con código de país",direccion:"Dirección comercial",
  moneda:"Moneda",plazo:"Entrega",garantia:"Garantía",validez:"Validez",condiciones:"Condiciones",porcentaje:"Anticipo (%)"};
const datos={numero:"Número",revision:"Versión",fecha:"Fecha",descripcion:"Descripción",
  instalacion:"Instalación adicional",transporte:"Transporte adicional",descuento:"Descuento"};
const importes=["instalacion","transporte","descuento","porcentaje","venta"];
function archivo(p){
  return new Promise((resolve,reject)=>{
    const pet=indexedDB.open("optimax-presupuestos",1);
    pet.onupgradeneeded=()=>pet.result.createObjectStore("copias",{autoIncrement:true});
    pet.onerror=()=>reject(pet.error);
    pet.onsuccess=()=>{
      const db=pet.result, tx=db.transaction("copias",p?"readwrite":"readonly");
      const tabla=tx.objectStore("copias");
      const op=p?tabla.add(p):tabla.getAll();
      tx.oncomplete=()=>{db.close();resolve(op.result);};
      tx.onabort=()=>{db.close();reject(tx.error);};
    };
  });
}
async function logo(file){
  if(!file) return "";
  if(!["image/jpeg","image/png","image/webp"].includes(file.type) || file.size>5000000) throw Error("Usá JPG, PNG o WebP de hasta 5 MB.");
  const img=await createImageBitmap(file);
  const c=document.createElement("canvas"), g=c.getContext("2d"), s=Math.min(1,420/Math.max(img.width,img.height));
  c.width=Math.max(1,img.width*s); c.height=Math.max(1,img.height*s);
  g.fillStyle="white";g.fillRect(0,0,c.width,c.height);g.drawImage(img,0,0,c.width,c.height);img.close();
  return c.toDataURL("image/jpeg",.92);
}
function pdf(p){
  abrirSalida({titulo:"Presupuesto "+p.numero,archivo:"Presupuesto-"+p.numero.replace(/[^a-zA-Z0-9_-]/g,"")+".pdf",
    describir:()=>p.items.length+" diseño(s) · "+p.moneda+" "+p.total.toFixed(2),armar:()=>generar(p),nota:"A4 · Enviá el archivo o adjuntalo manualmente."});
}
export function presupuesto({R,it,opts,a,imagen,precio}){
  const d=document.createElement("dialog");
  d.className="comercial";
  const prev=leer(perfil,{}), extras=leer(borrador,[]);
  const hoy=new Date(), fecha=new Date(+hoy-hoy.getTimezoneOffset()*60000).toISOString().slice(0,10);
  const inicial={moneda:"Bs",porcentaje:0,...prev,fecha,numero:String(Date.now()).slice(-8),revision:"1",
    instalacion:0,transporte:0,descuento:0,venta:precio?.toFixed(2) ?? ""};
  const actual={tipo:it.tipo,vano:R.vano,hojas:R.hojas.map(h=>h.slice(0,4)),cantidad:it.cantidad,
    sobrepuesta:opts.sobrepuesta,demo:opts.demo,a:structuredClone(a),imagen};
  const inputs=obj=>Object.entries(obj).map(([k,v])=>{
    const num=importes.includes(k);
    return `<label>${v}<input name="${k}" ${num?'type="number" min="0" step=".01" max="'+(k==="porcentaje"?100:999999999)+'"':k==="fecha"?'type="date"':'maxlength="'+(k==="condiciones"?300:k==="descripcion"?140:k==="moneda"?8:k==="numero"?24:k==="revision"?6:48)+'"'}
      ${k==="venta" ? "required" : ""}></label>`;
  }).join("");
  d.innerHTML=`<form><div class="pr-fila"><h2>Presupuesto</h2><button type="button" data-salir>Cerrar</button></div>
    <div class="pr-resumen"><img alt="Diseño cerrado"><p data-detalle></p></div>
    <div class="pr-grid pr-rapido">${inputs({venta:"Precio de venta",cliente:"Cliente (opcional)"})}</div>
    <div data-extras></div><strong data-total></strong>
    <button class="btn-prim">Preparar presupuesto</button>
    <details data-taller><summary>Mi taller</summary>
    <small>Se guarda en este dispositivo para los próximos presupuestos. Agregá WhatsApp para recibir consultas.</small>
    <div class="pr-grid">${inputs(campos)}<label>Logo <input type="file" accept="image/png,image/jpeg,image/webp"></label>
    <label><input type="checkbox" data-quitar> Quitar logo</label></div>
    <small data-guardado role="status"></small></details>
    <details data-ajustes><summary>Adicionales y detalles</summary>
    <small>Agregá solo los importes que no estén incluidos en el precio.</small>
    <div class="pr-grid">${inputs(datos)}</div>
    <button type="button" data-agregar>Guardar partida para otro diseño</button></details>
    <button type="button" data-historial>Presupuestos guardados</button><div data-lista></div></form>
    <p role="alert"></p><section hidden><h3>Propuesta guardada</h3><button data-pdf>Descargar o compartir PDF</button>
    <button data-ver>Vista previa del PDF</button>
    <button data-volver>Volver</button></section>`;
  const $=sel=>d.querySelector(sel), f=$("form"), error=$("[role=alert]");
  const fallo=e=>{error.textContent=e.message || "No se pudo guardar. Revisá el espacio disponible.";};
  document.body.append(d); d.onclose=()=>d.remove(); d.showModal();
  $("[data-salir]").onclick=()=>d.close();
  $("img").src=imagen; $("[data-detalle]").textContent=detalle(actual);
  for(const [k,v] of Object.entries(inicial)) if(f.elements.namedItem(k)) f.elements.namedItem(k).value=v;
  const taller=$("[data-taller]");
  let marca=prev.logo || "", pendiente=Promise.resolve();
  function recordar(){
    const perfilActual=Object.fromEntries(Object.keys(campos).map(k=>[k,f.elements[k].value.trim()]));
    perfilActual.logo=marca;
    taller.querySelector("summary").textContent=perfilActual.taller ? "Mi taller · "+perfilActual.taller : "Mi taller · Configurar";
    try {
      guardar(perfil,perfilActual);
      $("[data-guardado]").textContent="Guardado en este dispositivo";
    } catch {
      $("[data-guardado]").textContent="No se pudo guardar el perfil. Revisá el espacio disponible.";
    }
  }
  taller.querySelector("summary").textContent=prev.taller ? "Mi taller · "+prev.taller : "Mi taller · Configurar";
  taller.oninput=e=>{if(e.target.name) recordar();};
  taller.onchange=e=>{
    if(e.target.type==="file" || e.target.matches("[data-quitar]")){
      const archivo=$('[type=file]').files[0];
      if(e.target.type==="file") $("[data-quitar]").checked=false;
      pendiente=pendiente.then(async()=>{
        marca=$("[data-quitar]").checked?"":await logo(archivo) || prev.logo || "";
        recordar();
      }).catch(fallo);
    }
  };
  function partida(){return {...actual,venta:Number(f.elements.venta.value),descripcion:f.elements.descripcion.value.trim()};}
  function datosForm(){
    const p=Object.fromEntries(new FormData(f));
    for(const k of importes) p[k]=Number(p[k]);
    for(const k of ["moneda","fecha","numero","revision"]) p[k]=p[k].trim() || inicial[k] || "Bs";
    p.taller=p.taller.trim();
    p.telefono=p.telefono.replace(/[ +()-]/g,"");
    return {...p,v:1,items:[...extras,partida()]};
  }
  function actualizar(){
    const p=datosForm();
    try{
      const t=totales(p);
      $("[data-total]").textContent="Total "+p.moneda+" "+t.total.toFixed(2)+(t.anticipo?" · Anticipo "+t.anticipo.toFixed(2)+" · Saldo "+t.saldo.toFixed(2):"");
    }catch{$("[data-total]").textContent="Revisá los importes y el anticipo.";}
  }
  function listar(){
    $("[data-extras]").replaceChildren();
    extras.forEach((it,i)=>{
      const b=document.createElement("button"); b.type="button";
      b.textContent="Quitar · "+detalle(it)+" · "+it.venta.toFixed(2);
      b.onclick=()=>{extras.splice(i,1);guardar(borrador,extras);listar();};
      $("[data-extras]").append(b);
    });
    actualizar();
  }
  listar(); f.oninput=actualizar;
  f.addEventListener("invalid",e=>{const grupo=e.target.closest("details"); if(grupo) grupo.open=true;},true);
  $("[data-agregar]").onclick=()=>{
    if(!f.elements.venta.reportValidity()) return;
    try{guardar(borrador,[...extras,partida()]);d.close();}catch(e){fallo(e);}
  };
  $("[data-volver]").onclick=()=>{$("section").hidden=true;f.hidden=false;error.textContent="";};
  async function salida(p){
    d.scrollTop=0;error.textContent="";f.hidden=true;$("section").hidden=false;
    $("[data-pdf]").onclick=()=>pdf(p);
    $("[data-ver]").onclick=async()=>{
      try{
        const {bytes}=await generar(p);
        const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));
        window.open(url,"_blank","noopener");setTimeout(()=>URL.revokeObjectURL(url),120000);
      }catch(e){fallo(e);}
    };
  }
  $("[data-historial]").onclick=async()=>{
    try{
      const lista=$("[data-lista]"), copias=await archivo();
      lista.textContent=copias.length?"":"Todavía no hay copias.";
      for(const p of copias.reverse()){
        const b=document.createElement("button"); b.type="button";
        b.textContent=p.fecha+" · "+p.numero+" v"+p.revision+(p.cliente?" · "+p.cliente:"");
        b.onclick=()=>salida(p); lista.append(b);
      }
    }catch(e){fallo(e);}
  };
  f.onsubmit=async e=>{
    e.preventDefault();
    try{
      const p=datosForm();
      if(p.telefono && !/^\d{7,15}$/.test(p.telefono)){
        taller.open=true;
        f.elements.telefono.focus();
        throw Error("Revisá el WhatsApp del taller o dejalo vacío.");
      }
      Object.assign(p,totales(p));
      await pendiente;
      p.logo=marca;
      recordar();
      await archivo(p);
      extras.length=0;listar();localStorage.removeItem(borrador);
      f.elements.revision.value=String((Number(p.revision)||1)+1);
      await salida(p);
    }catch(e){fallo(e);}
  };
}
