import { abrirSalida } from "../salida.js";
import { colores } from "./presentacion.js";
import { enlace, detalle, totales } from "./propuesta.js";
import { generar, MAX_QR } from "./presupuesto-pdf.js";

const perfil="optimax.taller", borrador="optimax.partidas";
const leer=(key,inicial)=>{try{return JSON.parse(localStorage.getItem(key)) ?? inicial;}catch{return inicial;}};
const guardar=(k,v)=>localStorage.setItem(k,JSON.stringify(v));
const campos={taller:"Taller",responsable:"Responsable",telefono:"WhatsApp con código de país",direccion:"Dirección comercial",
  moneda:"Moneda",plazo:"Entrega",garantia:"Garantía",validez:"Validez",condiciones:"Condiciones",porcentaje:"Anticipo (%)"};
const datos={cliente:"Cliente (solo PDF)",numero:"Número",revision:"Versión",fecha:"Fecha",descripcion:"Descripción",venta:"Fabricación · total de esta partida",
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
function pdf(p,url){
  abrirSalida({titulo:"Presupuesto "+p.numero,archivo:"Presupuesto-"+p.numero.replace(/[^a-zA-Z0-9_-]/g,"")+".pdf",
    describir:()=>p.items.length+" diseño(s) · "+p.moneda+" "+p.total.toFixed(2),armar:()=>generar(p,url),nota:"A4 · Enviá el archivo o adjuntalo manualmente."});
}
export function presupuesto({R,it,opts,a,imagen,piezas,precio}){
  const d=document.createElement("dialog");
  d.className="comercial";
  const prev=leer(perfil,{}), extras=leer(borrador,[]);
  const hoy=new Date(), fecha=new Date(+hoy-hoy.getTimezoneOffset()*60000).toISOString().slice(0,10);
  const inicial={moneda:"Bs",porcentaje:0,...prev,fecha,numero:String(Date.now()).slice(-8),revision:"1",
    instalacion:0,transporte:0,descuento:0,venta:precio?.toFixed(2) ?? ""};
  const actual={tipo:it.tipo,vano:R.vano,hojas:R.hojas.map(h=>h.slice(0,4)),cantidad:it.cantidad,
    sobrepuesta:opts.sobrepuesta,demo:opts.demo,a:structuredClone(a),imagen,piezas};
  const inputs=obj=>Object.entries(obj).map(([k,v])=>{
    const num=importes.includes(k);
    return `<label>${v}<input name="${k}" ${num?'type="number" min="0" step=".01" max="'+(k==="porcentaje"?100:999999999)+'"':k==="fecha"?'type="date"':'maxlength="'+(k==="condiciones"?300:k==="descripcion"?140:k==="moneda"?8:k==="numero"?24:k==="revision"?6:48)+'"'}
      ${["direccion","responsable","condiciones","descripcion"].includes(k)?"":"required"}></label>`;
  }).join("");
  d.innerHTML=`<form><div class="pr-fila"><h2>Presupuesto</h2><button type="button" data-salir>Cerrar</button></div>
    <details ${prev.taller?"":"open"}><summary>Datos del taller y condiciones</summary>
    <div class="pr-grid">${inputs(campos)}<label>Logo <input type="file" accept="image/png,image/jpeg,image/webp"></label>
    <label><input type="checkbox" data-quitar> Quitar logo</label></div></details>
    <p data-detalle></p><img alt="Diseño cerrado"><div class="pr-grid">${inputs(datos)}</div>
    <small>Revisá el importe de venta, incluidos herrajes y chapa. Indicá 0 en los adicionales ya incluidos. Solo se cotizan los diseños listados.</small>
    <div data-extras></div><button type="button" data-agregar>Guardar partida para otro diseño</button>
    <details><summary>Colores y materiales que puede probar el cliente</summary><div class="pr-fila">${Object.keys(colores).map(k=>'<label><input type="checkbox" value="'+k+'" data-color> '+k+'</label>').join("")}</div></details>
    <strong data-total></strong><button class="btn-prim">Guardar copia y preparar propuesta</button>
    <button type="button" data-historial>Presupuestos guardados</button><div data-lista></div></form>
    <p role="alert"></p><section hidden><h3>Propuesta guardada</h3><label data-incluir hidden><input type="checkbox" checked> <span></span></label><button data-pdf>Descargar o compartir PDF</button>
    <button data-ver>Vista previa del PDF</button>
    <div data-link><a target="_blank" rel="noopener">Vista del cliente</a>
    <small>Quien reciba el enlace puede leerlo, modificarlo o reenviarlo. Confirmá el importe antes de fabricar.</small>
    <textarea rows="5" aria-label="Mensaje"></textarea><button data-copiar>Copiar mensaje</button>
    <a target="_blank" rel="noopener">Preparar WhatsApp</a></div>
    <button data-volver>Volver</button></section>`;
  const $=sel=>d.querySelector(sel), f=$("form"), error=$("[role=alert]");
  const fallo=e=>{error.textContent=e.message || "No se pudo guardar. Revisá el espacio disponible.";};
  document.body.append(d); d.onclose=()=>d.remove(); d.showModal();
  $("[data-salir]").onclick=()=>d.close();
  $("img").src=imagen; $("[data-detalle]").textContent=detalle(actual);
  for(const [k,v] of Object.entries(inicial)) if(f.elements.namedItem(k)) f.elements.namedItem(k).value=v;
  function partida(){return {...actual,venta:Number(f.elements.venta.value),descripcion:f.elements.descripcion.value.trim()};}
  function datosForm(){
    const p=Object.fromEntries(new FormData(f));
    for(const k of importes) p[k]=Number(p[k]);
    p.telefono=p.telefono.replace(/[ +()-]/g,"");
    return {...p,v:1,items:[...extras,partida()],opciones:Array.from(d.querySelectorAll("[data-color]:checked"),e=>e.value)};
  }
  function actualizar(){
    const p=datosForm();
    try{
      const t=totales(p);
      $("[data-total]").textContent="Total "+p.moneda+" "+t.total.toFixed(2)+" · Anticipo "+t.anticipo.toFixed(2)+" · Saldo "+t.saldo.toFixed(2);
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
  $("[data-agregar]").onclick=()=>{
    if(!f.elements.venta.reportValidity()) return;
    try{guardar(borrador,[...extras,partida()]);d.close();}catch(e){fallo(e);}
  };
  $("[data-volver]").onclick=()=>{$("section").hidden=true;f.hidden=false;error.textContent="";};
  async function salida(p){
    error.textContent="";f.hidden=true;$("section").hidden=false;
    const incluir=$("[data-incluir]");
    incluir.hidden=true;
    let direccion="";
    const destino=()=>incluir.querySelector("input").checked ? direccion : "";
    $("[data-pdf]").onclick=()=>pdf(p,destino());
    $("[data-ver]").onclick=async()=>{
      try{
        const {bytes}=await generar(p,destino());
        const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));
        window.open(url,"_blank","noopener");setTimeout(()=>URL.revokeObjectURL(url),120000);
      }catch(e){fallo(e);}
    };
    const [vista,wa]=d.querySelectorAll("a"), msg=$("textarea");
    $("[data-link]").hidden=false;
    vista.hidden=wa.hidden=true;
    msg.value="Te envío el presupuesto "+p.numero+" v"+p.revision+" de "+p.taller+". Total "+p.moneda+" "+p.total.toFixed(2)+". Entrega: "+p.plazo+". Adjunto el PDF.";
    msg.oninput=null;
    $("[data-copiar]").onclick=async()=>{try{await navigator.clipboard.writeText(msg.value);error.textContent="Mensaje copiado.";}catch{msg.select();}};
    try{
      const url=await enlace(p);
      vista.href=url;
      direccion=url;
      incluir.hidden=false;
      incluir.querySelector("span").textContent=url.length<=MAX_QR ? "Incluir enlace y QR del diseño en el PDF" : "Incluir enlace en el PDF (demasiado largo para QR)";
      incluir.querySelector("input").checked=location.protocol==="https:";
      msg.value="Te envío el presupuesto "+p.numero+" v"+p.revision+" de "+p.taller+". Total "+p.moneda+" "+p.total.toFixed(2)+". Entrega: "+p.plazo+". Mirá el diseño en 3D: "+url;
      msg.oninput=()=>{wa.href="https://wa.me/?text="+encodeURIComponent(msg.value);};
      msg.oninput();
      vista.hidden=false;
      wa.hidden=location.hostname==="localhost" || location.hostname==="127.0.0.1";
      if(wa.hidden) error.textContent="Vista local. El enlace solo funciona en este equipo.";
    }catch(e){fallo(e);}
  }
  $("[data-historial]").onclick=async()=>{
    try{
      const lista=$("[data-lista]"), copias=await archivo();
      lista.textContent=copias.length?"":"Todavía no hay copias.";
      for(const p of copias.reverse()){
        const b=document.createElement("button"); b.type="button";
        b.textContent=p.fecha+" · "+p.numero+" v"+p.revision+" · "+p.cliente;
        b.onclick=()=>salida(p); lista.append(b);
      }
    }catch(e){fallo(e);}
  };
  f.onsubmit=async e=>{
    e.preventDefault();
    try{
      const p=datosForm();
      if(!/^\d{7,15}$/.test(p.telefono)) throw Error("Ingresá WhatsApp con código de país.");
      Object.assign(p,totales(p));
      p.logo=$("[data-quitar]").checked?"":await logo($('[type=file]').files[0]) || prev.logo || "";
      guardar(perfil,Object.fromEntries([...Object.keys(campos),"logo"].map(k=>[k,p[k]])));
      await archivo(p);
      extras.length=0;listar();localStorage.removeItem(borrador);
      f.elements.revision.value=String((Number(p.revision)||1)+1);
      await salida(p);
    }catch(e){fallo(e);}
  };
}
