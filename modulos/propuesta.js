import { acabado } from "./presentacion.js";

export const tipos = {reja_ventana:"Reja de ventana", batiente_1:"Batiente de una hoja",
  batiente_2:"Batiente de dos hojas", corredizo:"Corredizo"};
function exigir(ok) { if (!ok) throw Error("Datos de propuesta no válidos."); }
function numero(n,min=0,max=1000000000) {
  exigir(Number.isFinite(n) && n>=min && n<=max);
  return n;
}
const dinero = n=>Math.round((n+Number.EPSILON)*100);
export function totales(p) {
  const subtotal=p.items.reduce((s,it)=>s+dinero(numero(it.venta)),0);
  const total=subtotal+dinero(numero(p.instalacion))+dinero(numero(p.transporte))-dinero(numero(p.descuento));
  exigir(total>=0 && total<=1e11);
  const anticipo=Math.round(total*numero(p.porcentaje,0,100)/100);
  return {total:total/100, anticipo:anticipo/100, saldo:(total-anticipo)/100};
}
export function detalle(it){
  return it.cantidad+" × "+tipos[it.tipo]+" · "+it.vano.join(" × ")+" mm · "+acabado(it.a);
}
