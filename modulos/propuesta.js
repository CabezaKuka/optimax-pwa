import { normalizar, colores, acabado } from "./presentacion.js";

export const tipos = {reja_ventana:"Reja de ventana", batiente_1:"Batiente de una hoja",
  batiente_2:"Batiente de dos hojas", corredizo:"Corredizo"};
export const limite = 7000;
function exigir(ok) { if (!ok) throw Error("Datos de propuesta no válidos."); }
function texto(s, n=90) {
  exigir(typeof s==="string" && s.length<=n && !/[\x00-\x1f\u202a-\u202e]/.test(s));
  return s;
}
function numero(n,min=0,max=1000000000) {
  exigir(Number.isFinite(n) && n>=min && n<=max);
  return n;
}
function vector(v,n,min=-50000,max=50000) {
  exigir(Array.isArray(v) && v.length===n);
  return v.map(x=>numero(x,min,max));
}
const dinero = n=>Math.round((n+Number.EPSILON)*100);
export function totales(p) {
  const subtotal=p.items.reduce((s,it)=>s+dinero(numero(it.venta)),0);
  const total=subtotal+dinero(numero(p.instalacion))+dinero(numero(p.transporte))-dinero(numero(p.descuento));
  exigir(total>=0 && total<=1e11);
  const anticipo=Math.round(total*numero(p.porcentaje,0,100)/100);
  return {total:total/100, anticipo:anticipo/100, saldo:(total-anticipo)/100};
}
const capas=["MARCO","BARRA","CHAPA","TRAVESANO"];
function pieza(p,n){
  exigir(Number.isInteger(p.hoja) && p.hoja>=0 && p.hoja<n && capas.includes(p.capa));
  const base={hoja:p.hoja,capa:p.capa};
  if(p.tipo==="cilindro"){
    const dir=vector(p.dir,2,-1,1);
    exigir(Math.abs(Math.hypot(...dir)-1)<.001);
    return {...base,tipo:p.tipo,centro:vector(p.centro,2),dir,largo:numero(p.largo,.001,50000),
      d:numero(p.d,.001,2000),z:numero(p.z,-2000,2000)};
  }
  exigir(p.tipo==="extruir" && Array.isArray(p.pts) && p.pts.length>=3 && p.pts.length<=32 && p.z0<p.z1);
  return {...base,tipo:p.tipo,pts:p.pts.map(v=>vector(v,2)),z0:numero(p.z0,-2000,2000),z1:numero(p.z1,-2000,2000)};
}
export function publica(p){
  exigir(p.v===1 && Array.isArray(p.items) && p.items.length>0 && p.items.length<=12);
  exigir(Array.isArray(p.opciones) && p.opciones.length<=Object.keys(colores).length && p.opciones.every(k=>typeof k==="string" && Object.hasOwn(colores,k)));
  const r={v:1, opciones:[...p.opciones]};
  for(const k of ["taller","responsable","telefono","direccion","moneda","numero","revision","fecha","plazo","garantia","validez","condiciones"])
    r[k]=texto(p[k],k==="condiciones"?300:90);
  exigir(/^\d{7,15}$/.test(r.telefono) && r.moneda.length<=8 && r.taller.trim() && r.numero.trim());
  for(const k of ["instalacion","transporte","descuento","porcentaje"]) r[k]=numero(p[k]);
  let cuenta=0;
  r.items=p.items.map(it=>{
    exigir(typeof it.tipo==="string" && Object.hasOwn(tipos,it.tipo) && Array.isArray(it.hojas) && it.hojas.length===(it.tipo==="batiente_2"?2:1));
    exigir(Array.isArray(it.piezas) && it.piezas.length && (cuenta+=it.piezas.length)<=1500);
    exigir(Number.isInteger(it.cantidad));
    return {tipo:it.tipo, vano:vector(it.vano,2,1,50000),hojas:it.hojas.map(h=>{
      const v=vector(h,4); exigir(v[2]>0 && v[3]>0); return v;
    }), sobrepuesta:it.sobrepuesta===true, demo:it.demo===true, cantidad:numero(it.cantidad,1,10000),
    descripcion:texto(it.descripcion,140), venta:numero(it.venta), a:normalizar(it.a),
    piezas:it.piezas.map(pz=>pieza(pz,it.hojas.length))};
  });
  return {...r,...totales(r)};
}
export function detalle(it){
  return it.cantidad+" × "+tipos[it.tipo]+" · "+it.vano.join(" × ")+" mm · "+acabado(it.a);
}
export async function enlace(p){
  const blob=new Blob([JSON.stringify(publica(p))]);
  if(blob.size>600000 || typeof CompressionStream==="undefined") throw Error("No se puede crear el enlace. Usá el PDF.");
  const stream=blob.stream().pipeThrough(new CompressionStream("gzip"));
  const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
  if(bytes.length>limite) throw Error("Diseño demasiado grande para el enlace. Usá el PDF.");
  const url=new URL("ver.html",location.href);
  url.hash=btoa(String.fromCharCode(...bytes)).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
  if(url.href.length>limite) throw Error("Enlace demasiado largo. Usá el PDF.");
  return url.href;
}
export async function decodificar(hash){
  exigir(hash.length<=limite && /^[\w-]+$/.test(hash));
  const b=Uint8Array.from(atob(hash.replaceAll("-","+").replaceAll("_","/")),c=>c.charCodeAt(0));
  const reader=new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip")).getReader();
  let total=0; const bloques=[];
  try {
    for(;;){
      const {done,value}=await reader.read();
      if(done) break;
      exigir((total+=value.length)<=600000);
      bloques.push(value);
    }
  } finally { await reader.cancel(); }
  return publica(JSON.parse(await new Blob(bloques).text()));
}
